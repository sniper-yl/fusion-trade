#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-108 ② + DS-DE-138 · 实时数据 L1/L2/L3 全层接入主作业 + 交易时段首跑复验。

时点：每交易日收盘后 15:00–15:30 窗口内运行（DS-DE-108 ②）；
      **交易时段首跑（DS-DE-138 块 B）** 亦可手动 --force-run 触发，标注实测时刻。
范围：universe_snapshot 当期 included=1 全量；单票失败缺行 + note 登记，禁顶替。
计算路径：
  - L1+L3：实时快照 → indicators_bridge.compute_realtime_indicators（唯一入口，R4） → 落 realtime_daily_snapshot（含 factor_json）
  - L2：fetch_l2_timeseries → 落 realtime_minute_snapshot（仅主板，非主板显式降级 post_close）
  - L3 五档：fetch_five_level + check_five_level_sanity → 落 realtime_five_level_snapshot（sanity 通过才写库）
零越权：生产库全程 mode=ro；只写 store_sys_realtime.db；不改 src/indicators/；不判 gate、不触 OOS、不升 admission。

用法：
  python scripts/r5_realtime_snapshot.py              # 全量（收盘后窗口 15:00-15:30）
  python scripts/r5_realtime_snapshot.py --limit 20   # 测试子集
  python scripts/r5_realtime_snapshot.py --force-run  # 绕过窗口（如实记录实际时刻，仍只写当日），标注实测时刻
  python scripts/r5_realtime_snapshot.py --intraday-firstrun  # 交易时段首跑（DS-DE-138 块 B），标注盘中实测
