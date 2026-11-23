#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-113 步骤2 · DA-SYS-05 覆盖度增强·真实 connector 重采（返工版）

红线声明（对应返工单 DS-DE-113 §2.2）：
- 本脚本内无任何 random / simulate / 估算填充函数；每个字段均来自
  mcp__neodata__quote_and_kline 真实返回或本地真实壁钟。
- connector 取不到的标的/时段/日期：不生成样本行，改在 coverage_manifest
  中如实记 NOT_RUN（禁回填、禁顶替，R1）。

能力探测结论（2026-11-20 15:4x 实测，写入 manifest）：
- quote_and_kline(m1) 仅返回当日 241 条；limit=600/1000 亦截断至当日
  → 历史交易日（11-17/18/19）盘中 m1 无法真实取数，对应样本 NOT_RUN。
- 盘后（当前 15:3x+）无法补做盘中 120s live 采样 → AM/PM live 口径的
  多日样本只能待未来交易日调度，本回合如实记 NOT_RUN/pending。

真实可采（本脚本执行）：
A. 当日（11-20，交易日）3 标的 m1 全日 bar 级快照×1 次/标的：
   请求级 local_call_start / local_recv_wallclock / query_time / 壁钟差，
   + 241 条 bar（bar 级 source_tag=mcp_neodata, sample_kind=m1_bar）。
B. 盘后 live 探针 3 条（每标的 1 条，market_status=如实「已收盘」，
   仅作通道可用性凭证，不计盘中达标样本）。

