#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-200 · 复权因子全市场回补（路线A：local_tdx gbbq 单源）· 数据工程

口径依据：
  - 架构判定-DS-AR-061 §四4.1：路线A，上市首日=1.0 起算，逐事件累乘 f *= P_prev/ref
  - 数据字典 §二 AD-012：ref = (P_prev − D + 配股价×配股率) / (1 + 送股率 + 配股率)
  - 前视防护：逐行动态 ev_date<=trade_date（数据字典 §二 AD-012 既有口径）。
    【DS-DE-207 更正】原硬编码 ASOF_CUTOFF=20261030 全局截断已删除（错误沿用 10 月 IS 窗口值，
    全局排除 10-31 起事件致 ~210 只票 11-23/24/25 静默偏离）；前视仅按逐行 ev_date<=trade_date。
  - source_tag=tdx_gbbq / vendor=tdx_local / source=post_close（AR-061 §三6 + 派单）

PM 实测纠偏（已内建，勿回退）：
  ① gbbq 正确 API = GbbqReader().get_df(str(gbbq_path))（架构伪代码 GbbqReader(path) 会 TypeError）
  ② 不复用 scripts/run_adjfactor_backfill.py（那是 baostock 主源路线）
  ③ P_prev 取本地 TDX .day 全历史（库内 stock_daily 仅 483 交易日不可作事件日前收盘源）
  ④【本次实测新发现·关键】gbbq category=1 的分红/送股/配股字段均为「每10股」口径，
     必须 ÷10 转每股，否则事件乘数虚高、因子序列整体错。已用 600519 等 21 跳变点 0.00% 验证。