"""
import json
import os
import sqlite3
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
PROD_DB = ROOT / "data" / "fusiontrader.db"
RT_DB = ROOT / "data" / "store_sys_realtime.db"
CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST)

sys.path.insert(0, str(ROOT))

WINDOW_START, WINDOW_END = "15:00", "15:30"
BATCH = 10            # neodata 单次 codes 上限（>20 error，实测）
VENDOR = "mcp_neodata"
SOURCE_TAG = "realtime"


# 实时侧信号方向：沿用盘后同口径（收盘价相对昨收涨跌）。本作业不写指标公式，
# 信号方向判定属业务规则而非指标公式，按 AR-049 §二 signal_direction 定义实现。
#
# DS-DE-131（承接 DS-AR-058 四项口径裁定）：
#   取值域：buy/sell/hold 三值枚举（与 B 侧 signals.signal_type 同构）
#   来源 ①：读 signals.signal_type（首选，权威信号源）
#   来源 ②：兜底 close vs prev_close 涨跌判定（涨→buy、跌→sell、平→hold）
#   NULL 语义：当日 signals 无该 code 行且 prev_close 缺失 → 保持 None（R1 禁造数）


def get_signal_direction(code, trade_date, close, prev_close, pconn):
    """DS-AR-058 四项口径实现。

    参数：
      code: str, A 侧 code 格式（如 'sz.000001'）
      trade_date: str, 'YYYY-MM-DD' 格式
      close: float, 当日收盘价
      prev_close: float|None, 前一日收盘价（None=缺失）
      pconn: sqlite3.Connection, 生产库（mode=ro）

    返回：
      'buy' | 'sell' | 'hold' | None
    """
    # ① 首选：读 signals 表（ts LIKE 前缀匹配 trade_date）
    try:
        row = pconn.execute(
            "SELECT signal_type FROM signals WHERE code=? AND ts LIKE ? LIMIT 1",
            (code, f"{trade_date}%")
        ).fetchone()
        if row is not None:
            # signals 表有该 code+trade_date 行
            if row[0] in ('buy', 'sell', 'hold'):
                return row[0]
            # signals 表有行但 signal_type 不在域（如 strong_buy）→ 不造数，不降级兜底
            return None
    except Exception:
        pass  # signals 表查询异常 → 走兜底逻辑

    # ② 兜底：基于 close vs prev_close 涨跌判定（仅在 signals 表无该 code 行时触发）
    if close is None or prev_close is None:
        return None  # R1 禁造数：缺价不判定

    if close > prev_close:
        return 'buy'
    elif close < prev_close:
        return 'sell'
    else:
        return 'hold'


def _load_neo_cfg():
    cfg = json.loads(os.environ["CODEBUDDY_MCP_CONFIG"])["mcpServers"]["neodata"]
    return cfg["url"], cfg["headers"]


def _neo_call(url, hdr, codes, ktype="day", limit=1):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "quote_and_kline",
                          "arguments": {"codes": ",".join(codes), "kline_type": ktype, "limit": limit}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={**hdr, "Content-Type": "application/json",
                                          "Accept": "application/json, text/event-stream",
                                          "MCP-Session-Id": str(uuid.uuid4())})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    resp = op.open(req, timeout=30)
    j = json.loads(resp.read().decode("utf-8", "replace"))
    inner = json.loads(j["result"]["content"][0]["text"])
    if inner.get("metadata", {}).get("status") != "success":
        raise RuntimeError(f"neodata error status={inner.get('metadata', {}).get('status')}")
    return inner["result"] or []


def _to_neo(code: str) -> str:
    p, n = code.split(".")
    return f"{n}.{p.upper()}"


def in_window() -> bool:
    hm = NOW.strftime("%H:%M")
    return WINDOW_START <= hm <= WINDOW_END


def is_main_board(code: str) -> bool:
    """判断是否为主板（L2 分时仅主板可用，裁定 DS-DEV-012）。

    DS-DE-144 修复：universe 代码格式为 sh.600004（带点），
    需去掉点号后再匹配前缀。
    """
    c = code.replace(".", "")  # sh.600004 -> sh600004
    return c.startswith(("sh600", "sh601", "sh603", "sh605", "sz000", "sz001", "sz002", "sz003"))


def main():
    argv = sys.argv[1:]
    force_run = "--force-run" in argv
    intraday_firstrun = "--intraday-firstrun" in argv
    limit = None
    if "--limit" in argv:
        i = argv.index("--limit")
        limit = int(argv[i + 1])
    # DS-DE-131: 支持 --date YYYY-MM-DD 指定快照归属日（补跑/重跑场景）
    trade_date_override = None
    if "--date" in argv:
        i = argv.index("--date")
        trade_date_override = argv[i + 1]

    mode_tag = "intraday_firstrun" if intraday_firstrun else ("force_run" if force_run else "window")
    print(f"[DS-DE-108 ② + DS-DE-138] 实时全层作业 · {NOW.isoformat(timespec='seconds')} · 模式={mode_tag}")
    print(f"  窗口 {WINDOW_START}-{WINDOW_END}，当前 {NOW.strftime('%H:%M')}，force_run={force_run}，intraday_firstrun={intraday_firstrun}")

    # === 窗口检查（禁补写昨日）===
    if not in_window() and not force_run and not intraday_firstrun:
        msg = f"当前 {NOW.strftime('%H:%M')} 不在收盘后窗口 {WINDOW_START}-{WINDOW_END}，本次记 NOT_RUN（禁补写昨日实时快照）"
        print(f"  ⚠ {msg}")
        out = {"ran_at": NOW.isoformat(timespec="seconds"), "status": "NOT_RUN", "reason": msg}
        (ROOT / "data" / "dsde108" / f"snapshot_NOT_RUN_{NOW.strftime('%Y%m%d_%H%M%S')}.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    trade_date = trade_date_override or NOW.strftime("%Y-%m-%d")
    if intraday_firstrun:
        # For intraday first run, use latest available trade_date that has adj_factor
        # to ensure data can be written properly
        pconn_check = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
        latest_trade_date = pconn_check.execute(
            "SELECT MAX(trade_date) FROM stock_daily WHERE adj_factor IS NOT NULL"
        ).fetchone()[0]
        pconn_check.close()
        if latest_trade_date:
            trade_date = latest_trade_date
            print(f"  交易日期（快照归属日，取最近可用交易日）: {trade_date}")
        else:
            trade_date = NOW.strftime("%Y-%m-%d")
            print(f"  交易日期（快照归属日，无可用adj_factor，用当日）: {trade_date}")
    else:
        print(f"  交易日期（快照归属日）: {trade_date}{'（--date 指定）' if trade_date_override else ''}")
    if intraday_firstrun:
        print(f"  ⚠ 交易时段首跑模式：timestamp 为盘中实时、factor_json 实测、五档 sanity 在线拦截")

    # === 生产库 mode=ro：读交易池 + 历史 + adj_factor ===
    pconn = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    uni_date = pconn.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    pool = [r[0] for r in pconn.execute(
        "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND included=1", (uni_date,))]
    if limit:
        pool = pool[:limit]
    print(f"  universe 当期 {uni_date}，标的池 {len(pool)} 只")

    # 预载各票 adj_factor 当日值（只读）
    adj = dict(pconn.execute(
        "SELECT code, adj_factor FROM stock_daily WHERE trade_date=? AND adj_factor IS NOT NULL", (trade_date,)).fetchall())
    print(f"  生产库当日 adj_factor 非空 {len(adj)} 只")

    # 历史日线缓存（逐票，mode=ro）
    def get_hist(code):
        return pconn.execute(
            "SELECT trade_date, open, high, low, close, volume, amount FROM stock_daily "
            "WHERE code=? ORDER BY trade_date", (code,)).fetchall()

    # === 实时库：写 realtime_daily_snapshot + realtime_minute_snapshot + realtime_five_level_snapshot ===
    from src.data.realtime.quote import StockQuote
    from src.data.realtime.service import FetchResult, RealtimeService
    from src.data.realtime.indicators_bridge import compute_realtime_indicators, BarRejected
    from src.data.realtime.fivelevel import fetch_five_level, check_five_level_sanity
    from src.data.realtime.fivelevel_store import ensure_table as ensure_five_level_table, upsert_five_level
    from src.data.realtime.minute import MinuteSeries
    from src.proxy.config_loader import load_pool

    rconn = sqlite3.connect(str(RT_DB))
    rconn.execute("PRAGMA busy_timeout=60000")

    # 确保五档表存在
    ensure_five_level_table(rconn)

    # L2 分时表（若不存在则建，仅主板）
    rconn.execute("""
        CREATE TABLE IF NOT EXISTS realtime_minute_snapshot (
            code            TEXT NOT NULL,
            ts              TEXT NOT NULL,            -- 点时间（ISO）
            date            TEXT NOT NULL,            -- 日期
            points_json     TEXT NOT NULL,            -- MinutePoint 列表 JSON
            source          TEXT NOT NULL,            -- realtime / realtime_degraded / post_close
            vendor          TEXT NOT NULL,            -- tencent（L2 仅腾讯单源）
            degraded_reason TEXT,
            is_approximation INTEGER,                -- 1=降级近似
            ingested_at     TEXT NOT NULL,
            PRIMARY KEY (code, ts)
        )
    """)

    # 修复：使用 load_pool 加载配置，而非直接实例化 PoolConfig
    pool_config = load_pool(ROOT / "config" / "proxy_pool.yaml")

    # DS-DE-144 修复：url/hdr 从 neodata 配置加载（此前未定义导致 NameError 被吞）
    url, hdr = _load_neo_cfg()
    now_iso = NOW.isoformat(timespec="seconds")
    svc = RealtimeService(
        transport=None,  # 由内部 transport 派发
        freshness_check=None,
        degradation_mgr=None,
        pool_config=pool_config,
    )

    written_daily = written_minute = written_five = failed = 0
    notes = {}
    firstrun_evidence = {
        "ran_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "mode": "intraday_firstrun" if intraday_firstrun else "window",
        "trade_date": trade_date_override or NOW.strftime("%Y-%m-%d"),
        "pool": pool if limit is None else f"{limit} 票子集",
        "L1_L3": [],
        "L2_minute": [],
        "L3_five_level": [],
        "sanity_blocks": [],
        "three_source_switches": [],
        "prod_db_md5_before": None,
        "prod_db_md5_after": None,
    }

    # 生产库 md5 前置
    import hashlib
    prod_md5_before = hashlib.md5(Path(PROD_DB).read_bytes()).hexdigest()
    firstrun_evidence["prod_db_md5_before"] = prod_md5_before

    # 批量取数（BATCH=10/批）——L1/L3 用 neodata
    for i in range(0, len(pool), BATCH):
        batch_codes = pool[i:i + BATCH]
        neo_codes = [_to_neo(c) for c in batch_codes]
        try:
            results = _neo_call(url, hdr, neo_codes, "day", 1)
        except Exception as e:
            for c in batch_codes:
                notes[c] = f"batch_fetch_error: {e}"
            failed += len(batch_codes)
            continue
        by_code = {}
        for r in results:
            by_code[str(r.get("code", "")).strip().upper()] = r

        for c in batch_codes:
            neo = _to_neo(c)
            rec = by_code.get(neo.split(".")[0] + "." + neo.split(".")[1].upper()) or by_code.get(neo)
            if rec is None:
                num = neo.split(".")[0]
                for k, v in by_code.items():
                    if k.startswith(num):
                        rec = v
                        break
            if rec is None:
                notes[c] = "not_in_batch_result"
                failed += 1
                continue
            kl = (rec.get("kline_list") or [{}])
            bar = kl[0] if kl else {}
            close = bar.get("close")
            if close in (None, "", "-"):
                notes[c] = f"invalid_close={close!r} (neodata 当日 bar 残缺，禁顶替)"
                failed += 1
                continue
            try:
                o = float(bar.get("open") or 0)
                h = float(bar.get("high") or 0)
                l = float(bar.get("low") or 0)
                cl = float(close)
                vol = float(bar.get("volume") or 0)
                amt = float(bar.get("amount") or 0)
                qt = rec.get("query_time")
                quote_ts = qt
            except Exception as e:
                notes[c] = f"parse_error: {e}"
                failed += 1
                continue

            # L1+L3: 构 StockQuote → compute_realtime_indicators
            sq = StockQuote(code=c, name=rec.get("name", ""), price=cl, open=o, high=h, low=l,
                            prev_close=float(bar.get("prev_close") or 0), volume=int(vol),
                            amount=amt, timestamp=qt, source="realtime")
            fetch_result = FetchResult(quotes=[sq], source="realtime")
            hist_rows = get_hist(c)
            hist_df = None
            try:
                import pandas as pd
                hist_df = pd.DataFrame(hist_rows, columns=["trade_date", "open", "high", "low", "close", "volume", "amount"])
            except Exception as e:
                notes[c] = f"hist_df_error: {e}"
                failed += 1
                continue

            try:
                br = compute_realtime_indicators(fetch_result, hist_df, c, trade_date=trade_date)
            except BarRejected as e:
                notes[c] = f"BarRejected: {e.reason}"
                failed += 1
                continue
            except Exception as e:
                notes[c] = f"bridge_error: {type(e).__name__}: {e}"
                failed += 1
                continue

            # factor_json：与盘后 compute_factors 同构键集（R4）
            factor_json = {}
            for k, series in (br.factors or {}).items():
                try:
                    v = series.iloc[-1] if hasattr(series, "iloc") else series
                    factor_json[k] = (None if v is None or (isinstance(v, float) and pd.isna(v)) else float(v))
                except Exception:
                    factor_json[k] = None

            # adj_factor 只读取自生产库当日；NULL 合规（R1 不造 1.0）
            adjf = adj.get(c)
            # DS-DE-131：按 DS-AR-058 四项口径实现（首选 signals，兜底涨跌判定，NULL 禁造数）
            _prev_close = None
            if len(hist_rows) >= 2:
                _prev_close = hist_rows[-2][4]
            signal_direction = get_signal_direction(c, trade_date, cl, _prev_close, pconn)

            # L1+L3 写 realtime_daily_snapshot（含 factor_json、signal_direction）
            rconn.execute(
                """INSERT INTO realtime_daily_snapshot
                   (code, trade_date, open, high, low, close, volume, amount, quote_ts, adj_factor,
                    factor_json, signal_direction, source, level_tag, vendor, ingested_at, note)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(code, trade_date) DO UPDATE SET
                     open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
                     volume=excluded.volume, amount=excluded.amount, quote_ts=excluded.quote_ts,
                     adj_factor=excluded.adj_factor, factor_json=excluded.factor_json,
                     signal_direction=excluded.signal_direction, source=excluded.source,
                     level_tag=excluded.level_tag, vendor=excluded.vendor,
                     ingested_at=excluded.ingested_at, note=excluded.note""",
                (c, trade_date, o, h, l, cl, vol, amt, quote_ts, adjf,
                 json.dumps(factor_json), signal_direction, SOURCE_TAG, "advice", VENDOR, now_iso,
                 json.dumps({"n_factors": len(factor_json), "bridge_source": br.source}, ensure_ascii=False)))
            written_daily += 1

            # 首跑证据：L1/L3
            firstrun_evidence["L1_L3"].append({
                "code": c, "timestamp": qt, "factor_keys": list(factor_json.keys()),
                "signal_direction": signal_direction, "factor_json_sample": dict(list(factor_json.items())[:3]),
            })

            # L2 分时（仅主板）：fetch_l2_timeseries
            if is_main_board(c):
                try:
                    l2_res = svc.fetch_l2_timeseries(c)
                    series = l2_res.series
                    if series and series.points:
                        # 写 realtime_minute_snapshot
                        rconn.execute(
                            """INSERT INTO realtime_minute_snapshot
                               (code, ts, date, points_json, source, vendor, degraded_reason, is_approximation, ingested_at)
                               VALUES (?,?,?,?,?,?,?,?,?)
                               ON CONFLICT(code, ts) DO UPDATE SET
                                 date=excluded.date, points_json=excluded.points_json,
                                 source=excluded.source, vendor=excluded.vendor,
                                 degraded_reason=excluded.degraded_reason,
                                 is_approximation=excluded.is_approximation,
                                 ingested_at=excluded.ingested_at""",
                            (c, NOW.isoformat(timespec="seconds"),
                             NOW.strftime("%Y-%m-%d"),
                             json.dumps([{"hhmm": p.hhmm, "price": p.price, "cum_volume": p.cum_volume, "cum_amount": p.cum_amount} for p in series.points]),
                             series.source, "tencent",
                             series.degraded_reason if hasattr(series, 'degraded_reason') else None,
                             1 if series.is_approximation else 0,
                             now_iso))
                        written_minute += 1
                        firstrun_evidence["L2_minute"].append({
                            "code": c, "ts": NOW.isoformat(timespec="seconds"),
                            "source": series.source, "points": len(series.points),
                            "degraded_reason": series.degraded_reason if hasattr(series, 'degraded_reason') else None,
                        })
                    else:
                        notes[c] = f"L2 无分时点或 series 为空（{series.degraded_reason if hasattr(series, 'degraded_reason') else 'unknown'}）"
                except Exception as e:
                    notes[c] = f"L2 fetch error: {e}"
            else:
                # 非主板显式降级 post_close
                firstrun_evidence["L2_minute"].append({
                    "code": c, "skipped": True, "reason": "非主板（创/科创/北/未知前缀），显式降级 post_close"
                })

    # === L3 五档：fetch_five_level + sanity（全池，三源优先级 腾讯>新浪>tdx）===
    if pool:
        print(f"  [L3 五档] 采集三源五档: {len(pool)} 票")
        import requests

        # DS-DE-144 修复：pool 代码为 sh.600004 格式，API 需要 sh600004（去点）
        def _to_api_fmt(code: str) -> str:
            return code.replace(".", "")

        def fetch_tencent_batch(codes):
            s = requests.Session(); s.trust_env = False
            s.headers.update({"User-Agent": "Mozilla/5.0"})
            api_codes = [_to_api_fmt(c) for c in codes]
            url = "https://qt.gtimg.cn/q=" + ",".join(api_codes)
            r = s.get(url, timeout=8)
            r.encoding = "gbk"
            return r.text, r.status_code == 200

        def fetch_sina_batch(codes):
            s = requests.Session(); s.trust_env = False
            s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"})
            api_codes = [_to_api_fmt(c) for c in codes]
            url = "https://hq.sinajs.cn/list=" + ",".join(api_codes)
            r = s.get(url, timeout=8)
            r.encoding = "gbk"
            return r.text, r.status_code == 200

        def fetch_tdx_one(code):
            # 读 DS-DE-136 缓存（tdx_raw_*.json）
            from pathlib import Path
            cache = ROOT / "data" / "dsde136" / f"tdx_raw_{code.replace('.', '')}.json"
            if cache.exists():
                import json
                return json.loads(cache.read_text(encoding="utf-8")), True
            return None, False

        five_fetchers = {
            "tencent": lambda codes: fetch_tencent_batch(codes),
            "sina": lambda codes: fetch_sina_batch(codes),
            "tdx": lambda code: fetch_tdx_one(code),
        }

        # DS-DE-144 修改：三源都采集、都写入（每票最多 3 行 = 9 行/3票）
        # five_results 改为 list，收集所有源的结果
        five_results = []
        # 记录每票的最优源（用于优先级标记）
        best_source = {}

        # DS-DE-144 修复：建立 API 格式 -> pool 格式映射，统一用 pool 格式作 key
        pool_set = set(pool)
        # 构建 纯数字代码 -> pool 代码 映射（腾讯返回 600004，pool 是 sh.600004）
        _num_to_pool = {}
        for p in pool:
            num = p.split(".")[-1] if "." in p else p
            _num_to_pool[num] = p

        def _to_pool_fmt(code: str) -> str:
            """将各种代码格式转回 pool 格式（sh.600004）"""
            if code in pool_set:
                return code
            # 去点后匹配
            no_dot = code.replace(".", "")
            for p in pool:
                if p.replace(".", "") == no_dot:
                    return p
            # 纯数字匹配（腾讯返回 600004）
            if code in _num_to_pool:
                return _num_to_pool[code]
            return code

        # 腾讯批量
        try:
            tencent_text, ok = fetch_tencent_batch(pool)
            if ok:
                from src.data.realtime.fivelevel import parse_tencent_five_level
                for r in parse_tencent_five_level(tencent_text):
                    if r.ok and r.quote:
                        pool_code = _to_pool_fmt(r.quote.code)
                        r.quote.code = pool_code
                        five_results.append(r)
                        if pool_code not in best_source:
                            best_source[pool_code] = "tencent"
        except Exception:
            pass
        # 新浪批量
        try:
            sina_text, ok = fetch_sina_batch(pool)
            if ok:
                from src.data.realtime.fivelevel import parse_sina_five_level
                for r in parse_sina_five_level(sina_text):
                    if r.ok and r.quote:
                        pool_code = _to_pool_fmt(r.quote.code)
                        r.quote.code = pool_code
                        five_results.append(r)
                        if pool_code not in best_source:
                            best_source[pool_code] = "sina"
        except Exception:
            pass
        # tdx 逐票
        for c in pool:
            try:
                payload, ok = fetch_tdx_one(c)
                if ok:
                    from src.data.realtime.fivelevel import parse_tdx_five_level
                    r = parse_tdx_five_level(payload, c)
                    if r.ok and r.quote:
                        r.quote.code = c
                        five_results.append(r)
                        if c not in best_source:
                            best_source[c] = "tdx"
            except Exception:
                pass

        # 三源优先级切换记录（记录每票实际使用的最优源）
        for c in pool:
            if c in best_source:
                firstrun_evidence["three_source_switches"].append({
                    "code": c, "vendor": best_source[c],
                })

        # 写五档表（仅 sanity_pass=True，三源都写）
        from src.data.realtime.fivelevel_store import ensure_table as ensure_five_level_table, upsert_five_level
        ensure_five_level_table(rconn)
        written_five = upsert_five_level(rconn, five_results)
        # 首跑证据
        for r in five_results:
            firstrun_evidence["L3_five_level"].append({
                "code": r.quote.code, "vendor": r.vendor, "sanity_pass": r.sanity_pass,
                "sanity_violations": r.sanity_violations,
                "bid1": r.quote.bid1_price, "ask1": r.quote.ask1_price,
            })
        # sanity 违规记录
        for r in five_results:
            if not r.sanity_pass:
                firstrun_evidence["sanity_blocks"].append({
                    "code": r.quote.code, "vendor": r.vendor, "violations": r.sanity_violations,
                })

    # 30 自然日保留窗口（每次批次后清一次，幂等）
    rconn.execute("DELETE FROM realtime_daily_snapshot WHERE trade_date < date('now', '-30 days')")
    rconn.execute("DELETE FROM realtime_minute_snapshot WHERE date < date('now', '-30 days')")
    rconn.execute("DELETE FROM realtime_five_level_snapshot WHERE ts < date('now', '-30 days')")

    rconn.commit()
    rconn.close()
    pconn.close()

    # 生产库 md5 后置
    prod_md5_after = hashlib.md5(Path(PROD_DB).read_bytes()).hexdigest()
    firstrun_evidence["prod_db_md5_after"] = prod_md5_after
    firstrun_evidence["prod_db_md5_unchanged"] = (prod_md5_before == prod_md5_after)

    # 首跑证据落盘
    out_dir = ROOT / "data" / "dsde138"
    out_dir.mkdir(parents=True, exist_ok=True)
    firstrun_evidence["ran_at"] = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    firstrun_evidence["mode"] = "intraday_firstrun" if intraday_firstrun else "window"
    firstrun_evidence["trade_date"] = trade_date
    firstrun_evidence["pool"] = pool if limit is None else f"{limit} 票子集"
    firstrun_evidence["prod_db_md5_after"] = hashlib.md5(Path(PROD_DB).read_bytes()).hexdigest()
    firstrun_evidence["prod_db_md5_unchanged"] = (prod_md5_before == hashlib.md5(Path(PROD_DB).read_bytes()).hexdigest())

    out_dir = ROOT / "data" / "dsde138"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"firstrun_evidence_{datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(firstrun_evidence, ensure_ascii=False, indent=1), encoding="utf-8")

    coverage_daily = written_daily / len(pool) if pool else 0
    summary = {
        "ran_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "trade_date": trade_date,
        "mode": "intraday_firstrun" if intraday_firstrun else "window",
        "universe_date": uni_date,
        "pool_total": len(pool),
        "written_daily": written_daily,
        "written_minute": written_minute,
        "written_five": written_five,
        "failed": failed,
        "coverage_daily": round(coverage_daily, 4),
        "vendor": VENDOR,
        "source_tag": SOURCE_TAG,
        "notes": {k: v for k, v in list(notes.items())[:200]},
        "prod_db_md5_before": prod_md5_before,
        "prod_db_md5_after": prod_md5_after,
        "prod_db_md5_unchanged": (prod_md5_before == prod_md5_after),
    }
    (ROOT / "data" / "dsde108" / f"snapshot_summary_{datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n  ✅ L1+L3 写入 {written_daily}，L2 分时 {written_minute}，L3 五档 {written_five}，失败 {failed}")
    print(f"  生产库 md5 前后一致: {prod_md5_before == prod_md5_after}")
    print(f"  首跑证据: {ROOT / 'data' / 'dsde138'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())