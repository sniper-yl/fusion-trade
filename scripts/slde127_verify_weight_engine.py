"""SL-DE-127 任务③验证：权重引擎按 holding_period 口径过滤取数。

验证点：
  V1 holding_period=None（默认，向后兼容）→ 不过滤、返回全部 is_latest=1 非空 ICIR。
  V2 holding_period='h5' → 只返回 h5 口径因子（应含 gtja191_171、不含 h20 因子）。
  V3 holding_period='h20' → 只返回 h20 口径因子（应含 alpha101_040/gtja191_144、不含 h5）。
  V4 h5 取数 ∩ h20 取数 = ∅（口径互斥，禁混合加权的取数前提成立）。

只读（mode=ro + query_only），不写库、不判 admission。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.selection.weight_adaptive import load_icir_from_validation  # noqa: E402

DB = str(ROOT / "data" / "fusiontrader.db")
EXPECT_H5 = {"gtja191_171"}
EXPECT_H20 = {"alpha101_040", "gtja191_144"}


def main():
    all_map = load_icir_from_validation(DB)                       # V1 默认不过滤
    h5_map = load_icir_from_validation(DB, holding_period="h5")   # V2 h5
    h20_map = load_icir_from_validation(DB, holding_period="h20") # V3 h20

    print("V1 默认(None)取数: %d 因子 (含历史 NULL-period 行 + 新补 3 行)" % len(all_map))
    print("V2 h5 取数:", {k: round(v, 6) for k, v in h5_map.items()})
    print("V3 h20 取数:", {k: round(v, 6) for k, v in h20_map.items()})

    checks = []
    checks.append(("V2a h5 含 gtja191_171", "gtja191_171" in h5_map))
    checks.append(("V2b h5 ICIR=0.646295",
                   abs(h5_map.get("gtja191_171", 0) - 0.6462949203789338) < 1e-9))
    checks.append(("V3a h20 含 alpha101_040", "alpha101_040" in h20_map))
    checks.append(("V3b h20 含 gtja191_144", "gtja191_144" in h20_map))
    checks.append(("V3c h20 040 ICIR=0.528107",
                   abs(h20_map.get("alpha101_040", 0) - 0.5281070502831613) < 1e-9))
    checks.append(("V3d h20 144 ICIR=0.527996",
                   abs(h20_map.get("gtja191_144", 0) - 0.5279961379007797) < 1e-9))
    overlap = set(h5_map) & set(h20_map)
    checks.append(("V4 h5∩h20=∅(口径互斥)", overlap == set()))
    checks.append(("V2c h5 不含 h20 因子", not (set(h5_map) & EXPECT_H20)))
    checks.append(("V3e h20 不含 h5 因子", not (set(h20_map) & EXPECT_H5)))

    ok = True
    for name, passed in checks:
        print(("  ✅" if passed else "  ❌"), name)
        ok = ok and passed
    print("\n结论:", "全部通过" if ok else "存在失败", "| h5∩h20 =", overlap or "∅")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
