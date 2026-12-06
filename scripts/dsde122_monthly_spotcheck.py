# -*- coding: utf-8 -*-
"""DS-DE-122 / DS-DE-217 · 抽查机制制度化月度自动告警作业

DS-DE-217（2026-11-28）改造：核对源从旧网关切换为**交易所官网**（深交所 A 股列表 / 上交所股本结构），
Ubuntu 纯 HTTP、无凭证可独立运行。
DS-DE-251（2026-12-02）：按用户裁定**放弃备源兜底**（备源已废止），本脚本收口为**单一交易所官方源**；
`--source` 仅接受 exchange，传入其他值明确拒绝（exit≠0），不静默回退、不新增备用源。

依据：
  - 架构判定-DS-AR-065 v2（2026-11-28）：交易所官方发布的流通股本＝事实型一手数据，
    按 SL-212 §四.2 / PM-015 事实型单源口径，不要求 A 类独立双源；分档 A，派阶段二。
  - 裁定-SL-220 §四/§五：NeoData 抽查 FAIL 裁撤；本脚本不含 NeoData 任何调用/配置/硬编码。
  - 需求规格-SL-214 §三 R1~R6/§四 V1~V8：月度 1 次、留痕 run_/audit_/error_、阈值 0.1% 硬编码、
    禁造数 NOT_RUN、mode=ro 只读、禁写"双源交叉验证通过"（PM-088）。

本作业范围（流通市值 DA-CMN-06 抽查项）：
  主源＝本地 share_capital.circulating_shares（巨潮"已流通股份"，**不含限售**，变动日粒度）
         × stock_daily.close；比对时按交易所"数据日期"对齐：本地取 change_date <= 数据日期 的最近一条。
  抽查源＝交易所官方（不同抽取路径，非巨潮同路径）：
    · 深市：深交所 A 股列表 ShowReport CATALOGID=1110 → agltgb（A股流通股本，亿股）
    · 沪市：上交所 commonQuery sqlId=COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C
            → A_UNLIMIT_VOL（无限售流通A股，万股）
  选样＝当期 universe_snapshot，流通市值升序三等分，各档等距取 4 只＝12 只（SL-DE-116 v2 同口径）
  阈值 0.1%（rel>0.001 → AUDIT 留痕）；缺失/不可用 → NOT_RUN 如实（R1 禁造数）

口径对齐（DS-AR-065 §4.3 / 派单 §七）：
  ① as-of：以交易所"数据日期"为基准日，本地取 change_date <= 数据日期 的最近一条；禁按"今天"取。
  ② 单位：亿股 ×1e8、万股 ×1e4，统一为"股"。
  ③ 精度：交易所展示值按位截断（实测 3.9459 亿 → 3.94），比对前将本地值按同一小数位截断，
     避免"源精度不足"被误判为 AUDIT；原始未截断 rel 仍写入 raw_rel 供审计。
  ④ 字段：只认"流通股本 / 无限售流通股"；异名/异义口径 → 告警"口径不可比"，不落结论（R1）。
  ⑤ 频率：本次"数据日期"与上次相同 → 记"无新增披露"并跳过，不判 AUDIT（R4）。

留痕（SL-214 R3）：
  成功  <work>/run_<YYYYMMDD_HHMMSS>.json    （source_tag/data_date/local_asof/source_url/逐标的 diff/计数）
  AUDIT <work>/audit_<YYYYMMDD_HHMMSS>.json  （差异标的：本地值/交易所值/rel/复核方向）
  失败  <work>/error_<YYYYMMDD_HHMMSS>.json  （端点不可用等，含 stack_trace；不写生产库）
  上次数据日期 <work>/last_data_date.json     （R4 无新增披露判定用）

用法：
  python scripts/dsde122_monthly_spotcheck.py                       # 唯一源：交易所官方
  python scripts/dsde122_monthly_spotcheck.py --source exchange     # 同上（显式）
  # --source 传入其他值 → 明确拒绝 exit 1（备源已废止，见 DS-DE-251）
  python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day  # 非交易日强制实跑（验收用）
  python scripts/dsde122_monthly_spotcheck.py --work-dir data/dsde217
"""
import argparse
import json
import math
import os
import sqlite3
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# [DE-275 磁盘层] 报告落盘前空间门槛（urlopen 已带 timeout 参数，网络层已合规）
sys.path.insert(0, str(ROOT / "scripts"))
import _disk_guard  # noqa: E402
import _proc_lock  # noqa: E402  # DS-DE-283：L348 曾用 _proc_lock 但缺 import → NameError
# DS-DE-145 R-6：计划任务以 python scripts/xxx.py 启动时 sys.path[0]=scripts/，
# 不含项目根目录 → from src.gateway_discover import 会 ModuleNotFoundError。
sys.path.insert(0, str(ROOT))

