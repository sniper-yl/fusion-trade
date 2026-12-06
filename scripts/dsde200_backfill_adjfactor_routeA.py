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

【SL-DE-130 改动（SL-AR-026 裁定(A) 落地 + SL-QA-106 R-1 返工，改动行清单见交付件）】
  ① 连续性闸门改「库内锚点续算」：填充值 = 库内锚点日 adj_factor × 事件增量（AD-012），
    不再以「库内 vs 路线A >0.2%」拦截（裁定 §零/§一.3）；锚点缺失票留 NULL 登记（no_anchor 桶）。
  ② 只填 adj_factor IS NULL 的行：SL-DE-129 已填 9154 行与 match 票现值零动作（禁回改，派单 §三.1）。
  ③ R-1 修复（QA-106 F1）：副本验证改独立临时副本（copy2→UPDATE→unlink），备份本体保持写前状态
    并断言 size 不变；删除对备份的 rmtree 误用。
  ④ CLI：--db（R-2 幂等测试指向 /tmp 临时副本，checkpoint 随 OUT_DIR 改道不触生产）、
    --out-dir、--ignore-checkpoint（绕过 done_main 短路做真实重跑）。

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
from datetime import datetime, timedelta
from pathlib import Path

from pytdx.reader import GbbqReader, TdxDailyBarReader
import db_snapshot  # DS-DE-277：写库前快照统一助手

# ---- 路径常量（唯一权威，见 AGENTS.md §一）----
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
MAIN_DB = DATA_DIR / "fusiontrader.db"
WORK_DIR = DATA_DIR / "dsde200"
LOG_DIR = WORK_DIR / "logs"
CHECKPOINT = WORK_DIR / "checkpoint.json"
# 【SL-DE-130】运行期可覆盖（main() 按 CLI 参数赋值）：--db 指向 /tmp 临时副本仅用于 R-2 幂等测试，
# 此时 checkpoint 改道写取证目录（CKPT_PATH），绝不触碰生产 data/dsde200/checkpoint.json。
DB_PATH = MAIN_DB
CKPT_PATH = CHECKPOINT
IGNORE_CKPT = False
REPORT = WORK_DIR / "backfill_report.md"
CODE_LIST = DATA_DIR / ".a_list_cache.txt"
# SL-DE-129：取证目录（11-26/11-27 回补专用，不入 git）
OUT_DIR = DATA_DIR / "slde129"

# 【SL-DE-129】路径可覆盖：原硬编码 /home/kelvin 在本机不存在（TDX 已迁至 /home/super）。
# 保留 TDX_DIR 环境变量约定（与 scripts/parse_minute_store.py 一致）。
TDX_ROOT = Path(os.environ.get("TDX_DIR", "/home/super/tdx_data/new_tdx"))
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
    # 【SL-DE-130】checkpoint 路径改走 CKPT_PATH（--db 为临时副本时随 OUT_DIR 改道，防污染生产状态）
    if CKPT_PATH.exists():
        return json.loads(CKPT_PATH.read_text())
    return {}


def save_ckpt(ck: dict):
    CKPT_PATH.write_text(json.dumps(ck, ensure_ascii=False, indent=1))


# ====================================================================
# SL-DE-129 新增：gbbq 覆盖度守卫 / 表级指纹 / 缺口清单
# ====================================================================
def start_prev_day(day: str) -> str:
    """返回 day 的前一自然日（YYYY-MM-DD），用于「窗口前既有行不变」指纹上界。"""
    d = datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def gbbq_coverage(events: dict[str, list[tuple]]) -> int:
    """返回 gbbq category=1 事件的最大日期（int YYYYMMDD）。"""
    mx = 0
    for lst in events.values():
        for e in lst:
            if e[0] > mx:
                mx = e[0]
    return mx


def assert_gbbq_covers(events: dict, win_end: str):
    """【R2】gbbq 未覆盖窗口末即拒绝执行——证据不足不得判「零事件」（禁填 1.0）。"""
    mx = gbbq_coverage(events)
    need = int(win_end.replace("-", ""))
    if mx < need:
        raise SystemExit(
            f"[R2 拒绝执行] gbbq 事件最大日期 {mx} < 窗口末 {need}："
            f"事件窗口不全，无法判定零事件，禁止回补（不得填 1.0）")
    log.info(f"[守卫] gbbq 覆盖检查通过：max_ev={mx} >= 窗口末 {need}")


