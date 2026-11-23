#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-136 块D dry-run：三源五档采集 + 实时库写入 + 生产库 md5 验证。

对浦发(600000)、平安(000001)、茅台(600519) 三票执行：
1. 生产库 md5 前置记录
2. 三源（腾讯>新浪>tdx）采集五档，解析 + sanity
3. 写实时库新表 realtime_five_level_snapshot（方案：独立表，零写生产核心表）
4. 三源原始响应 + 解析后 StockQuote + sanity 结果落 data/dsde136/ JSON
5. 生产库 md5 后置记录（前后一致=零写入机械证据）

零写生产核心表：生产库全程 mode=ro；实时库新建独立表。
限速合规：单次请求无 sleep，三源批量各一次（QPS << 上限）。
R1 不造数：缺档填 0 不补全；sanity 违规不写库。
"""
import hashlib
import json
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
PROD_DB = ROOT / "data" / "fusiontrader.db"
RT_DB = ROOT / "data" / "store_sys_realtime.db"
OUT_DIR = ROOT / "data" / "dsde136"
CST = timezone(timedelta(hours=8))
OUT_DIR.mkdir(parents=True, exist_ok=True)
NOW = datetime.now(CST)

sys.path.insert(0, str(ROOT))

CODES = ["sh600000", "sz000001", "sh600519"]


def md5f(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def fetch_tencent(codes):
    import requests
    s = requests.Session(); s.trust_env = False
    s.headers.update({"User-Agent": "Mozilla/5.0"})
    url = "https://qt.gtimg.cn/q=" + ",".join(codes)
    r = s.get(url, timeout=8)
    r.encoding = "gbk"
    return r.text, r.status_code == 200


def fetch_sina(codes):
    import requests
    s = requests.Session(); s.trust_env = False
    s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"})
    url = "https://hq.sinajs.cn/list=" + ",".join(codes)
    r = s.get(url, timeout=8)
    r.encoding = "gbk"
    return r.text, r.status_code == 200


def fetch_tdx_one(code):
    """逐票调用 tdx-connector MCP；此处仅记录"通过 MCP 调用"的事实，
    dry-run 时实际 payload 由会话内的 DeferExecuteTool 调用取得并缓存到
    data/dsde136/tdx_raw_<code>.json（由 dsde136_dryrun_tdx_helper.py 写入），
    本函数读缓存文件构造 fetcher 接口。
    """
    cache = OUT_DIR / f"tdx_raw_{code.replace('.', '')}.json"
    if not cache.exists():
        return None, False
    payload = json.loads(cache.read_text(encoding="utf-8"))
    return payload, bool(payload.get("BspInfo"))


def main():
    print(f"[DS-DE-136 dry-run] {NOW.isoformat(timespec='seconds')}")
    md5_before = md5f(PROD_DB)
    print(f"  生产库 md5 before: {md5_before}")

    # 三源采集
    from src.data.realtime.fivelevel import (
        parse_tencent_five_level, parse_sina_five_level, parse_tdx_five_level,
        FiveLevelResult, check_five_level_sanity, fetch_five_level,
    )

    all_results = []
    raw_evidence = {}

    # 腾讯
    t0 = time.perf_counter()
    tencent_text, tencent_ok = fetch_tencent(CODES)
    tencent_results = parse_tencent_five_level(tencent_text) if tencent_ok else []
    tencent_ms = round((time.perf_counter() - t0) * 1000, 1)
    raw_evidence["tencent"] = {
        "ok": tencent_ok, "ms": tencent_ms, "raw_len": len(tencent_text),
        "results": [{"code": r.quote.code, "vendor": r.vendor, "volume_unit": "hand",
                     "sanity_pass": r.sanity_pass, "sanity_violations": r.sanity_violations,
                     "to_dict": r.quote.to_dict() if r.quote else None}
                    for r in tencent_results],
    }
    print(f"  [腾讯] ok={tencent_ok} ms={tencent_ms} 解析 {len(tencent_results)} 票")

    # 新浪
    t0 = time.perf_counter()
    sina_text, sina_ok = fetch_sina(CODES)
    sina_results = parse_sina_five_level(sina_text) if sina_ok else []
    sina_ms = round((time.perf_counter() - t0) * 1000, 1)
    raw_evidence["sina"] = {
        "ok": sina_ok, "ms": sina_ms, "raw_len": len(sina_text),
        "results": [{"code": r.quote.code, "vendor": r.vendor, "volume_unit": r.volume_unit,
                     "sanity_pass": r.sanity_pass, "sanity_violations": r.sanity_violations,
                     "to_dict": r.quote.to_dict() if r.quote else None}
                    for r in sina_results],
    }
    print(f"  [新浪] ok={sina_ok} ms={sina_ms} 解析 {len(sina_results)} 票")

    # 通达信（读缓存）
    tdx_results = []
    for code in CODES:
        payload, ok = fetch_tdx_one(code)
        if ok:
            r = parse_tdx_five_level(payload, code)
            tdx_results.append(r)
    tdx_evidence = {
        "source": "tdx-connector MCP tdx_quotes(bspNum=5)",
        "results": [{"code": r.quote.code, "vendor": r.vendor, "volume_unit": r.volume_unit,
                     "sanity_pass": r.sanity_pass, "sanity_violations": r.sanity_violations,
                     "to_dict": r.quote.to_dict() if r.quote else None}
                    for r in tdx_results],
    }
    raw_evidence["tdx"] = tdx_evidence
    print(f"  [tdx] 缓存命中 {len(tdx_results)} 票")

    # 三源一致性对拍（浦发 600000 三源逐档对比，验证 R5 可追溯）
    consistency = {}
    for code_label in ["600000", "000001", "600519"]:
        per_source = {}
        for label, results in [("tencent", tencent_results), ("sina", sina_results),
                               ("tdx", tdx_results)]:
            for r in results:
                if r.quote and code_label in r.quote.code:
                    per_source[label] = {
                        "bid1": r.quote.bid1_price, "ask1": r.quote.ask1_price,
                        "bid5": r.quote.bid5_price, "ask5": r.quote.ask5_price,
                        "sanity_pass": r.sanity_pass,
                    }
        if len(per_source) >= 2:
            bid1_vals = [v["bid1"] for v in per_source.values() if v["bid1"] > 0]
            ask1_vals = [v["ask1"] for v in per_source.values() if v["ask1"] > 0]
            consistency[code_label] = {
                "per_source": per_source,
                "bid1_cross_source_max_rel": (max(bid1_vals) - min(bid1_vals)) / max(bid1_vals) if bid1_vals else None,
                "ask1_cross_source_max_rel": (max(ask1_vals) - min(ask1_vals)) / max(ask1_vals) if ask1_vals else None,
            }

    # 写实时库（新建独立表，零写生产核心表）
    import sqlite3
    from src.data.realtime.fivelevel_store import ensure_table, upsert_five_level
    rconn = sqlite3.connect(str(RT_DB))
    rconn.execute("PRAGMA busy_timeout=60000")
    ensure_table(rconn)
    all_ok = [r for r in tencent_results + sina_results + tdx_results if r.ok and r.sanity_pass]
    written = upsert_five_level(rconn, all_ok)
    rconn.commit()
    # 写后行数
    n_rows = rconn.execute("SELECT COUNT(*) FROM realtime_five_level_snapshot").fetchone()[0]
    rconn.close()
    print(f"  [实时库] 写入 {written} 行，表总行数 {n_rows}")

    # 落 JSON 留痕
    now_iso = NOW.isoformat(timespec="seconds")
    out = {
        "task": "DS-DE-136 dry-run",
        "ran_at": now_iso,
        "codes": CODES,
        "prod_db_md5_before": md5_before,
        "prod_db_md5_after": None,  # 稍后填
        "sources": raw_evidence,
        "consistency_check": consistency,
        "realtime_db_written": written,
        "realtime_db_total_rows": n_rows,
        "storage_choice": "独立表 realtime_five_level_snapshot（不改现有 realtime_daily_snapshot，零写生产核心表）",
        "boundary": {
            "R1_no_fabrication": "缺档填0，不补全",
            "R5_source_traceable": "每行记 vendor+source，单源不冒充双源",
            "N-5_explicit_degrade": "sanity 违规不写库，显式记录",
            "zero_write_prod_core": "生产库全程 mode=ro，仅写实时库新表",
        },
    }
    (OUT_DIR / "dryrun_evidence.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # 生产库 md5 后置
    md5_after = md5f(PROD_DB)
    out["prod_db_md5_after"] = md5_after
    out["prod_db_md5_unchanged"] = (md5_before == md5_after)
    (OUT_DIR / "dryrun_evidence.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"  生产库 md5 after:  {md5_after}")
    print(f"  md5 前后一致: {md5_before == md5_after}")
    print(f"落盘: {OUT_DIR / 'dryrun_evidence.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
