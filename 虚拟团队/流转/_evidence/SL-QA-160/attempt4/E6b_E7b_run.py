#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-QA-160 attempt 4 反例 2 / 反例 4 补正取证（只读；缺证对照仅用内存 dict，不落库外临时目录）。

反例 2：DEV-062 严格格数未书面登记（账本 B 仅登记「因子级 0」）→ 从 combo_matrix 复算真实结果 84
        （保留真实可复算结论）；缺证负对照仅用内存 dict（不写 /tmp、不写库外临时目录），
        标明模拟输入、异常与实际输出「未查证·待核」，不填零、不声称历史缺口。
反例 4：区分触发输入（N_cells）与校正分母（N_cells + m_batch）：
        阈值只比 N_cells > 170；触发时校正分母 = N_cells + 2；本批锁定分母 = m_cum + m_batch = 170 + 2 = 172；
        172 是分母、不是 N_cells；敏感性 m_cum=254 → 本批假设 α 分母 254 + 2 = 256，仅披露、不溯及。
        （第三轮 E7 以 0.05/got 计算并把 172 当触发输入，本次纠正并保留原结果说明差异。）
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src"))

from factors.deflated_sharpe import (  # noqa: E402
    resolve_n_trials,
    _extract_n_from_ledger,
    TrialCountNotRegistered,
)

EVID = os.path.dirname(os.path.abspath(__file__))
M_BATCH = 2  # 本批预注册送验格数（DE-153 §四：C-1 zb_cnt_30d + C-2 dzjy_inst_net_30d），锁定不得追加


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ================= 反例 2：DEV-062 缺书面格数 → 复算真实 84 + 内存缺证负对照 =================
combo_path = os.path.join(REPO, "data", "sldev062", "combo_matrix_20261224_145516.csv")
with open(combo_path, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
dims = {k: len({r[k] for r in rows}) for k in ("rule", "exposure", "segment", "small_cap") if k in rows[0]}
real_cells = len(rows)
recomputed = dims.get("rule", 0) * dims.get("exposure", 0) * dims.get("segment", 0) * dims.get("small_cap", 0)
real_order = {
    "task_id": "SL-DEV-062",
    "conclusion": "84 组合层格（14 构造 × 3 段 × 2 档）",
    "source": "data/sldev062/combo_matrix_20261224_145516.csv",
    "md5": md5(combo_path),
    "sha256": sha256(combo_path),
    "rows": real_cells,
    "dimensions": dims,
    "recomputed": recomputed,
    "recomputable": True,
}

# 缺证负对照：仅内存 dict（模拟输入，不落库外临时目录、不写 /tmp）
# 直接调用 resolve_n_trials 的 dict 抽取层 _extract_n_from_ledger，避免落临时文件
neg_ledger = {"r6_ledger": {}}  # 模拟：缺书面登记且无矩阵/配置可复算
neg_exc = None
try:
    _extract_n_from_ledger(neg_ledger)
except TrialCountNotRegistered as e:
    neg_exc = {"type": type(e).__name__, "message": str(e)}
negative_control = {
    "marked": "模拟（内存 dict，非实单；不写 /tmp、不写库外临时目录）",
    "input_in_memory": neg_ledger,
    "exception": neg_exc,
    "actual_output": "未查证·待核",
    "not_zero": True,
    "not_historical_gap": True,
}

# ================= 反例 4：触发输入 vs 校正分母 =================
m_cum = resolve_n_trials(os.path.join(REPO, "data", "trials_ledger.json"))
batch_denominator = m_cum + M_BATCH
batch_alpha = 0.05 / batch_denominator

# 本批 N_cells（SL-DE-154 复核结论：28 因子级 / 112 含组合层）
batch_n_cells = {"factor_level": 28, "with_combo_layer": 112}
batch_triggered = {k: (v > m_cum) for k, v in batch_n_cells.items()}

# 边界：阈值只比 N_cells > m_cum（=170）；触发时校正分母 = N_cells + m_batch
boundary = []
for n_cells in (170, 171):
    triggered = n_cells > m_cum
    row = {
        "N_cells": n_cells,
        "threshold": "N_cells > 170",
        "triggered": triggered,
        "denominator_if_triggered": n_cells + M_BATCH if triggered else None,
        "alpha_prime_if_triggered": (0.05 / (n_cells + M_BATCH)) if triggered else None,
        "note": ("不触发（170 不 > 170）" if not triggered
                 else "触发（171 > 170），校正分母 = N_cells + 2 = 173"),
    }
    boundary.append(row)

# 敏感性：m_cum=254（若组合层计入）→ 本批假设 α 分母 = 254 + m_batch = 256，仅披露
m_cum_sensitivity = 254
sensitivity = {
    "m_cum_sensitivity": m_cum_sensitivity,
    "denominator": m_cum_sensitivity + M_BATCH,
    "alpha": 0.05 / (m_cum_sensitivity + M_BATCH),
    "disclosure_only": True,
    "no_retroactive": True,
}

e7 = {
    "task": "SL-QA-160",
    "attempt": 4,
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "semantics": {
        "trigger_input": "N_cells（DEV-057..062 实际送验格数，非 m_cum、非分母）",
        "threshold": "N_cells > 170",
        "correction_denominator_if_triggered": "N_cells + m_batch（N_cells + 2）",
        "locked_denominator_not_triggered": "m_cum + m_batch = 170 + 2 = 172",
        "note": "172 是分母（m_cum + m_batch），不是本批实测格数 N_cells",
    },
    "m_batch": M_BATCH,
    "m_cum_from_ledger": m_cum,
    "batch": {
        "N_cells": batch_n_cells,
        "triggered": batch_triggered,
        "denominator": batch_denominator,
        "alpha_bonf": batch_alpha,
    },
    "boundary": boundary,
    "sensitivity": sensitivity,
    "third_round_difference": {
        "error": "第三轮 E7 以 0.05/got 计算，把 172 当触发输入并写 current_batch_172.actual_trigger=true",
        "correction": ("172 是分母（m_cum+m_batch）不是 N_cells；本批 N_cells=28/112 均 ≤170 不触发；"
                       "触发时校正分母为 N_cells+2（如 171→173），非 N_cells"),
    },
}

e6 = {
    "task": "SL-QA-160",
    "attempt": 4,
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "real_order": real_order,
    "negative_control": negative_control,
}

for name, obj in (("E6b-反例2-缺证负对照.json", e6), ("E7b-反例4-触发分母分离.json", e7)):
    with open(os.path.join(EVID, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    print("written", name)
print("m_cum =", m_cum, "| batch denominator =", batch_denominator, "| batch alpha =", batch_alpha)
print("boundary =", [(b["N_cells"], b["triggered"], b["denominator_if_triggered"]) for b in boundary])
print("sensitivity denominator =", sensitivity["denominator"], "| alpha =", sensitivity["alpha"])