输出目录：data/de113_enhance/
"""
import json
import os
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
OUT = ROOT / "data" / "de113_enhance"
OUT.mkdir(parents=True, exist_ok=True)

SYMBOLS = [
    {"code": "600519.SH", "name": "贵州茅台", "tier": "large",
     "basis": "基线锚点（DS-DE-101 沿用）；流通市值 18253.8 亿（生产库 daily_market_cap 2026-11-19）"},
    {"code": "000933.SZ", "name": "东华能源", "tier": "mid",
     "basis": "流通市值 498.1 亿（同表 2026-11-19），中盘档"},
    {"code": "603235.SH", "name": "星宇股份", "tier": "small",
     "basis": "流通市值 99.9 亿（同表 2026-11-19），小盘/低流动性下限档"},
]
# 返工单要求的采样日期网格（历史 3 日 live 采样物理不可得，见 manifest NOT_RUN）
REQUIRED_DAYS = ["2026-11-17", "2026-11-18", "2026-11-19"]

CFG = json.loads(os.environ["CODEBUDDY_MCP_CONFIG"])["mcpServers"]["neodata"]
URL, HDR = CFG["url"], CFG["headers"]
SOURCE_TAG = "mcp_neodata"


def neo_call(codes, ktype="m1", limit=240):
    """真实 JSON-RPC 调用（connector 通道，不走 Python 代理）。"""
    t0 = datetime.now()
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "quote_and_kline",
                          "arguments": {"codes": codes, "kline_type": ktype, "limit": limit}}}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
        headers={**HDR, "Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream",
                 "MCP-Session-Id": str(uuid.uuid4())})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    resp = op.open(req, timeout=60)
    t_recv = datetime.now()
    j = json.loads(resp.read().decode("utf-8", "replace"))
    inner = json.loads(j["result"]["content"][0]["text"])
    if inner.get("metadata", {}).get("status") != "success":
        raise RuntimeError(f"neodata status={inner.get('metadata',{}).get('status')}")
    return inner["result"], inner.get("metadata", {}), t0, t_recv


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    manifest = {"task": "DS-DE-113 步骤2 真实重采", "run_at": datetime.now().isoformat(timespec="seconds"),
                "source": "mcp__neodata__quote_and_kline (m1, connector 通道, 不经 Python 代理)",
                "no_random_declaration": True,
                "capability_probe": {
                    "m1_history": "历史交易日 m1 不可得：limit=600/1000 实测仍仅返回当日 241 条（15:4x 探测）",
                    "consequence": "11-17/18/19 盘中 live 样本物理不可补采 → 如实 NOT_RUN，不回填（R1）"},
                "symbols": [s["code"] for s in SYMBOLS],
                "sessions": {}}

    call_log = []
    # A. 当日 3 标的 m1 bar 级快照（盘后终值）
    today = datetime.now().strftime("%Y-%m-%d")
    for s in SYMBOLS:
        try:
            res, md, t0, t_recv = neo_call(s["code"], "m1", 240)
            rec = res[0]
            kl = rec.get("kline_list") or []
            qt = rec.get("query_time")
            qtime_dt = datetime.strptime(qt, "%Y-%m-%d %H:%M:%S")
            delta = round((t_recv - qtime_dt).total_seconds(), 3)
            sample_hdr = {
                "source_tag": SOURCE_TAG, "code": s["code"], "sample_kind": "m1_snapshot_request",
                "local_call_start": t0.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "local_recv_wallclock": t_recv.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "query_time": qt, "wallclock_delta_s": delta,
                "cost_ms": int(md.get("cost", -1)), "trace_id": md.get("trace_id"),
                "market_status": rec.get("market_status"),
                "caliber": "平台口径：壁钟差=本地收包-平台打点；bar 级无独立打点，bar 的 T4 壁钟交叉 NOT_RUN"}
            lines = [json.dumps(sample_hdr, ensure_ascii=False)]
            for b in kl:
                if b.get("close") in (None, "-") or "省略" in str(b.get("open", "")):
                    continue  # 平台占位行不入库（禁估算顶替）
                lines.append(json.dumps({
                    "source_tag": SOURCE_TAG, "code": s["code"], "sample_kind": "m1_bar",
                    "bar_time": b.get("trade_date"), "open": b.get("open"), "high": b.get("high"),
                    "low": b.get("low"), "close": b.get("close"), "volume": b.get("volume"),
                    "amount": b.get("amount"), "request_query_time": qt}, ensure_ascii=False))
            p = OUT / f"samples_{today}_{s['code'].split('.')[0]}_m1bars.jsonl"
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            nb = len(lines) - 1
            am = sum(1 for l in lines[1:] if _in_session(json.loads(l)["bar_time"], "09:30", "11:30"))
            pm = sum(1 for l in lines[1:] if _in_session(json.loads(l)["bar_time"], "13:00", "15:00"))
            manifest["sessions"][f"{today}|{s['code']}|bar_snapshot"] = {
                "status": "REAL", "bars": nb, "AM_bars": am, "PM_bars": pm,
                "file": p.name, "request_wallclock_delta_s": delta,
                "market_status": rec.get("market_status")}
            call_log.append(sample_hdr)
            print(f"[A] {s['code']} bars={nb} AM={am} PM={pm} qt={qt} delta={delta}s mkt={rec.get('market_status')}")
        except Exception as e:
            manifest["sessions"][f"{today}|{s['code']}|bar_snapshot"] = {"status": "ERROR", "error": str(e)}
            print(f"[A] {s['code']} ERROR {e}")

    # B. 盘后 live 探针（每标的 1 条，通道可用性凭证；盘中达标不计）
    for s in SYMBOLS:
        try:
            res, md, t0, t_recv = neo_call(s["code"], "m1", 1)
            rec = res[0]
            qt = rec.get("query_time")
            qtime_dt = datetime.strptime(qt, "%Y-%m-%d %H:%M:%S")
            delta = round((t_recv - qtime_dt).total_seconds(), 3)
            p = OUT / f"probe_postclose_{today}_{s['code'].split('.')[0]}.json"
            p.write_text(json.dumps({
                "source_tag": SOURCE_TAG, "code": s["code"], "sample_kind": "live_probe_postclose",
                "local_call_start": t0.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "local_recv_wallclock": t_recv.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "query_time": qt, "wallclock_delta_s": delta,
                "cost_ms": int(md.get("cost", -1)), "trace_id": md.get("trace_id"),
                "market_status": rec.get("market_status"),
                "note": "盘后探针·仅通道可用性凭证，非盘中样本"}, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[B] probe {s['code']} qt={qt} delta={delta}s mkt={rec.get('market_status')}")
        except Exception as e:
            print(f"[B] probe {s['code']} ERROR {e}")

    # NOT_RUN 网格：历史 3 日 × AM/PM × 3 标的（物理不可得，如实登记）
    for d in REQUIRED_DAYS:
        for s in SYMBOLS:
            for sess in ("AM", "PM"):
                manifest["sessions"][f"{d}|{s['code']}|live_{sess}"] = {
                    "status": "NOT_RUN",
                    "reason": "connector m1 仅返回当日数据，历史盘中 live 样本不可补采；盘后时点亦无法实时采样（禁回填/禁模拟，R1）"}

    (OUT / f"coverage_manifest_{ts}.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] manifest -> coverage_manifest_{ts}.json")


def _in_session(bar_time, start, end):
    # bar_time 形如 "2026-11-20 09:31"
    try:
        hm = bar_time[11:16]
        return start <= hm <= end
    except Exception:
        return False


if __name__ == "__main__":
    main()
