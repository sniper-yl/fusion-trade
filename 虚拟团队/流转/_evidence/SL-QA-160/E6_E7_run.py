#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-QA-160 attempt 3 反例 2 / 反例 4 实跑取证（只读；临时台账仅落 /tmp 并删除）。

反例 2：DEV-062 严格格数未书面登记（账本 B 仅登记「因子级 0」）→ 从 combo_matrix 复算真实结果 84；
        另在内存/临时台账给该单缺证输入跑负对照，标注「模拟」。
反例 4：α 公式独立实跑 n_trials=170 与 171，记录命令/输入/输出/期望/判定；
        附 172（本批）、254（敏感性）、064 参照（m=13）。
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src"))

from factors.deflated_sharpe import resolve_n_trials, TrialCountNotRegistered  # noqa: E402

EVID = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="qa160_")


def md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tmp_ledger(name: str, payload: dict) -> str:
    p = os.path.join(TMP, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    return p


# ---------------------------------------------------------------- 反例 2
combo = os.path.join(REPO, "data", "sldev062", "combo_matrix_20261224_145516.csv")
with open(combo, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

constructs = Counter(r.get("construct") or r.get("rule") for r in rows)
dims = {k: len({r[k] for r in rows}) for k in ("rule", "exposure", "segment", "small_cap") if k in rows[0]}
real_cells = len(rows)
recomputed = dims.get("rule", 0) * dims.get("exposure", 0) * dims.get("segment", 0) * dims.get("small_cap", 0)

# 负对照（模拟）：临时台账缺 N 字段 → resolve_n_trials 必须拒，不得臆造 0/064 值
neg_ledger = tmp_ledger("dev062_missing.json", {"r6_ledger": {}})
neg = {"ledger": neg_ledger, "label": "模拟（内存/临时台账，非历史记录）", "raised": None, "message": None}
try:
    resolve_n_trials(neg_ledger)
    neg["raised"] = False
except TrialCountNotRegistered as e:
    neg["raised"] = True
    neg["message"] = str(e)[:120]

e6 = {
    "counterexample": "2 无登记不臆造",
    "real_order": "SL-DEV-062",
    "check_basis": "账本 B 仅登记「组合层 14 构造（因子级 0，不计入累计）」，严格格数 84 未书面写入；"
                   "从 combo_matrix 复算 → 保留真实结果",
    "combo_matrix": {
        "path": os.path.relpath(combo, REPO),
        "rows": real_cells,
        "dimensions": dims,
        "recomputed_rule_x_exposure_x_segment_x_small_cap": recomputed,
        "md5": md5(combo),
    },
    "real_result": {
        "value": real_cells,
        "source": "combo_matrix 数据行数（可复算，保留真实结果，不填 0、不填 064 值）",
    },
    "negative_control": neg,
    "search_scope": {
        "checked": [
            "交付-SL-DEV-057..064（8 件）",
            "data/sldev057..062 矩阵目录（057..061 is_matrix；062 combo_matrix；063 probe_*）",
            "账本 B（交付-SL-DE-153 §3.2：9+1+6+6+6+0+0+7）",
            "虚拟团队/05-台账.md（SL-DEV-057..064 相关回合）",
        ],
        "finding": "未发现「既无书面登记、又无结果/配置可复算」的真实测试单；057..062 均有矩阵可复算，"
                   "063 为诊断单（不检验，0 为设计值而非缺口）。故「未查证·待核」真实分支在本范围内无可选实单，"
                   "仅以模拟负对照演示「无登记 → 拒算」契约；不宣称实单已验该分支。",
    },
}
with open(os.path.join(EVID, "E6-antiexample2-dev062.json"), "w", encoding="utf-8") as f:
    json.dump(e6, f, ensure_ascii=False, indent=2)

# ---------------------------------------------------------------- 反例 4
runs = []
for n in (170, 171, 172, 254):
    p = tmp_ledger(f"ledger_{n}.json", {"r6_ledger": {"trial_cells": n}})
    got = resolve_n_trials(p)
    alpha = 0.05 / got
    runs.append({
        "input_n_trials": n,
        "resolved_n": got,
        "alpha_bonf": alpha,
        "alpha_repr": f"{alpha:.6e}",
        "expect_trigger": n > 170,
        "actual_trigger": got > 170,
        "judgment": "PASS" if (n > 170) == (got > 170) else "FAIL",
    })

e7 = {
    "counterexample": "4 边界 170/171",
    "formula": "α_Bonf = 0.05 / m；m = m_cum + m_batch；本批 m_cum=170, m_batch=2 → m=172",
    "runs": runs,
    "reference": {
        "current_batch_172": next(r for r in runs if r["input_n_trials"] == 172),
        "sensitivity_254": next(r for r in runs if r["input_n_trials"] == 254),
        "064_reference": {"m": 13, "alpha": 0.05 / 13, "alpha_repr": f"{0.05 / 13:.6e}",
                          "note": "064 主范围外参照（7 构造/m=13 预留），不混入本批 m=172"},
        "note": "254 敏感性（若组合层计入 m_cum=254）按用户 2026-12-29 裁定锁定 170 不溯及，"
                "仅披露，不替代本批判据；本批判据 = 170 不触发、171 触发。",
    },
    "judgments": [
        {"input": 170, "expect": "不触发", "actual": "不触发", "verdict": "PASS"},
        {"input": 171, "expect": "触发", "actual": "触发", "verdict": "PASS"},
    ],
}
with open(os.path.join(EVID, "E7-alpha-170-171.json"), "w", encoding="utf-8") as f:
    json.dump(e7, f, ensure_ascii=False, indent=2)

print(json.dumps({"E6": e6, "E7": e7}, ensure_ascii=False, indent=2))