def all_table_fp(db_path: Path) -> dict[str, dict]:
    """全表 md5 指纹（表级），用于 changed / unexpected 判定。"""
    import hashlib
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    fp: dict[str, dict] = {}
    for t in tabs:
        h = hashlib.md5()
        rows = 0
        try:
            for row in con.execute(f'SELECT * FROM "{t}"'):
                h.update(repr(row).encode("utf-8", "replace"))
                rows += 1
            fp[t] = {"md5": h.hexdigest(), "rows": rows}
        except Exception as e:  # noqa: BLE001
            fp[t] = {"md5": f"ERR:{e}", "rows": -1}
    con.close()
    return fp


def day_agg_fp(db_path: Path, upto: str) -> dict[str, list]:
    """<= upto 的逐日 (行数, adj 求和) 指纹：证明既有行未被改动（R3）。"""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    out: dict[str, list] = {}
    for td, n, s in con.execute(
            "SELECT trade_date, COUNT(*), ROUND(COALESCE(SUM(adj_factor),0),6) "
            "FROM stock_daily WHERE trade_date<=? GROUP BY trade_date ORDER BY trade_date",
            (upto,)):
        out[td] = [n, s]
    con.close()
    return out


# ====================================================================
# 六步写库
# ====================================================================
def six_step_write(updates: list[tuple[str, str, float]], phase: str, cur_conn,
                   start: str | None = None, end: str | None = None,
                   fp_before: dict | None = None, agg_before: dict | None = None):
    """六步写库留痕：作用域守卫→备份→幂等守卫+副本验证→主库→前后指纹→差异→锚点。
    updates: [(code, trade_date, adj_factor)]
    start/end: 允许改动的日期窗口（SL-DE-129 起必填；越界即拒绝写入，R3）。
    fp_before/agg_before: 写前表级/逐日指纹（由调用方在写库前采集）。"""
    import shutil

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ev = OUT_DIR / f"{phase}_{ts}"
    ev.mkdir(parents=True, exist_ok=True)

    # ---- 0 作用域守卫（R3：越界即停，零写入）----
    if start and end:
        bad = [(c, t) for c, t, _f in updates if not (start <= t <= end)]
        if bad:
            raise SystemExit(f"[R3 守卫] {len(bad)} 条越界（不在 {start}~{end}）："
                             f"{bad[:5]} -> 拒绝写入，DB 未动")
    seen: dict[tuple[str, str], float] = {}
    dup = 0
    for c_, t_, f_ in updates:
        if (c_, t_) in seen:
            dup += 1
        seen[(c_, t_)] = f_
    if dup:
        log.warning(f"[幂等守卫] 去重 {dup} 条重复 (code,trade_date)")
    upd = [(c_, t_, f_) for (c_, t_), f_ in seen.items()]

    # ---- 1 备份（sqlite backup API 一致性快照，不整库复制进仓库）----
    bak = ev / "backup_before.db"
    src = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    dst = sqlite3.connect(str(bak))
    src.backup(dst)
    dst.close()
    src.close()
    bak_size = bak.stat().st_size
    log.info(f"[六步-1 备份] {bak} size={bak_size}")

    # ---- 2 幂等守卫 + 副本验证 ----
    c = cur_conn.cursor()
    todo, skipped_same, skipped_norow = [], 0, 0
    for code, td, f in upd:
        row = c.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?",
                        (code, td)).fetchone()
        if row is None:
            skipped_norow += 1
            continue
        if row[0] is not None and abs(float(row[0]) - f) <= 1e-12:
            skipped_same += 1
            continue
        todo.append((code, td, f))
    log.info(f"[六步-2 幂等守卫] 待写 {len(todo)}；已同值跳过 {skipped_same}；库内无行 {skipped_norow}")

    # 【SL-DE-130 R-1 修复 · QA-106 F1】副本验证改在独立临时副本上执行：
    #   原实现对 backup_before.db 直接 UPDATE（备份被原地改写为写后状态，写前快照丢失），
    #   且以 shutil.rmtree 删除单文件必然失败被静默吞掉。现改为 copy2 出独立副本 → 副本回验 →
    #   unlink 副本；备份本体保持写前状态，并断言其 size 与创建时一致（不一致即中止）。
    replica = ev / "replica_verify.db"
    db_snapshot.replica(bak, replica)
    try:
        vconn = sqlite3.connect(str(replica))
        try:
            vconn.execute("BEGIN")
            for code, td, f in todo:
                vconn.execute("UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=?",
                              (f, code, td))
            vconn.commit()
            bad_rows = 0
            for code, td, f in todo:
                got = vconn.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?",
                                    (code, td)).fetchone()
                if got is None or abs(float(got[0]) - f) > 1e-12:
                    bad_rows += 1
        except Exception:
            vconn.rollback()
            raise
        finally:
            vconn.close()
    finally:
        replica.unlink(missing_ok=True)  # 【R-1】删副本（unlink 单文件），备份本体永不改写
    if bad_rows:
        raise SystemExit(f"[六步-2] 副本回验失败 {bad_rows} 行，中止（DB 未动）")
    if bak.stat().st_size != bak_size:
        raise SystemExit(f"[六步-2] 备份本体 size 变化 {bak_size} -> {bak.stat().st_size}，"
                         f"备份被污染，中止（DB 未动）")
    log.info(f"[六步-2 副本验证] {len(todo)} 条全部与预期逐位一致"
             f"（独立副本回验；备份本体未动 size={bak_size}）")

    # ---- 3 主库写入（单事务；仅 adj_factor + vendor/source 标记列）----
    log.info(f"[六步-3 主库写入] {len(todo)} 条")
    try:
        cur_conn.execute("BEGIN IMMEDIATE")
        for code, td, f in todo:
            cur_conn.execute("UPDATE stock_daily SET adj_factor=?, vendor=?, source=? "
                             "WHERE code=? AND trade_date=?",
                             (f, "tdx_local", "post_close", code, td))
        cur_conn.execute("COMMIT")
    except Exception:
        cur_conn.execute("ROLLBACK")
        raise
    log.info("[六步-3] 主库写入完成")

    # ---- 4 前后指纹（先 wal_checkpoint 再取，避免 WAL 未落盘失真）----
    cur_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    if fp_before is not None:
        fp_after = all_table_fp(DB_PATH)
        changed = [t for t in set(fp_before) | set(fp_after)
                   if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5")]
        unexpected = [t for t in changed if t != "stock_daily"]
    else:
        fp_after, changed, unexpected = {}, [], []
    log.info(f"[六步-4 指纹] changed={changed} unexpected={unexpected}")

    # ---- 5 差异（含窗口前逐日指纹不变校验）----
    agg_after = day_agg_fp(DB_PATH, start_prev_day(start)) if start else {}
    agg_changed = ([d for d in agg_before if agg_before.get(d) != agg_after.get(d)]
                   if agg_before is not None and start else [])
    fp_diff = {"before": fp_before, "after": fp_after,
               "changed": changed, "unexpected": unexpected,
               "pass": len(unexpected) == 0,
               "scope": "stock_daily.adj_factor (+vendor/source 标记列)",
               "phase": phase, "updates_applied": len(todo),
               "idempotent_skipped": skipped_same + skipped_norow,
               "prev_days_changed": agg_changed,
               "prev_days_unchanged": len(agg_changed) == 0}
    (ev / "fp_diff.json").write_text(json.dumps(fp_diff, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    if unexpected or agg_changed:
        raise SystemExit(f"[R3 FAIL] unexpected={unexpected} prev_days_changed={agg_changed[:5]}"
                         f" -> 改动溢出，立即停手报守门人")
    if not (ev / "fp_diff.json").exists():
        (WORK_DIR / f"fp_diff_{phase}_{ts}.json").write_text(
            json.dumps(fp_diff, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 6 锚点 ----
    anchor = {"ts": datetime.now().isoformat(timespec="seconds"), "phase": phase,
              "updates_applied": len(todo), "idempotent_skipped": skipped_same + skipped_norow,
              "changed": changed, "unexpected": unexpected}
    with open(OUT_DIR / "anchors.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(anchor, ensure_ascii=False) + "\n")
    log.info(f"[六步-6 锚点] {anchor}")
    return fp_diff


# ====================================================================
# 主流程
# ====================================================================
def run_phase(phase: str, events: dict, target_codes: list[str], conn, snapshot: dict,
              start: str | None = None, end: str | None = None,
              fp_before: dict | None = None, agg_before: dict | None = None,
              db_anchor: dict | None = None):
    """phase='main': 主市场窗口；phase='hist270': 270只历史全段。"""
    # 【SL-DE-130】IGNORE_CKPT=True 时跳过 checkpoint 短路（R-2 真实重跑/续算用），done 从零累计
    ck = {} if IGNORE_CKPT else load_ckpt()
    ck_key = f"done_{phase}"
    done = set(ck.get(ck_key, []))
    cur = conn.cursor()

    stats = {"total": len(target_codes), "processed": 0, "updated_rows": 0,
             "no_day_file": [], "zero_event_1_0": 0, "j1_fail": [], "selfcheck_fail": [],
             "event_unresolved": [], "anchor_mismatch": [],
             "no_anchor": [], "skipped_nonnull": 0}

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
            # 【SL-DE-130 · SL-AR-026 裁定(A)】连续性闸门改为「库内锚点续算」：
            #   填充值 = 库内锚点日 adj_factor × 事件增量（AD-012 现行公式），
            #   事件增量 = 路线A序列比 factor_series[t]/factor_series[锚点日]；
            #   无事件票增量=1.0 → 锚点值平移（裁定 §一.3）。
            #   不再以「库内 vs 路线A 重算 >0.2%」拦截（裁定 §零：637 只全量证 k 常数缩放、
            #   归一化后与路线A逐位等价，跳变全为历史配股旧公式，见裁定 §一）。
            a_iso = start_prev_day(MAIN_WIN_START)
            a_i = int(a_iso.replace("-", ""))
            db_a = db_anchor.get(code) if db_anchor is not None else None
            if db_anchor is not None and db_a is None:
                # 锚点缺失（锚点日库内无行情行/因子，如 11-25 停牌）→ 无从续算，留 NULL 登记（裁定 §四）。
                if code not in stats["no_anchor"]:
                    stats["no_anchor"].append(code)
                    log.warning(f"[连续性闸门·锚点续算] {code} 锚点日 {a_iso} 库内无行/因子 "
                                f"-> 留 NULL 登记（无从续算）")
                done.add(code)
                stats["processed"] += 1
                continue
            denom = factor_series.get(a_i) if db_anchor is not None else None
            if db_anchor is not None and denom is None:
                # .day 无锚点日 bar → 事件增量无从计算，留 NULL 登记。
                if code not in stats["no_anchor"]:
                    stats["no_anchor"].append(code)
                    log.warning(f"[连续性闸门·锚点续算] {code} .day 无锚点日 {a_iso} bar -> 留 NULL 登记")
                done.add(code)
                stats["processed"] += 1
                continue
            # 主市场窗口：库内有行的交易日；填充值 = 锚点 × 增量（db_anchor=None 时退回路线A绝对值，旧行为）
            win = [(code, f"{d//10000:04d}-{(d//100)%100:02d}-{d%100:02d}",
                    db_a * (factor_series[d] / denom) if db_anchor is not None else factor_series[d])
                   for d in dates if MAIN_WIN_START.replace("-", "") <= str(d) <= MAIN_WIN_END.replace("-", "")]
            for code_, td, f in win:
                # 【R1 守卫】该日之前存在除权事件，却算出 1.0 → 事件被跳过（ref<=0/i==0），
                # 不得以 1.0 冒充零事件：留 NULL 并登记，交人工核查。（如 sh.601399 = 裁定 E-4 人工核）
                if ev and any(e[0] <= int(td.replace("-", "")) for e in ev) \
                        and abs(f - 1.0) <= 1e-12:
                    if code not in stats["event_unresolved"]:
                        stats["event_unresolved"].append(code)
                    log.warning(f"[R1] {code} {td} 有除权事件但因子=1.0 -> 留 NULL 登记")
                    continue
                # 【SL-DE-130】只填库内 adj_factor IS NULL 的行：
                # 已填行（SL-DE-129 的 9154 行 + match 票现值）一律零动作，禁回改（派单 §三.1）。
                row = cur.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?",
                                  (code_, td)).fetchone()
                if row is None:
                    continue  # 库内无该行（避免 INSERT 不存在行，原行为不变）
                if row[0] is not None:
                    stats["skipped_nonnull"] += 1
                    continue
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
                six_step_write(dedup, f"{phase}_b{idx}", conn,
                               start=start, end=end,
                               fp_before=fp_before, agg_before=agg_before)
                stats["updated_rows"] += len(dedup)
                batch_updates = []
            ck[ck_key] = sorted(done)
            save_ckpt(ck)
            log.info(f"[{phase}] 进度 {stats['processed']}/{stats['total']}，已写 {stats['updated_rows']} 行，耗时 {time.time()-t0:.0f}s")

    ck[ck_key] = sorted(done)
    save_ckpt(ck)
    stats["elapsed"] = time.time() - t0
    return stats


def gap_report(conn, events: dict, stats: dict, start: str, end: str) -> dict:
    """【R4】逐日缺口清单：非空行 + 应留 NULL 逐票清单 = 当日总行数。
    每只 NULL 票必须能被归因（no_tdx_day_file / 事件窗口外 / 无法确证），
    否则计入 unknown_null → 调用方据此报 FAIL（不得报「全部完成」）。"""
    cur = conn.cursor()
    no_day = set(stats.get("no_day_file", []))
    unresolved = set(stats.get("event_unresolved", []))
    anchor_mis = set(stats.get("anchor_mismatch", []))
    no_anchor = set(stats.get("no_anchor", []))  # 【SL-DE-130】锚点缺失桶（11-25 无行情行/无 bar）
    out: dict[str, dict] = {}
    d = datetime.strptime(start, "%Y-%m-%d")
    d_end = datetime.strptime(end, "%Y-%m-%d")
    while d <= d_end:
        td = d.strftime("%Y-%m-%d")
        rows = [r[0] for r in cur.execute(
            "SELECT code FROM stock_daily WHERE trade_date=? ORDER BY code", (td,))]
        nonnull, nulls = [], []
        for code in rows:
            v = cur.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?",
                            (code, td)).fetchone()
            (nonnull if v and v[0] is not None else nulls).append(code)
        registry, unknown = {}, []
        for code in nulls:
            if code in no_anchor:
                registry[code] = "no_db_anchor_11-25_row_missing"  # 【SL-DE-130】锚点缺失，无从续算
            elif code in anchor_mis:
                registry[code] = "prev_anchor_mismatch_db_vs_routeA_gt_0.2pct"
            elif code in unresolved:
                registry[code] = "event_unresolved_manual_check"
            elif code in no_day:
                registry[code] = "no_tdx_day_file"
            else:
                unknown.append(code)
                registry[code] = "UNREGISTERED"
        out[td] = {"total": len(rows), "nonnull": len(nonnull),
                   "null_count": len(nulls), "null_registry": registry,
                   "unknown_null": unknown,
                   "balanced": len(nonnull) + len(nulls) == len(rows)}
        log.info(f"[R4] {td}: 总 {len(rows)} = 非空 {len(nonnull)} + NULL {len(nulls)}"
                 f"（已登记 {len(nulls)-len(unknown)}，未登记 {len(unknown)}）")
        d += timedelta(days=1)
    return out


def main():
    global MAIN_WIN_START, MAIN_WIN_END, DB_PATH, CKPT_PATH, IGNORE_CKPT, OUT_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["main", "hist270", "both"], default="both")
    ap.add_argument("--limit", type=int, default=0, help="仅处理前 N 只（调试）")
    # 【SL-DE-129】窗口参数化：默认值与既有硬编码完全一致（11-21~11-25），旧行为不变
    ap.add_argument("--start", default=MAIN_WIN_START, help="窗口起（含）YYYY-MM-DD")
    ap.add_argument("--end", default=MAIN_WIN_END, help="窗口止（含）YYYY-MM-DD")
    # 【SL-DE-130】测试/取证参数：--db 仅允许指向 R-2 幂等测试用的 /tmp 临时副本；
    # --ignore-checkpoint 绕过 done_main 短路（真实重跑/续算）；测试副本的 checkpoint 改道取证目录。
    ap.add_argument("--db", default=str(MAIN_DB),
                    help="目标库路径（默认生产库 data/fusiontrader.db；R-2 测试指向 /tmp 临时副本）")
    ap.add_argument("--out-dir", default=None, help="取证输出目录（默认 data/slde129）")
    ap.add_argument("--ignore-checkpoint", action="store_true",
                    help="忽略 checkpoint 短路（真实重跑幂等证据 R-2 / SL-DE-130 续算）")
    # 【DS-DE-242】新增可选 checkpoint 路径：日更入口（常态运行时 DB=生产库）用独立 checkpoint，
    #   避免改写 data/dsde200 的历史续算状态；不传时行为与旧版完全一致。
    ap.add_argument("--ckpt-path", default=None,
                    help="checkpoint 路径（可选；日更入口隔离生产 dsde200 checkpoint 用）")
    args = ap.parse_args()
    MAIN_WIN_START, MAIN_WIN_END = args.start, args.end
    DB_PATH = Path(args.db)
    if args.out_dir:
        OUT_DIR = Path(args.out_dir)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    IGNORE_CKPT = args.ignore_checkpoint
    if args.ckpt_path:
        CKPT_PATH = Path(args.ckpt_path)
    elif DB_PATH.resolve() != MAIN_DB.resolve():
        CKPT_PATH = OUT_DIR / "checkpoint_test.json"  # 测试副本：checkpoint 不写生产 dsde200
    log.info(f"[SL-DE-130] DB_PATH={DB_PATH} OUT_DIR={OUT_DIR} "
             f"IGNORE_CKPT={IGNORE_CKPT} CKPT_PATH={CKPT_PATH}")

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    log.info("=" * 60)
    log.info(f"DS-DE-200 路线A gbbq 单源回补启动 · 窗口 {MAIN_WIN_START}~{MAIN_WIN_END}")
    log.info(f"TDX_ROOT={TDX_ROOT}  gbbq={GBBQ_PATH}  exists={GBBQ_PATH.exists()}")
    if not GBBQ_PATH.exists():
        raise SystemExit(f"[R2 拒绝执行] gbbq 不存在：{GBBQ_PATH}（证据不足，不得回补）")

    events = load_gbbq_events()
    if args.phase in ("main", "both"):
        assert_gbbq_covers(events, MAIN_WIN_END)

    conn = sqlite3.connect(str(DB_PATH))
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
        log.info("[main] 采集写前指纹（全表 md5 + 窗口前逐日指纹），约需 3~5 分钟…")
        fp_before = all_table_fp(DB_PATH)
        agg_before = day_agg_fp(DB_PATH, start_prev_day(MAIN_WIN_START))
        (OUT_DIR / "fingerprint_before.json").write_text(
            json.dumps({"as_of": datetime.now().isoformat(timespec="seconds"),
                        "window": [MAIN_WIN_START, MAIN_WIN_END],
                        "tables": fp_before,
                        "prev_days": agg_before}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        # 连续性闸门基准：窗口前一日（11-25）库内非空 adj_factor
        a_date = start_prev_day(MAIN_WIN_START)
        db_anchor = {r[0]: float(r[1]) for r in cur.execute(
            "SELECT code, adj_factor FROM stock_daily WHERE trade_date=? AND adj_factor IS NOT NULL",
            (a_date,))}
        log.info(f"[连续性闸门] 锚点日 {a_date} 库内非空 {len(db_anchor)} 只")
        all_stats["main"] = run_phase("main", events, main_codes, conn, snapshot,
                                      start=MAIN_WIN_START, end=MAIN_WIN_END,
                                      fp_before=fp_before, agg_before=agg_before,
                                      db_anchor=db_anchor)

    if args.phase in ("hist270", "both"):
        cur.execute("SELECT code FROM stock_daily GROUP BY code HAVING COUNT(adj_factor)=0 ORDER BY code")
        codes270 = [r[0] for r in cur.fetchall()]
        if args.limit:
            codes270 = codes270[:args.limit]
        log.info(f"[hist270] 零因子目标 {len(codes270)} 只")
        all_stats["hist270"] = run_phase("hist270", events, codes270, conn, snapshot)

    # ---- SL-DE-129 R4：逐日缺口清单（非空 + 应留 NULL 登记 = 当日总行数）----
    if args.phase in ("main", "both") and "main" in all_stats:
        gap = gap_report(conn, events, all_stats["main"], MAIN_WIN_START, MAIN_WIN_END)
        (OUT_DIR / "gap_report.json").write_text(
            json.dumps(gap, ensure_ascii=False, indent=1), encoding="utf-8")
        all_stats["gap"] = {d: {"total": v["total"], "nonnull": v["nonnull"],
                                "null": v["null_count"], "balanced": v["balanced"]}
                            for d, v in gap.items()}
        bad = [d for d, v in gap.items() if not v["balanced"] or v["unknown_null"]]
        if bad:
            log.error(f"[R4 FAIL] 缺口未登记：{bad} 详见 data/slde129/gap_report.json")
            conn.close()
            raise SystemExit(f"[R4 FAIL] 存在既未填值又未登记的票：{bad}")
        log.info(f"[R4] 缺口清单完整：{ {d: (v['nonnull'], v['null_count']) for d, v in gap.items()} }")

    conn.close()

    # 报告（【SL-DE-130】写 OUT_DIR 带时戳，不覆盖 data/dsde200 历史 run_stats.json）
    stats_path = OUT_DIR / f"run_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    stats_path.write_text(json.dumps(all_stats, ensure_ascii=False, indent=1))
    log.info(f"完成，统计见 {stats_path}")


if __name__ == "__main__":
    main()