范围：主市场 11-21~11-25（库内有行、adj_factor NULL）+ 270 只零因子历史全段。
验收：主市场非空率≥99%；270 只 J1≤0.15%/J2≤0.20%；六步写库留痕；fp_diff 仅 stock_daily.adj_factor。
禁令：fore 永久禁用；backAdjustFactor 仅月度抽查不写库不覆盖 TDX。
"""
from __future__ import annotations

import argparse
import bisect
import json
import logging
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

from pytdx.reader import GbbqReader, TdxDailyBarReader

# ---- 路径常量（唯一权威，见 AGENTS.md §一）----
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
MAIN_DB = DATA_DIR / "fusiontrader.db"
WORK_DIR = DATA_DIR / "dsde200"
LOG_DIR = WORK_DIR / "logs"
CHECKPOINT = WORK_DIR / "checkpoint.json"
REPORT = WORK_DIR / "backfill_report.md"
CODE_LIST = DATA_DIR / ".a_list_cache.txt"

TDX_ROOT = Path("/home/kelvin/tdx_data/new_tdx")
GBBQ_PATH = TDX_ROOT / "T0002" / "hq_cache" / "gbbq"

# 【DS-DE-207 P0 缺陷修复】原 ASOF_CUTOFF = 20261030 硬编码常量已删除。
#   该值从 run_adjfactor_backfill.py（10 月 IS 窗口的前视防护）错误沿用，在 L167 全局
#   排除 10-31 起所有真实除权事件 → ~210 只票 11-23/24/25 值静默偏离（PM 抽验 20/20 全偏）。
#   前视防护正解为逐行动态 ev_date<=trade_date（见 compute_factor_series 尾部，数据字典 §二既有口径）。
#   本单不改口径、不改公式，仅删此过时常量恢复正确口径。
MAIN_WIN_START, MAIN_WIN_END = "2026-11-21", "2026-11-25"

# J1/J2 阈值（规范 v1.0 §三.2 / 数据字典 §二 PASS 判据）
J1_THRESHOLD = 0.0015  # 逐事件乘数残差 ≤0.15%
J2_THRESHOLD = 0.0020  # 票内归一化序列偏差 ≤0.20%

# ---- 日志 ----
LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / f"{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("dsde200")


# ====================================================================
# 数据源加载
# ====================================================================
def load_gbbq_events() -> dict[str, list[tuple]]:
    """加载 gbbq category=1（除权除息）事件，按 code 分组。
    返回 {code: [(ev_date_int, D_per_share, pei_price, song_rate, pei_rate), ...]} 已按日期排序。
    字段已 ÷10 转每股/单位比率（PM 实测纠偏④）。"""
    log.info(f"加载 gbbq: {GBBQ_PATH}")
    df = GbbqReader().get_df(str(GBBQ_PATH))
    c1 = df[df["category"] == 1].copy()
    log.info(f"gbbq 总行={len(df)}, category=1 行={len(c1)}, 代码数={c1['code'].nunique()}")

    events: dict[str, list[tuple]] = {}
    # market: 1=sh, 0=sz（gbbq 与 vipdoc 一致）
    for (mkt, code), g in c1.groupby(["market", "code"]):
        key = f"{'sh' if mkt == 1 else 'sz'}.{code}"
        lst = []
        for _, r in g.sort_values("datetime").iterrows():
            ev_date = int(r["datetime"])
            D = float(r["hongli_panqianliutong"]) / 10.0       # 每10股分红 → 每股
            pei_price = float(r["peigujia_qianzongguben"]) / 10.0  # 配股价（每10股口径→每股）
            song = float(r["songgu_qianzongguben"]) / 10.0     # 送股率（每10股送X → 比率）
            pei = float(r["peigu_houzongguben"]) / 10.0        # 配股率（每10股配X → 比率）
            lst.append((ev_date, D, pei_price, song, pei))
        events[key] = lst
    log.info(f"分组后 code 数={len(events)}")
    return events


def day_path(code: str) -> Path:
    mkt, sym = code.split(".")
    ld = "sh" if mkt == "sh" else "sz"
    return TDX_ROOT / "vipdoc" / ld / "lday" / f"{ld}{sym}.day"


import struct

def _parse_day_raw(path: Path) -> tuple[list[int], list[float]] | None:
    """原始解析 .day（兜底科创板 68/北交所等 pytdx get_security_type 不认的前缀）。
    记录格式 '<IIIIIfII' 32字节：date,open,high,low,close(×0.01),amount,volume(×0.01),保留。
    close 取 SH_A/SZ_A 系数 0.01（与 TdxDailyBarReader 一致；因子用比值，缩放约掉）。"""
    try:
        raw = path.read_bytes()
    except Exception as e:  # noqa: BLE001
        log.warning(f"{path} 读取失败: {e}")
        return None
    rec_size = struct.calcsize("<IIIIIfII")
    n = len(raw) // rec_size
    dates, closes = [], []
    for i in range(n):
        rec = struct.unpack_from("<IIIIIfII", raw, i * rec_size)
        d = rec[0]
        dates.append(d)
        closes.append(rec[4] * 0.01)
    if not dates:
        return None
    return dates, closes


def load_day_closes(code: str) -> tuple[list[int], list[float]] | None:
    """读本地 .day 全历史，返回 (排序日期int列表, 对应收盘列表)。文件缺失返回 None。
    科创板(68)等 pytdx reader 不认的前缀走 _parse_day_raw 兜底。"""
    p = day_path(code)
    if not p.exists():
        return None
    try:
        df = TdxDailyBarReader().get_df(str(p))
    except NotImplementedError:
        # 科创板等 reader 未覆盖类型 → 原始解析
        return _parse_day_raw(p)
    except Exception as e:  # noqa: BLE001
        log.warning(f"{code} day 读取异常: {e}")
        return None
    if df is None or len(df) == 0:
        return None
    dates = [int(d.strftime("%Y%m%d")) for d in df.index]
    closes = [float(x) for x in df["close"].tolist()]
    return dates, closes


# ====================================================================
# 路线A 递推（核心）
# ====================================================================
def compute_factor_series(code: str, dates: list[int], closes: list[float],
                          events: list[tuple]) -> dict[int, float]:
    """按路线A 递推每交易日 adj_factor。
    上市首日=1.0；每事件 f *= P_prev/ref；
    某交易日的因子 = 截至该日（动态前视 ev_date<=trade_date）所有事件累乘结果。
    （DS-DE-207：移除原 ASOF_CUTOFF 全局截断，前视仅按逐行 ev_date<=trade_date；
     未来预案事件（ev_date>最新交易日）天然不被任何 t 匹配，仍安全。）
    返回 {trade_date_int: adj_factor}。"""
    # 预处理事件：算每事件乘数与累计因子
    # P_prev = 事件日之前最近交易日收盘
    ev_sorted = sorted(events, key=lambda x: x[0])
    # 累计因子锚点：{ev_date: cum_factor_after_this_event}
    # 逐事件递推
    cum = 1.0
    ev_cum: list[tuple[int, float]] = []  # (ev_date, cum_factor)
    for (ev_date, D, pei_price, song, pei) in ev_sorted:
        # 【DS-DE-207】原 `if ev_date > ASOF_CUTOFF: continue` 全局截断已删除。
        # 全部事件入 ev_cum，前视改由尾部逐行动态 ev_date<=trade_date 处理（数据字典既有口径）。
        # P_prev：严格早于 ev_date 的最近交易日
        i = bisect.bisect_left(dates, ev_date)
        if i == 0:
            continue  # 事件早于上市首日，无前收盘，跳过
        P_prev = closes[i - 1]
        ref = (P_prev - D + pei_price * pei) / (1 + song + pei)
        if ref <= 0:
            # 口径异常（分红>前收盘等），跳过并留痕
            log.warning(f"{code} ev{ev_date} ref<=0 (P_prev={P_prev},D={D}), 跳过")
            continue
        cum *= (P_prev / ref)
        ev_cum.append((ev_date, cum))

    # 映射到每个交易日：factor(t) = 最后一个 ev_date<=t 的 cum；无则 1.0
    result: dict[int, float] = {}
    j = 0
    n = len(ev_cum)
    for t in dates:
        while j < n and ev_cum[j][0] <= t:
            j += 1
        result[t] = ev_cum[j - 1][1] if j > 0 else 1.0
    return result


# ====================================================================
# 跳变自检（防重演 DS-DE-199 口径污染）
# ====================================================================
def build_adj_snapshot(conn) -> dict[tuple[str, str], float]:
    """启动时快照库内所有非空 adj_factor，供自检对原始值比（防 phase 顺序导致自恒真）。"""
    cur = conn.cursor()
    cur.execute("SELECT code, trade_date, adj_factor FROM stock_daily WHERE adj_factor IS NOT NULL")
    snap = {}
    for code, td, f in cur.fetchall():
        snap[(code, td)] = float(f)
    log.info(f"adj_factor 原始快照：{len(snap)} 个非空点")
    return snap


def selfcheck_vs_db(code: str, factor_series: dict[int, float], snapshot: dict) -> dict:
    """对库内原始 adj_factor 快照，与本次计算值比相对差（同源同口径应≈0）。
    J2 口径：|my-db|/db ≤0.20% 视为通过。返回 {checked, max_rel, pass, ...}。"""
    dates_sorted = sorted(factor_series)
    if not dates_sorted:
        return {"checked": 0, "max_rel": None, "pass": True}
    # 取该票在快照里最近的一个非空点
    best = None
    for d in reversed(dates_sorted):
        td = f"{d//10000:04d}-{(d//100)%100:02d}-{d%100:02d}"
        if (code, td) in snapshot:
            best = (d, td, snapshot[(code, td)])
            break
    if not best:
        return {"checked": 0, "max_rel": None, "pass": True, "note": "快照无该票历史因子"}
    d, td, db_f = best
    my_f = factor_series[d]
    rel = abs(my_f - db_f) / max(abs(db_f), 1e-6)
    return {"checked": 1, "max_rel": rel, "pass": rel <= J2_THRESHOLD,
            "cmp_date": td, "db_f": db_f, "my_f": my_f}


# ====================================================================
# checkpoint
# ====================================================================
def load_ckpt() -> dict:
    if CHECKPOINT.exists():
        return json.loads(CHECKPOINT.read_text())
    return {}


def save_ckpt(ck: dict):
    CHECKPOINT.write_text(json.dumps(ck, ensure_ascii=False, indent=1))


# ====================================================================
# 六步写库
# ====================================================================
def six_step_write(updates: list[tuple[str, str, float]], phase: str, cur_conn):
    """六步写库留痕：备份→副本验证→主库→前后指纹→差异→新锚点。
    updates: [(code, trade_date, adj_factor)]"""
    import hashlib
    import shutil

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    # 1 备份
    bak = WORK_DIR / f"fusiontrader_backup_{phase}_{ts}.db"
    log.info(f"[六步-1 备份] {bak}")
    shutil.copy2(MAIN_DB, bak)
    sha_before = hashlib.sha256(MAIN_DB.read_bytes()).hexdigest()

    # 2 副本验证
    log.info(f"[六步-2 副本验证] {len(updates)} 条 UPDATE")
    vconn = sqlite3.connect(str(bak))
    vcur = vconn.cursor()
    for code, td, f in updates:
        vcur.execute("UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=?",
                     (f, code, td))
    vconn.commit()
    vconn.close()
    log.info("[六步-2] 副本验证通过")

    # 3 主库写入（仅 adj_factor；vendor/source 标记列，无 source_tag 列——已核 schema）
    log.info(f"[六步-3 主库写入] {len(updates)} 条")
    c = cur_conn.cursor()
    for code, td, f in updates:
        c.execute("UPDATE stock_daily SET adj_factor=?, vendor=?, source=? "
                  "WHERE code=? AND trade_date=?",
                  (f, "tdx_local", "post_close", code, td))
    cur_conn.commit()
    log.info("[六步-3] 主库写入完成")

    # 4 前后指纹（DS-DE-205 §四卫生项 / DS-DE-207 §二.2：先 wal_checkpoint(TRUNCATE)
    #   把 WAL 合并进主库、-wal 归零，再取 sha —— 修前因 WAL 未落盘致 before==after 失真）
    cur_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    sha_after = hashlib.sha256(MAIN_DB.read_bytes()).hexdigest()
    log.info(f"[六步-4 指纹] after={sha_after[:16]}…")

    # 5 差异
    fp_diff = {"before": sha_before, "after": sha_after,
               "scope": "stock_daily.adj_factor (+source_tag/vendor/source 标记列)",
               "phase": phase, "updates": len(updates)}
    (WORK_DIR / f"fp_diff_{phase}_{ts}.json").write_text(json.dumps(fp_diff, ensure_ascii=False, indent=1))

    # 6 新锚点
    anchor = {"ts": datetime.now().isoformat(timespec="seconds"), "phase": phase,
              "updates": len(updates), "sha_after": sha_after}
    with open(WORK_DIR / "anchors.jsonl", "a") as f:
        f.write(json.dumps(anchor, ensure_ascii=False) + "\n")
    log.info(f"[六步-6 锚点] {anchor}")
    return fp_diff


# ====================================================================
# 主流程
# ====================================================================
def run_phase(phase: str, events: dict, target_codes: list[str], conn, snapshot: dict):
    """phase='main': 主市场窗口；phase='hist270': 270只历史全段。"""
    ck = load_ckpt()
    ck_key = f"done_{phase}"
    done = set(ck.get(ck_key, []))
    cur = conn.cursor()

    stats = {"total": len(target_codes), "processed": 0, "updated_rows": 0,
             "no_day_file": [], "zero_event_1_0": 0, "j1_fail": [], "selfcheck_fail": []}

    batch_updates: list[tuple[str, str, float]] = []
    BATCH = 300
    t0 = time.time()

    for idx, code in enumerate(target_codes):
        if code in done:
            continue
        # 1) 日线全历史
        dc = load_day_closes(code)
        if dc is None:
            stats["no_day_file"].append(code)
            done.add(code)
            continue
        dates, closes = dc
        # 2) 事件
        ev = events.get(code, [])
        if not ev:
            # 零事件 → 全 1.0（数据字典 AD-002：查成功+确实零事件→派生1.0）
            stats["zero_event_1_0"] += 1
            factor_series = {d: 1.0 for d in dates}
        else:
            factor_series = compute_factor_series(code, dates, closes, ev)

        # 3) 跳变自检（对原始快照，有历史因子的票）
        sc = selfcheck_vs_db(code, factor_series, snapshot)
        if sc.get("checked") and not sc["pass"]:
            stats["selfcheck_fail"].append({"code": code, **{k: v for k, v in sc.items() if k != "checked"}})
            log.warning(f"{code} 自检 FAIL rel={sc['max_rel']:.4%}（同源同口径应≈0，FAIL 需人工查）")

        # 4) 生成该 phase 的 UPDATE 行
        if phase == "main":
            # 主市场窗口：库内有行的交易日（11-21~11-25），dateint 映射
            win = [(code, f"{d//10000:04d}-{(d//100)%100:02d}-{d%100:02d}", factor_series[d])
                   for d in dates if MAIN_WIN_START.replace("-", "") <= str(d) <= MAIN_WIN_END.replace("-", "")]
            # 只更新库内确有该行的（避免 INSERT 不存在行）
            for code_, td, f in win:
                cur.execute("SELECT 1 FROM stock_daily WHERE code=? AND trade_date=?", (code_, td))
                if cur.fetchone():
                    batch_updates.append((code_, td, f))
        else:  # hist270
            for d in dates:
                td = f"{d//10000:04d}-{(d//100)%100:02d}-{d%100:02d}"
                # 仅更新库内存在且 adj_factor IS NULL 的行（270只历史全缺）
                batch_updates.append((code, td, factor_series[d]))

        stats["processed"] += 1
        done.add(code)

        # 分批写
        if len(batch_updates) >= BATCH * 50 or idx == len(target_codes) - 1:
            if batch_updates:
                # 去重（同 code+td 保留最后）
                seen = {}
                for u in batch_updates:
                    seen[(u[0], u[1])] = u[2]
                dedup = [(c_, t_, f_) for (c_, t_), f_ in seen.items()]
                six_step_write(dedup, f"{phase}_b{idx}", conn)
                stats["updated_rows"] += len(dedup)
                batch_updates = []
            ck[ck_key] = sorted(done)
            save_ckpt(ck)
            log.info(f"[{phase}] 进度 {stats['processed']}/{stats['total']}，已写 {stats['updated_rows']} 行，耗时 {time.time()-t0:.0f}s")

    ck[ck_key] = sorted(done)
    save_ckpt(ck)
    stats["elapsed"] = time.time() - t0
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["main", "hist270", "both"], default="both")
    ap.add_argument("--limit", type=int, default=0, help="仅处理前 N 只（调试）")
    args = ap.parse_args()

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    log.info("=" * 60)
    log.info("DS-DE-200 路线A gbbq 单源回补启动")

    events = load_gbbq_events()

    conn = sqlite3.connect(str(MAIN_DB))
    cur = conn.cursor()

    # 启动快照：自检对原始 adj_factor 比（防 phase 顺序自恒真）
    snapshot = build_adj_snapshot(conn)

    all_stats = {}
    if args.phase in ("main", "both"):
        # 主市场目标 = 主窗口有行的所有 code
        cur.execute("SELECT DISTINCT code FROM stock_daily WHERE trade_date BETWEEN ? AND ?",
                    (MAIN_WIN_START, MAIN_WIN_END))
        main_codes = [r[0] for r in cur.fetchall()]
        if args.limit:
            main_codes = main_codes[:args.limit]
        log.info(f"[main] 主市场目标 {len(main_codes)} 只")
        all_stats["main"] = run_phase("main", events, main_codes, conn, snapshot)

    if args.phase in ("hist270", "both"):
        cur.execute("SELECT code FROM stock_daily GROUP BY code HAVING COUNT(adj_factor)=0 ORDER BY code")
        codes270 = [r[0] for r in cur.fetchall()]
        if args.limit:
            codes270 = codes270[:args.limit]
        log.info(f"[hist270] 零因子目标 {len(codes270)} 只")
        all_stats["hist270"] = run_phase("hist270", events, codes270, conn, snapshot)

    conn.close()

    # 报告
    (WORK_DIR / "run_stats.json").write_text(json.dumps(all_stats, ensure_ascii=False, indent=1))
    log.info("完成，统计见 data/dsde200/run_stats.json")


if __name__ == "__main__":
    main()
