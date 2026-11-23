# -*- coding: utf-8 -*-
"""DS-DE-115 · compare_factor_maps 单测（第2项对拍核心，逻辑单一来源验证）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(r"D:/文档/WorkBuddy/FusionTrader") / "scripts"))
from de038_parity_check import compare_factor_maps

TH = 0.001
fails = []


def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'} {name}: got={got} want={want}")
    if not ok:
        fails.append(name)


# 1) 完全一致 → 全 pass
A = {"c1": {"ma_5": 10.0, "rsi_14": 55.0}}
B = {"c1": {"ma_5": 10.0, "rsi_14": 55.0}}
r = compare_factor_maps(A, B, TH)
check("exact", (r["pair_pass"], r["pair_mismatch"], r["max_rel"]), (2, 0, 0.0))

# 2) 边界内（rel=0.000999 ≤ 0.001 不算 mismatch；用 10.0 vs 10.0099 → 0.00099）
A = {"c1": {"x": 10.0}}
B = {"c1": {"x": 10.0099}}
r = compare_factor_maps(A, B, TH)
check("under_thresh", (r["pair_pass"], r["pair_mismatch"]), (1, 0))

# 3) 越界（rel≈0.011 > 0.001）
A = {"c1": {"x": 10.0}}
B = {"c1": {"x": 10.11}}
r = compare_factor_maps(A, B, TH)
check("over_thresh", (r["pair_pass"], r["pair_mismatch"], len(r["mismatch_samples"])), (0, 1, 1))

# 4) 恰好等于阈值（rel=0.001 → 不 > 阈值 → pass）
A = {"c1": {"x": 10.0}}
B = {"c1": {"x": 10.01}}
r = compare_factor_maps(A, B, TH)
check("at_thresh", (r["pair_pass"], r["pair_mismatch"]), (1, 0))

# 5) 双侧 NULL → nan 不计 pass/mismatch
A = {"c1": {"x": None, "y": 1.0}}
B = {"c1": {"x": None, "y": 1.0}}
r = compare_factor_maps(A, B, TH)
check("both_none", (r["pair_pass"], r["pair_mismatch"], r["pair_nan"]), (1, 0, 1))

# 6) 单侧 NULL → 仍计入 pair_nan（不计入比对，不判 mismatch）
A = {"c1": {"x": 1.0}}
B = {"c1": {"x": None}}
r = compare_factor_maps(A, B, TH)
check("one_side_none", (r["pair_pass"], r["pair_mismatch"], r["pair_nan"]), (0, 0, 1))

# 7) B 缺整个 code → codes_not_run
A = {"c1": {"x": 1.0}, "c2": {"x": 2.0}}
B = {"c1": {"x": 1.0}}
r = compare_factor_maps(A, B, TH)
check("missing_code", (r["pair_pass"], r["codes_not_run"]), (1, 1))

# 8) 非共同键不计
A = {"c1": {"x": 1.0, "z_extra": 99.0}}
B = {"c1": {"x": 1.0}}
r = compare_factor_maps(A, B, TH)
check("non_common_key", (r["pair_pass"], r["pair_mismatch"], r["pair_nan"]), (1, 0, 0))

# 9) A=0, B=0 → 视为一致 pass
A = {"c1": {"x": 0.0}}
B = {"c1": {"x": 0.0}}
r = compare_factor_maps(A, B, TH)
check("zero_zero", (r["pair_pass"], r["pair_mismatch"]), (1, 0))

# 10) A=0, B=0.5 → rel=1.0 mismatch
A = {"c1": {"x": 0.0}}
B = {"c1": {"x": 0.5}}
r = compare_factor_maps(A, B, TH)
check("zero_nonzero", (r["pair_pass"], r["pair_mismatch"]), (0, 1))

# 11) 多 code 部分 mismatch → codes_mismatch 计数
A = {"c1": {"x": 10.0}, "c2": {"x": 10.0}, "c3": {"x": 10.0}}
B = {"c1": {"x": 10.0}, "c2": {"x": 10.5}, "c3": {"x": 11.0}}
r = compare_factor_maps(A, B, TH)
check("multi_code", (r["pair_pass"], r["pair_mismatch"], r["codes_mismatch"]), (1, 2, 2))

# 12) 负价格类因子（如 macd_dif<0）相对差用 |A| 分母
A = {"c1": {"macd": -10.0}}
B = {"c1": {"macd": -10.005}}
r = compare_factor_maps(A, B, TH)
check("negative", (r["pair_pass"], r["pair_mismatch"]), (1, 0))

print("\n" + ("ALL PASS" if not fails else f"FAILED: {fails}"))
sys.exit(1 if fails else 0)