DB = ROOT / "data" / "fusiontrader.db"
CFG_EXCHANGE = ROOT / "config" / "dsde122" / "exchange_source.json"
WORK_DEFAULT = ROOT / "data" / "dsde122"
FLAG_THRESH = 0.001        # 0.1% 硬编码（SL-214 R5），不放宽
SAMPLES_PER_TIER = 4       # 三等分各 4 只 = 12 只（SL-DE-116 v2 同口径）
SOURCE_TAG_EXCHANGE = "exchange_official_gbjg"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


# ============================ 通用 ============================

def _now_ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _norm_date(s, fmt):
    s = (s or "").strip()
    if not s:
        return None
    if fmt == "yyyymmdd" and len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    return None


def _quantize_trunc(value_in_unit, decimals):
    """按交易所展示位数**截断**（实测深交所 3.9459 亿 → 3.94，非四舍五入）。"""
    f = 10 ** int(decimals)
    return math.floor(float(value_in_unit) * f + 1e-9) / f


def _http_json(url, referer, timeout, retry=1):
    """纯 HTTP GET → JSON。清空代理强制直连（承 SL-DE-094 东财教训）；失败重试 retry 次。"""
    last = None
    for attempt in range(int(retry) + 1):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Referer": referer, "Accept": "*/*"})
            op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with op.open(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
            return {"ok": True, "json": json.loads(body), "raw": body,
                    "ms": int((time.time() - t0) * 1000), "url": url}
        except Exception as e:
            last = {"ok": False, "err": f"{type(e).__name__}:{str(e)[:150]}",
                    "ms": int((time.time() - t0) * 1000), "url": url}
            if attempt < int(retry):
                time.sleep(1.0)
    return last


# ============================ 交易所源（DS-DE-217） ============================

def _exchange_result(ok, **kw):
    base = {"ok": ok, "float_shares": None, "data_date": None,
            "source_url": None, "raw_value": None, "unit": None,
            "compare_decimals": None, "multiplier": None, "raw_snippet": None, "reason": None}
    base.update(kw)
    return base


def _parse_exchange_row(row, cfg, source_url, raw_snippet):
    # R1 口径守卫：配置字段必须等于登记口径字段；异名异义（如总股本）→ 口径不可比，不落结论
    req = cfg.get("required_field")
    if req and cfg.get("field_shares") != req:
        return _exchange_result(False, reason="caliber_not_comparable",
                                source_url=source_url, raw_snippet=raw_snippet)
    raw = row.get(cfg["field_shares"])
    if raw is None or str(raw).strip() in ("", "-", "--"):
        return _exchange_result(False, reason="caliber_not_comparable",
                                source_url=source_url, raw_snippet=raw_snippet)
    # 上交所语义守卫：无限售流通股不得大于境内上市股份合计
    td_field = cfg.get("field_total_domestic")
    if td_field and row.get(td_field) not in (None, "", "-"):
        try:
            if float(str(raw).replace(",", "")) > float(str(row.get(td_field)).replace(",", "")) + 1e-6:
                return _exchange_result(False, reason="caliber_not_comparable",
                                        source_url=source_url, raw_snippet=raw_snippet)
        except Exception:
            return _exchange_result(False, reason="caliber_not_comparable",
                                    source_url=source_url, raw_snippet=raw_snippet)
    try:
        val = float(str(raw).replace(",", ""))
    except Exception:
        return _exchange_result(False, reason="caliber_not_comparable",
                                source_url=source_url, raw_snippet=raw_snippet)
    if val <= 0:
        return _exchange_result(False, reason="caliber_not_comparable",
                                source_url=source_url, raw_snippet=raw_snippet)
    return _exchange_result(
        True, float_shares=val * cfg["unit_multiplier"], data_date=None,
        source_url=source_url, raw_value=str(raw), unit=cfg["shares_unit"],
        compare_decimals=cfg.get("compare_decimals", 2),
        multiplier=cfg["unit_multiplier"], raw_snippet=raw_snippet)


def fetch_szse(num, cfg, timeout, retry):
    params = dict(cfg["fixed_params"])
    params[cfg["code_param"]] = num
    url = cfg["url"] + "?" + urllib.parse.urlencode(params)
    r = _http_json(url, cfg["referer"], timeout, retry)
    if not r.get("ok"):
        return _exchange_result(False, reason="endpoint_error", source_url=url, raw_snippet=r.get("err"))
    try:
        arr = r["json"]
        node = arr[0] if isinstance(arr, list) and arr else {}
        rows = node.get("data") or []
        if not rows:
            return _exchange_result(False, reason="code_not_found", source_url=url,
                                    raw_snippet=json.dumps(node.get("metadata") or {}, ensure_ascii=False)[:300])
        row = rows[0]
        res = _parse_exchange_row(row, cfg, url, json.dumps(row, ensure_ascii=False)[:400])
        res["data_date"] = _norm_date((node.get("metadata") or {}).get("subname"), cfg.get("date_format"))
        if res["ok"] and not res["data_date"]:
            return _exchange_result(False, reason="data_date_missing", source_url=url,
                                    raw_snippet=res["raw_snippet"])
        return res
    except Exception as e:
        return _exchange_result(False, reason=f"parse_fail:{type(e).__name__}", source_url=url,
                                raw_snippet=str(e)[:200])


def fetch_sse(num, cfg, timeout, retry):
    params = dict(cfg["fixed_params"])
    params[cfg["code_param"]] = num
    url = cfg["url"] + "?" + urllib.parse.urlencode(params)
    r = _http_json(url, cfg["referer"], timeout, retry)
    if not r.get("ok"):
        return _exchange_result(False, reason="endpoint_error", source_url=url, raw_snippet=r.get("err"))
    try:
        rows = (r["json"] or {}).get("result") or []
        if len(rows) > 1:
            rows = [x for x in rows if str(x.get(cfg["field_code"])) == str(num)]
        if not rows:
            return _exchange_result(False, reason="code_not_found", source_url=url,
                                    raw_snippet=json.dumps((r["json"] or {}).get("sqlId"), ensure_ascii=False))
        row = rows[0]
        res = _parse_exchange_row(row, cfg, url, json.dumps(row, ensure_ascii=False)[:400])
        res["data_date"] = _norm_date(row.get(cfg.get("field_date")), cfg.get("date_format"))
        if res["ok"] and not res["data_date"]:
            return _exchange_result(False, reason="data_date_missing", source_url=url,
                                    raw_snippet=res["raw_snippet"])
        return res
    except Exception as e:
        return _exchange_result(False, reason=f"parse_fail:{type(e).__name__}", source_url=url,
                                raw_snippet=str(e)[:200])


def fetch_exchange(code, cfg, timeout, retry):
    market, num = code.split(".", 1)
    src = None
    for key in ("szse", "sse"):
        if (cfg.get(key) or {}).get("market") == market:
            src = cfg[key]
            break
    if not src:
        return _exchange_result(False, reason="unsupported_market")
    if market == "sz":
        return fetch_szse(num, src, timeout, retry)
    return fetch_sse(num, src, timeout, retry)


# ============================ 业务公共 ============================

def is_trading_day(con, d):
    """DS-DE-118 稳健口径：周末硬跳过；trade_calendar 查询，缺行仅告警不误跳。
    DS-DE-250：让既有 is_open 列生效（现网 4128 行全为 1 → 行为零变化；注入 is_open=0 可验证节假日顺延）。"""
    wd = d.weekday()
    if wd >= 5:
        return False, "weekend", None
    r = con.execute("SELECT is_open FROM trade_calendar WHERE trade_date=?", (d.isoformat(),)).fetchone()
    if r:
        if int(r[0] or 0) == 0:
            return False, "calendar_closed", None
        return True, "in_calendar", None
    return True, "WARN_trade_calendar_row_missing", d.isoformat()


def sample_tiers(cur):
    """当期交易池：universe_snapshot included=1 · 最新期 × daily_market_cap 最新交易日，
    流通市值升序三等分，各档等距取 4 只＝12 只（SL-DE-116 v2 同口径·确定性非随机）。"""
    d = cur.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
    latest = cur.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    rows = cur.execute(
        "SELECT p.code, m.circulating_mv FROM universe_snapshot p "
        "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
        "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL AND m.circulating_mv>0 "
        "ORDER BY m.circulating_mv", (d, latest)).fetchall()
    n = len(rows)
    picked, seen = [], set()
    for ti in range(3):
        seg = rows[ti * n // 3:(ti + 1) * n // 3]
        step = max(1, len(seg) // 4)
        c = 0
        for i in range(0, len(seg), step):
            code, mv = seg[i]
            if code in seen:
                continue
            seen.add(code)
            picked.append((code, mv))
            c += 1
            if c >= SAMPLES_PER_TIER:
                break
    return picked, latest, n


def local_circ_shares(con, code, as_of):
    """本地 share_capital.circulating_shares（巨潮"已流通股份"，不含限售）：≤as_of 最近时点。"""
    r = con.execute(
        "SELECT circulating_shares, change_date FROM share_capital WHERE code=? AND change_date<=? "
        "AND circulating_shares IS NOT NULL ORDER BY change_date DESC LIMIT 1", (code, as_of)).fetchone()
    return r


def compare_one(code, mv, loc, ext, thresh):
    """单标的比对。返回 (result_item, audit_item|None)。"""
    item = {"code": code, "tier_mv": mv}
    local_v, local_asof = (loc[0], loc[1]) if loc else (None, None)
    if local_v is None:
        item.update({"status": "NOT_RUN", "reason": "local_share_capital_missing"})
        return item, None
    if not ext or not ext.get("ok"):
        item.update({"status": "NOT_RUN", "reason": (ext or {}).get("reason") or "exchange_not_returned",
                     "source_url": (ext or {}).get("source_url")})
        return item, None
    if not ext.get("data_date"):
        item.update({"status": "NOT_RUN", "reason": "exchange_data_date_missing",
                     "source_url": ext.get("source_url")})
        return item, None
    mult = ext["multiplier"]
    dec = ext["compare_decimals"]
    ext_v = float(ext["float_shares"])
    local_unit = local_v / mult
    local_unit_q = _quantize_trunc(local_unit, dec)
    ext_unit = ext_v / mult
    rel = abs(local_unit_q - ext_unit) / ext_unit
    raw_rel = abs(local_v - ext_v) / ext_v
    status = "COMPARED" if rel <= thresh else "AUDIT"
    item.update({
        "status": status,
        "local_circulating_shares": local_v, "local_as_of": local_asof,
        "exchange_circulating_shares": ext_v, "exchange_raw_value": ext.get("raw_value"),
        "exchange_unit": ext.get("unit"), "data_date": ext.get("data_date"),
        "source_url": ext.get("source_url"),
        "rel": round(rel, 6), "raw_rel": round(raw_rel, 6),
        "threshold": thresh,
        "resolution_note": f"交易所展示 {dec} 位（{ext.get('unit')}），比对前本地按同位截断",
    })
    audit = None
    if status == "AUDIT":
        audit = {
            "code": code, "local": local_v, "exchange": ext_v,
            "local_as_of": local_asof, "data_date": ext.get("data_date"),
            "rel": round(rel, 6), "raw_rel": round(raw_rel, 6), "threshold": thresh,
            "source_url": ext.get("source_url"),
            "review_direction": ("口径核对（交易所官方流通股本 vs 本地 share_capital.circulating_shares）→ "
                                 "差异>0.1% 时回查公司股本变动公告/定期报告原文核实，转人工复核，"
                                 "本作业不自动修改库内值、不裁决（SL-214 R4 / DS-AR-065 §七.4）"),
        }
    return item, audit


# ============================ 主流程 ============================

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="exchange",
                    help="核对源：仅 exchange（交易所官方）；其他值明确拒绝 exit 1（DS-DE-251）")
    ap.add_argument("--ignore-trading-day", action="store_true", help="非交易日强制实跑（验收用）")
    ap.add_argument("--work-dir", default=None, help="取证目录（默认 data/dsde122）")
    ap.add_argument("--config", default=None,
                    help="交易所源配置路径（默认 config/dsde122/exchange_source.json；验收/反例测试用）")
    args = ap.parse_args()

    # [DE-275 锁层+磁盘层] 月度抽查互斥 + 报告落盘前空间门槛
    _proc_lock.startup_guard("dsde122_spotcheck")
    _disk_guard.abort_if_low_space("dsde122 月度抽查落盘前")

    # DS-DE-251 R-1：单一交易所源。备源已废止（用户 2026-12-02 裁定），传入其他值明确拒绝，
    # 不静默回退、不发起任何网络请求。
    if args.source != "exchange":
        print("ERROR(SOURCE_RETIRED) iFinD 已废止（用户 2026-12-02 裁定），--source 仅支持 exchange，exit 1",
              file=sys.stderr)
        sys.exit(1)

    work = Path(args.work_dir) if args.work_dir else WORK_DEFAULT
    if not work.is_absolute():
        work = ROOT / work
    work.mkdir(parents=True, exist_ok=True)

    # ---------- DS-DE-250 R-1：月度幂等门 ----------
    # 同月已成功跑过 → 直接 SKIP_DONE_MONTH exit 0（不产生新 run json）；
    # 未跑则继续：交易日正常执行 / 非交易日 SKIP_NOT_TRADING_DAY exit 0（1–7 日窗口内次日可顺延）。
    month_marker = work / "last_run_month.txt"
    cur_month = date.today().strftime("%Y-%m")
    if month_marker.exists() and month_marker.read_text(encoding="utf-8").strip() == cur_month:
        print(f"SKIP_DONE_MONTH 本月 {cur_month} 已跑（标记 {month_marker}），exit 0（DS-DE-250 R-1）")
        sys.exit(0)

    ts_str = _now_ts()
    trace_id = f"dsde122-{ts_str}"
    as_of_today = date.today().isoformat()

    def fail(err_kind, detail, tb=""):
        p = work / f"error_{ts_str}.json"
        p.write_text(json.dumps({"trace_id": trace_id, "ts": ts_str, "kind": err_kind,
                                 "detail": detail, "stack_trace": tb}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print(f"ERROR({err_kind}) 落 {p.name}")
        sys.exit(1)

    cfg_path = Path(args.config) if args.config else CFG_EXCHANGE
    if not cfg_path.is_absolute():
        cfg_path = ROOT / cfg_path
    cfg_src = (str(cfg_path.relative_to(ROOT)) if str(cfg_path).startswith(str(ROOT))
               else str(cfg_path))
    source_tag = SOURCE_TAG_EXCHANGE
    if not cfg_path.exists():
        fail("CONFIG_MISSING", f"交易所源配置不存在：{cfg_path}")
    exchange_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    timeout = int(exchange_cfg.get("timeout_sec", 20))
    retry = int(exchange_cfg.get("retry", 1))
    source_tag = exchange_cfg.get("source_tag", SOURCE_TAG_EXCHANGE)

    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    try:
        con.execute("PRAGMA query_only = ON")  # R6：会话级只读
    except Exception:
        pass
    cur = con.cursor()

    today = date.today()
    ok_td, why, warn = is_trading_day(cur, today)
    if not ok_td and not args.ignore_trading_day:
        # 周末/非交易日是计划性正常跳过，exit 0（DS-DE-139 块B）
        ts2 = _now_ts()
        skip_payload = {"trace_id": f"dsde122-{ts2}", "ts": ts2, "kind": "SKIP_NOT_TRADING_DAY",
                        "weekday": why, "exit_code": 0,
                        "note": "周末/非交易日计划性正常跳过（非故障），exit 0（DS-DE-139 块B 语义修正）"}
        p = work / f"run_{ts2}.json"
        p.write_text(json.dumps(skip_payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"SKIP(NOT_TRADING_DAY) 正常跳过，落 {p.name}，exit 0")
        sys.exit(0)
    if not ok_td:
        why = "weekend_bypassed_by_flag"

    picked, snap_date, univ_n = sample_tiers(cur)

    # ---------- 取数 ----------
    ext_map, batches, fetch_errors = {}, [], []
    all_net_fail = False
    if args.source == "exchange":
        for i, (code, _mv) in enumerate(picked):
            ext = fetch_exchange(code, exchange_cfg, timeout, retry)
            ext_map[code] = ext
            batches.append({"idx": i, "code": code,
                            "market": code.split(".")[0],
                            "ok": bool(ext.get("ok")), "ms": None,
                            "data_date": ext.get("data_date"),
                            "source_url": ext.get("source_url"),
                            "raw_value": ext.get("raw_value"), "unit": ext.get("unit"),
                            "reason": ext.get("reason"),
                            "raw_snippet": ext.get("raw_snippet")})
            if not ext.get("ok"):
                fetch_errors.append({"code": code, "reason": ext.get("reason"),
                                     "source_url": ext.get("source_url"),
                                     "detail": ext.get("raw_snippet")})
        net_reasons = ("endpoint_error", "parse_fail")
        all_net_fail = (picked and all(not b["ok"] for b in batches)
                        and all((e.get("reason") or "").startswith(net_reasons) for e in fetch_errors))
        if all_net_fail:
            # DS-DE-251：单一源，端点整体不可用 → error_ 留痕 + 大声失败 exit 1；不切换任何备用源
            (work / f"error_{ts_str}.json").write_text(json.dumps(
                {"trace_id": trace_id, "ts": ts_str, "kind": "EXCHANGE_SOURCE_UNAVAILABLE",
                 "source_tag": source_tag, "detail": fetch_errors},
                ensure_ascii=False, indent=1), encoding="utf-8")
            print("ERROR(EXCHANGE_SOURCE_UNAVAILABLE) 交易所源整体不可用，exit 1（单一源，不切换备用源）",
                  file=sys.stderr)
            sys.exit(1)
    # ---------- R4：数据日期与上次相同 → 无新增披露，跳过不判 AUDIT ----------
    data_dates = sorted({(e or {}).get("data_date") for e in ext_map.values() if (e or {}).get("data_date")})
    run_data_date = data_dates[0] if len(data_dates) == 1 else None
    last_file = work / "last_data_date.json"
    last_date = None
    if last_file.exists():
        try:
            last_date = (json.loads(last_file.read_text(encoding="utf-8")) or {}).get("data_date")
        except Exception:
            last_date = None
    no_new_disclosure = bool(run_data_date and last_date and run_data_date == last_date)

    # ---------- 逐标的比对 ----------
    results, audits = [], []
    for code, mv in picked:
        if no_new_disclosure:
            results.append({"code": code, "tier_mv": mv, "status": "SKIP_NO_NEW_DISCLOSURE",
                            "data_date": run_data_date,
                            "reason": "数据日期与上次相同，无新增披露，跳过（R4，不判 AUDIT）"})
            continue
        loc = local_circ_shares(cur, code, run_data_date or as_of_today)
        item, audit = compare_one(code, mv, loc, ext_map.get(code), FLAG_THRESH)
        results.append(item)
        if audit:
            audits.append(audit)
    con.close()

    if no_new_disclosure:
        counts = {"COMPARED": 0, "AUDIT": 0, "NOT_RUN": 0,
                  "SKIP_NO_NEW_DISCLOSURE": len(results)}
    else:
        counts = {"COMPARED": sum(1 for x in results if x["status"] == "COMPARED"),
                  "AUDIT": len(audits),
                  "NOT_RUN": sum(1 for x in results if x["status"] == "NOT_RUN"),
                  "SKIP_NO_NEW_DISCLOSURE": 0}

    run = {
        "trace_id": trace_id, "ts": ts_str, "as_of": as_of_today,
        "source_tag": source_tag, "source_mode": args.source, "cfg_src": cfg_src,
        "data_date": run_data_date,
        "trading_day": {"date": as_of_today, "check": why, "warn": warn},
        "snapshot": {"universe_snapshot_date": snap_date, "universe_n": univ_n, "sampled": len(picked)},
        "threshold": FLAG_THRESH,
        "no_new_disclosure": no_new_disclosure,
        "batches": batches,
        "fetch_errors": fetch_errors,
        "results": results,
        "counts": counts,
        "compliance": {
            "mode_ro_only": True,
            "neo_data": "none（SL-220 裁撤：无调用/无配置/无硬编码 dict/无调度）",
            "no_fabrication": "源缺失/不可用 → NOT_RUN，无 random/simulate/兜底源（R1/SL-214 R5）",
            "phrasing": ("本作业为『一手单源 + 抽查（交易所官方）』，能力边界：只能发现本地解析/单位/时点错误，"
                         "不能发现官方披露本身错误；禁写『双源交叉验证通过』（PM-088 / DS-AR-065 §2.3）"),
            "single_source": "唯一源＝交易所官方（exchange_official_gbjg）；备源已废止（用户 2026-12-02 裁定），不切换、不新增",
        },
        "caliber": {
            "as_of_rule": "以交易所『数据日期』为基准日，本地取 change_date <= 数据日期 最近一条（禁按今天取）",
            "units": "亿股×1e8 / 万股×1e4，统一为股",
            "precision_rule": "本地值按交易所展示位数同位截断后比对；raw_rel 保留未截断差异供审计",
            "field_rule": "只认『流通股本 / 无限售流通股』；异名异义 → caliber_not_comparable（R1）",
            "frequency_rule": "数据日期与上次相同 → 无新增披露跳过，不判 AUDIT（R4）",
        },
    }
    run_path = work / f"run_{ts_str}.json"
    run_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"RUN 落 {run_path.name}  COMPARED={counts['COMPARED']} AUDIT={counts['AUDIT']} "
          f"NOT_RUN={counts['NOT_RUN']} SKIP_NO_NEW={counts['SKIP_NO_NEW_DISCLOSURE']}")
    # DS-DE-250 R-2：月标记仅 errors==0 才写（C5 部分失败不标记）
    # 若本次抽查有任何 NOT_RUN（端点失败/数据缺失）或 AUDIT，不写月度标记，
    # 保证 1–7 日窗口内次日仍可重试；仅全_SUCCESS（COMPARED 且无错误）时写标记。
    errors = counts["NOT_RUN"]  # 仅计入端点不可用/数据缺失，不计 AUDIT/COMPARED 为“错误”
    if not all_net_fail and errors == 0:
        try:
            month_marker.write_text(today.strftime("%Y-%m"), encoding="utf-8")
            print(f"MARK 月度标记 {today:%Y-%m} → {month_marker} (errors={errors})")
        except Exception:
            pass
    if audits:
        audit_path = work / f"audit_{ts_str}.json"
        audit_path.write_text(json.dumps({"trace_id": trace_id, "ts": ts_str, "source_tag": source_tag,
                                          "data_date": run_data_date, "threshold": FLAG_THRESH,
                                          "items": audits}, ensure_ascii=False, indent=1),
                              encoding="utf-8")
        print(f"AUDIT 落 {audit_path.name}（{len(audits)} 项，人工按留痕处理）")

    if run_data_date:
        last_file.write_text(json.dumps({"data_date": run_data_date, "ts": ts_str,
                                         "trace_id": trace_id}, ensure_ascii=False, indent=1),
                             encoding="utf-8")

    try:
        (ROOT / "data" / "dsde122_last_run.txt").write_text(run_path.name + "\n", encoding="utf-8")
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        try:
            ts = _now_ts()
            WORK_DEFAULT.mkdir(parents=True, exist_ok=True)
            p = WORK_DEFAULT / f"error_{ts}.json"
            p.write_text(json.dumps({"trace_id": f"dsde122-{ts}", "kind": "UNEXPECTED",
                                     "stack_trace": traceback.format_exc()},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"UNEXPECTED 落 {p.name}")
            sys.exit(1)
        except Exception:
            raise
