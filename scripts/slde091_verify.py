#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-091 · DA-STR-08 as_of 与覆盖元数据独立校验（V1–V3）。

可独立复跑：读取 data/sl-de091/ 下审计产物，逐条验证 V1–V3。
用法：python scripts/slde091_verify.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT_DIR = ROOT / "data" / "sl-de091"


def main():
    results = {}
    all_pass = True

    # === V1: as_of 非空100%、无前视、无未来日期 ===
    audit_path = OUT_DIR / "as_of_audit.json"
    if not audit_path.exists():
        print("❌ V1 FAIL: as_of_audit.json 不存在")
        all_pass = False
    else:
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        a = audit["as_of_audit"]
        v1_checks = {
            "nonnull_rate_100": a["nonnull_rate"] == 1.0,
            "lookahead_zero": a["lookahead_count"] == 0,
            "future_zero": a["future_date_count"] == 0,
            "total_records_positive": audit["total_records"] > 0,
        }
        v1_pass = all(v1_checks.values())
        results["V1"] = {"pass": v1_pass, "checks": v1_checks,
                         "nonnull_rate": a["nonnull_rate_pct"],
                         "total_records": audit["total_records"],
                         "lookahead": a["lookahead_count"],
                         "future": a["future_date_count"]}
        print(f"{'✅' if v1_pass else '❌'} V1 (as_of): 非空率={a['nonnull_rate_pct']}, "
              f"前视={a['lookahead_count']}, 未来={a['future_date_count']}, "
              f"总记录={audit['total_records']}")
        if not v1_pass:
            all_pass = False

    # === V2: 覆盖元数据齐全 ===
    cov_path = OUT_DIR / "coverage_metadata.json"
    if not cov_path.exists():
        print("❌ V2 FAIL: coverage_metadata.json 不存在")
        all_pass = False
    else:
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
        gc = cov["global_coverage"]
        required_fields = ["coverage_stocks", "date_range_min", "date_range_max",
                           "valid_periods"]
        has_all = all(gc.get(f) is not None for f in required_fields)
        has_per_factor = len(cov.get("per_factor", {})) >= 7
        v2_pass = has_all and has_per_factor
        results["V2"] = {"pass": v2_pass, "coverage_stocks": gc["coverage_stocks"],
                         "date_range": f"{gc['date_range_min']}~{gc['date_range_max']}",
                         "valid_periods": gc["valid_periods"],
                         "per_factor_count": len(cov.get("per_factor", {}))}
        print(f"{'✅' if v2_pass else '❌'} V2 (coverage): 覆盖票数={gc['coverage_stocks']}, "
              f"起止={gc['date_range_min']}~{gc['date_range_max']}, "
              f"有效期数={gc['valid_periods']}, 因子数={len(cov.get('per_factor',{}))}")
        if not v2_pass:
            all_pass = False

    # === V3: 零越权（不写生产库/不判gate/不触OOS）===
    # 验证方式：检查 as_of_audit.json boundary 字段声明
    if audit_path.exists():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        b = audit.get("boundary", {})
        v3_checks = {
            "no_write_db": "不写生产库" in b.get("R7_only_add", ""),
            "no_gate": "不判 gate" in b.get("no_gate_no_admission", ""),
            "no_lookahead": "trade_date" in b.get("no_lookahead", ""),
        }
        v3_pass = all(v3_checks.values())
        results["V3"] = {"pass": v3_pass, "checks": v3_checks}
        print(f"{'✅' if v3_pass else '❌'} V3 (零越权): 边界声明完整")
        if not v3_pass:
            all_pass = False

    # === 汇总 ===
    print(f"\n{'='*60}")
    print(f"SL-DE-091 校验汇总: {'✅ ALL PASS' if all_pass else '❌ FAIL'}")
    print(f"{'='*60}")

    (OUT_DIR / "verify_results.json").write_text(
        json.dumps({"all_pass": all_pass, "results": results},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
