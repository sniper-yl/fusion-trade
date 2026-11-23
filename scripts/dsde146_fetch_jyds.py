# -*- coding: utf-8 -*-
"""DS-DE-146 R-1 · tdx 资金流向逐票取数脚本（可复跑·直连 MCP 网关·全量留痕）。

用途：
  以 data/dsde140/sample_list.json 的 23 票为基准，通过本地 tdx-connector MCP 网关
  （initialize 握手 → tools/call）逐票获取资金流向数据，每票落原始返回留痕 JSON。

用法：
  python scripts/dsde146_fetch_jyds.py --online            # 在线逐票取数落盘
  python scripts/dsde146_fetch_jyds.py --online --code sz.300122  # 指定单票
  python scripts/dsde146_fetch_jyds.py --offline           # 从留痕计算统计

证据落点：data/dsde146/evidence/jyds_{code6}.json（每票一份，含 capital_flow + adjustment_factor）
统计输出：data/dsde146/stats_summary.json
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
sys.path.insert(0, str(ROOT))

SAMPLE_LIST = ROOT / "data" / "dsde140" / "sample_list.json"
EVIDENCE_DIR = ROOT / "data" / "dsde146" / "evidence"
STATS_OUT = ROOT / "data" / "dsde146" / "stats_summary.json"
CST = timezone(timedelta(hours=8))


def _get_tdx_gateway():
    env_raw = os.environ.get("CODEBUDDY_MCP_CONFIG")
    if not env_raw:
        return None, None
    cfg = json.loads(env_raw)
    tdx = cfg.get("mcpServers", {}).get("tdx-connector", {})
    return tdx.get("url"), tdx.get("headers", {})


class McpClient:
    """最小 MCP client：initialize 握手 → tools/call，解析 SSE 响应。"""

    def __init__(self, url, headers):
        self.url = url
        self.headers = headers
        self.session_id = None
        self._id = 0

    def _post(self, payload):
        h = {**self.headers, "Content-Type": "application/json",
             "Accept": "application/json, text/event-stream"}
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode(), headers=h)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        r = op.open(req, timeout=60)
        body = r.read().decode("utf-8", "replace")
        sid = r.headers.get("Mcp-Session-Id") or r.headers.get("mcp-session-id")
        return r.status, sid, body

    def initialize(self):
        self._id += 1
        p = {"jsonrpc": "2.0", "id": self._id, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "ft-dsde146", "version": "1"}}}
        st, sid, _ = self._post(p)
        if sid:
            self.session_id = sid
        # initialized notification
        try:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except Exception:
            pass
        return st

    @staticmethod
    def _parse_sse(body):
        """解析 SSE：取最后一个 data: 行的 JSON（tools/call 结果）。"""
        data_buf = []
        result = None
        for line in body.splitlines():
            if line.startswith("data:"):
                data_buf.append(line[5:].strip())
            elif line.strip() == "" and data_buf:
                chunk = "\n".join(data_buf)
                data_buf = []
                try:
                    result = json.loads(chunk)
                except Exception:
                    pass
        if data_buf:
            chunk = "\n".join(data_buf)
            try:
                result = json.loads(chunk)
            except Exception:
                pass
        return result

    def call_tool(self, name, arguments):
        self._id += 1
        p = {"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
             "params": {"name": name, "arguments": arguments}}
        st, _, body = self._post(p)
        outer = self._parse_sse(body)
        if outer is None:
            raise RuntimeError(f"SSE parse failed status={st} body_head={body[:200]}")
        if "result" not in outer:
            raise RuntimeError(f"no result in response: {str(outer)[:200]}")
        text = outer["result"]["content"][0]["text"]
        # 工具 text 格式 = "摘要头\n\n{json body}"；摘要头非 JSON，定位首个 '{' 截取
        brace = text.find("{")
        if brace < 0:
            raise RuntimeError(f"no JSON body in tool text: {text[:200]}")
        return json.loads(text[brace:])


def fetch_online(samples, codes_filter=None):
    url, headers = _get_tdx_gateway()
    if not url:
        print("ERROR: CODEBUDDY_MCP_CONFIG 未设置或无 tdx-connector")
        return
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    client = McpClient(url, headers)
    init_st = client.initialize()
    print(f"  gateway init status={init_st} session={client.session_id}")

    results = []
    for s in samples:
        code = s["code"]                      # sz.300122
        if codes_filter and code not in codes_filter:
            continue
        code_num = code.split(".")[-1]        # 300122
        query_ts = datetime.now(CST).isoformat(timespec="seconds")
        print(f"  fetching {code} ...", end=" ", flush=True)
        try:
            inner = client.call_tool("tdx_api_data", {
                "entry": "TdxSharePCCW.tdxf10_gg_jyds",
                "fixedTag": "zjlx",
                "code": code_num,
            })
            resp = inner.get("response", {})
            status = resp.get("status")
            tables = resp.get("transformed", {}).get("tables", [])
            capital_flow, adjustment_factor = [], []
            for tb in tables:
                if tb.get("name") == "capital_flow":
                    capital_flow = tb.get("rows", [])
                elif tb.get("name") == "adjustment_factor":
                    adjustment_factor = tb.get("rows", [])
            evidence = {
                "code": code,
                "tdx_code": code_num,
                "query_ts": query_ts,
                "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds) via MCP gateway",
                "endpoint": inner.get("endpoint"),
                "fetch_status": status,
                "row_count": len(capital_flow),
                "capital_flow": capital_flow,
                "adjustment_factor": adjustment_factor,
                "adjustment_factor_count": len(adjustment_factor),
            }
            out = EVIDENCE_DIR / f"jyds_{code_num}.json"
            out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"OK (status={status}, cf={len(capital_flow)}, adj={len(adjustment_factor)})")
            results.append({"code": code, "status": "ok",
                            "row_count": len(capital_flow), "fetch_status": status})
        except Exception as e:
            print(f"FAIL: {type(e).__name__}: {e}")
            results.append({"code": code, "status": "fail", "error": str(e)})
        time.sleep(0.3)

    ok = sum(1 for r in results if r["status"] == "ok")
    print(f"\n完成: {ok}/{len(results)} 成功")
    return results


def compute_stats():
    if not EVIDENCE_DIR.exists():
        print("ERROR: 证据目录不存在")
        return
    sample_list = json.loads(SAMPLE_LIST.read_text(encoding="utf-8"))
    expected_codes = {s["code"] for s in sample_list["samples"]}
    evidence_by_code = {}
    for f in sorted(EVIDENCE_DIR.glob("jyds_*.json")):
        ev = json.loads(f.read_text(encoding="utf-8"))
        evidence_by_code[ev["code"]] = ev

    matched = expected_codes & set(evidence_by_code)
    missing = expected_codes - set(evidence_by_code)
    extra = set(evidence_by_code) - expected_codes

    sample_by_code = {s["code"]: s for s in sample_list["samples"]}
    per_stock, sector_dist, mv_tier_dist, row_counts, field_comp = [], {}, {}, [], []
    expected_fields = ["日期", "主力净额金额(元)", "主力净额占比(%)",
                       "超大单净买入金额(元)", "超大单净买入占比(%)",
                       "大单净买入金额(元)", "大单净买入占比(%)",
                       "主买净额金额(元)", "主买净额占比(%)", "收盘价"]
    for code in sorted(expected_codes):
        s = sample_by_code[code]
        sector, mv_tier = s["sector"], s["mv_tier"]
        sector_dist[sector] = sector_dist.get(sector, 0) + 1
        mv_tier_dist[mv_tier] = mv_tier_dist.get(mv_tier, 0) + 1
        ev = evidence_by_code.get(code)
        if ev:
            rows = ev.get("capital_flow", [])
            row_counts.append(len(rows))
            complete = bool(rows) and all(f in rows[0] for f in expected_fields)
            has_adj = ev.get("adjustment_factor_count", 0) > 0
            field_comp.append({"code": code, "fields_complete": complete, "has_adj_factor": has_adj})
            per_stock.append({"code": code, "sector": sector, "mv_tier": mv_tier,
                              "row_count": len(rows), "status": "ok", "has_adj_factor": has_adj})
        else:
            per_stock.append({"code": code, "sector": sector, "mv_tier": mv_tier,
                              "row_count": 0, "status": "missing", "has_adj_factor": False})

    success = sum(1 for p in per_stock if p["status"] == "ok")
    total = len(expected_codes)
    fields_pct = (sum(1 for fc in field_comp if fc["fields_complete"]) / len(field_comp) * 100) if field_comp else 0
    adj_pct = (sum(1 for fc in field_comp if fc["has_adj_factor"]) / len(field_comp) * 100) if field_comp else 0
    stats = {
        "computed_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source": "computed from data/dsde146/evidence/jyds_*.json by scripts/dsde146_fetch_jyds.py --offline",
        "sample_count": total,
        "evidence_count": len(evidence_by_code),
        "matched": len(matched),
        "missing_from_evidence": sorted(missing),
        "extra_in_evidence": sorted(extra),
        "success_count": success,
        "coverage_pct": round(success / total * 100, 2) if total else 0,
        "by_sector": sector_dist,
        "by_sector_total": sum(sector_dist.values()),
        "by_mv_tier": mv_tier_dist,
        "by_mv_tier_total": sum(mv_tier_dist.values()),
        "row_count_range": [min(row_counts), max(row_counts)] if row_counts else [0, 0],
        "row_count_mean": round(sum(row_counts) / len(row_counts), 2) if row_counts else 0,
        "field_completeness_pct": round(fields_pct, 2),
        "adj_factor_present_pct": round(adj_pct, 2),
        "per_stock": per_stock,
    }
    STATS_OUT.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n统计已写入: {STATS_OUT}")
    print(f"  sample={stats['sample_count']} success={stats['success_count']} coverage={stats['coverage_pct']}%")
    print(f"  by_sector={stats['by_sector']} (total={stats['by_sector_total']})")
    print(f"  by_mv_tier={stats['by_mv_tier']} (total={stats['by_mv_tier_total']})")
    print(f"  row_count={stats['row_count_range']} mean={stats['row_count_mean']}")
    print(f"  fields={stats['field_completeness_pct']}% adj={stats['adj_factor_present_pct']}%")
    return stats


def main():
    argv = sys.argv[1:]
    offline = "--offline" in argv
    online = "--online" in argv
    code_filter = None
    if "--code" in argv:
        i = argv.index("--code")
        code_filter = {argv[i + 1]}
    if not offline and not online:
        print("用法: python scripts/dsde146_fetch_jyds.py --online|--offline [--code sz.300122]")
        sys.exit(1)
    samples = json.loads(SAMPLE_LIST.read_text(encoding="utf-8"))["samples"]
    if online:
        print(f"[DS-DE-146 R-1] 在线取数 · {datetime.now(CST).isoformat(timespec='seconds')}")
        fetch_online(samples, code_filter)
    if offline or not online:
        print(f"\n[DS-DE-146 R-1] 离线计算统计 · {datetime.now(CST).isoformat(timespec='seconds')}")
        compute_stats()


if __name__ == "__main__":
    main()