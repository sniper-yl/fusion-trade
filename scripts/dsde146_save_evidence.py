# -*- coding: utf-8 -*-
"""DS-DE-146 · 从 MCP 工具响应保存逐票留痕 JSON。"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
EVIDENCE_DIR = ROOT / "data" / "dsde146" / "evidence"
CST = timezone(timedelta(hours=8))


def save_evidence(code, mcp_response_text):
    """从 MCP 工具响应文本保存留痕。

    code: 如 sz.300122
    mcp_response_text: MCP 工具返回的 JSON 文本（含 tables）
    """
    code_num = code.split(".")[-1]
    query_ts = datetime.now(CST).isoformat(timespec="seconds")

    # 解析 MCP 响应
    raw = json.loads(mcp_response_text)
    # MCP 响应结构: {"ok":true, "response":{"transformed":{"tables":[...]}}}
    tables = raw.get("response", {}).get("transformed", {}).get("tables", [])

    capital_flow = []
    adjustment_factor = []
    for t in tables:
        if t.get("name") == "capital_flow":
            capital_flow = t.get("rows", [])
        elif t.get("name") == "adjustment_factor":
            adjustment_factor = t.get("rows", [])

    evidence = {
        "code": code,
        "tdx_code": code_num,
        "query_ts": query_ts,
        "source": "tdx_local (TdxSharePCCW.tdxf10_gg_jyds) via MCP tdx_api_data",
        "row_count": len(capital_flow),
        "capital_flow": capital_flow,
        "adjustment_factor": adjustment_factor,
        "adjustment_factor_count": len(adjustment_factor),
    }

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"jyds_{code_num}.json"
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {out} ({len(capital_flow)} rows, adj={len(adjustment_factor)})")
    return evidence


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("用法: python save_evidence.py <code> <mcp_response_file>")
        sys.exit(1)
    code = sys.argv[1]
    resp_file = sys.argv[2]
    resp_text = Path(resp_file).read_text(encoding="utf-8")
    save_evidence(code, resp_text)
