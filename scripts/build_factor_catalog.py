"""生成 config/factor_catalog.json —— 可指认的因子清单（注册表种子）。

清单枚举 `src/factors/*.py` 中**实际存在**的因子函数，逐条给出：
  factor_id / 名称 / 族别 / 来源档位（照搬|适配|原创）/ 源文件:行号 / 公式 / 依赖字段

覆盖三类：
  1. builtin（23 个，实现在 src/indicators/，由 factors.pipeline 统一入口输出）；
  2. margin（4 个，src/factors/margin.py，来自 SL-DEV-005/007 研究脚本，原创）；
  3. alpha158（158 个，src/factors/alpha158.py，Qlib MIT 公式，照搬）。

用法：python scripts/build_factor_catalog.py
随后 `alpha158_registry.register_alpha158` + `registry.seed_builtin` 应覆盖清单全部条目。
"""
from __future__ import annotations

import inspect
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.factors import alpha158 as a158                      # noqa: E402
from src.factors.alpha158_expressions import EXPRESSIONS      # noqa: E402
from src.factors import margin                                # noqa: E402
from src.factors.registry import _BUILTIN_SPECS               # noqa: E402

OUT = os.path.join(ROOT, "config", "factor_catalog.json")

# 23 个内置因子 → 实际计算函数（文件中真正产出该列的函数）
BUILTIN_PROVENANCE = {
    "ma_5": ("src/indicators/technical.py", "ma_system"),
    "ma_10": ("src/indicators/technical.py", "ma_system"),
    "ma_20": ("src/indicators/technical.py", "ma_system"),
    "ma_60": ("src/indicators/technical.py", "ma_system"),
    "ma_bias_20": ("src/indicators/technical.py", "ma_system"),
    "macd_dif": ("src/indicators/technical.py", "macd"),
    "macd_dea": ("src/indicators/technical.py", "macd"),
    "macd_hist": ("src/indicators/technical.py", "macd"),
    "rsi_14": ("src/indicators/technical.py", "rsi"),
    "boll_mid": ("src/indicators/technical.py", "bollinger"),
    "boll_upper": ("src/indicators/technical.py", "bollinger"),
    "boll_lower": ("src/indicators/technical.py", "bollinger"),
    "boll_width": ("src/indicators/technical.py", "bollinger"),
    "boll_pctb": ("src/indicators/technical.py", "bollinger"),
    "dollar_volume_proxy": ("src/indicators/fundamental.py", "compute_all"),
    "amount_ma5": ("src/indicators/flow.py", "compute_all"),
    "amount_ratio": ("src/indicators/flow.py", "compute_all"),
    "vol_ma5": ("src/indicators/flow.py", "compute_all"),
    "vol_ratio": ("src/indicators/flow.py", "compute_all"),
    "flow_proxy": ("src/indicators/flow.py", "compute_all"),
    "limit_up_flag": ("src/indicators/sentiment.py", "compute_all"),
    "turnover_anomaly": ("src/indicators/sentiment.py", "compute_all"),
    "limit_streak": ("src/indicators/sentiment.py", "compute_all"),
}

MARGIN_PROVENANCE = {
    "A3_short_ratio": "short_ratio",
    "A5_buy_turnover": "buy_turnover",
    "A6_buy_to_balance": "buy_to_balance",
    "A7_short_to_mv": "short_to_mv",
}


def _line_of(rel_path: str, symbol: str) -> int:
    path = os.path.join(ROOT, rel_path)
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            if line.lstrip().startswith(f"def {symbol}("):
                return i
    raise SystemExit(f"{rel_path} 中找不到 def {symbol}")


def _line_of_func(func) -> int:
    return int(inspect.getsourcelines(func)[1])


def builtin_entries():
    out = []
    for fid, name, cat, formula, params, deps in _BUILTIN_SPECS:
        rel, sym = BUILTIN_PROVENANCE[fid]
        out.append({
            "factor_id": fid, "name": name, "family": "builtin_indicator",
            "category": cat, "source_tier": "原创",
            "source_file": rel, "source_line": _line_of(rel, sym),
            "source_symbol": sym, "formula": formula,
            "params": params, "dependencies": deps,
            "compute_entry": "src.indicators.compute_all",
        })
    return out


def margin_entries():
    out = []
    for spec in margin.MARGIN_SPECS:
        sym = MARGIN_PROVENANCE[spec["factor_id"]]
        func = getattr(margin, sym)
        out.append({
            "factor_id": spec["factor_id"], "name": spec["name"], "family": "margin",
            "category": "margin", "source_tier": "原创",
            "source_file": "src/factors/margin.py", "source_line": _line_of_func(func),
            "source_symbol": sym, "formula": spec["formula"],
            "params": spec.get("params", {}),
            "dependencies": spec.get("dependencies", []),
            "compute_entry": "src.factors.margin.compute_all",
        })
    return out


def alpha158_entries():
    out = []
    for fid in sorted(a158.FACTOR_FUNCS):
        func = a158.FACTOR_FUNCS[fid]
        group, window, base = fid.split("_")[1], int(fid.split("_")[2]), "_".join(fid.split("_")[3:])
        cat = "price" if group in ("kbar", "price") else "technical"
        if group == "rolling" and base in ("corr", "cord", "vma", "vstd", "wvma",
                                           "vsump", "vsumn", "vsumd"):
            cat = "volume"
        expr = EXPRESSIONS[fid]
        out.append({
            "factor_id": fid, "name": f"Alpha158 {base.upper()}{window if window else ''}",
            "family": "alpha158", "subfamily": group,
            "category": cat, "source_tier": "照搬",
            "source_file": "src/factors/alpha158.py",
            "source_line": _line_of_func(func), "source_symbol": fid,
            "formula": expr, "params": {"window": window, "qlib_group": group},
            "dependencies": [f for f in ("open", "high", "low", "close", "volume", "vwap")
                             if f"${f}" in expr],
            "compute_entry": "src.factors.alpha158.compute_all",
            "license": "MIT (qlib 0.9.7 Alpha158DL)",
        })
    return out


def main():
    entries = builtin_entries() + margin_entries() + alpha158_entries()
    ids = [e["factor_id"] for e in entries]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SystemExit(f"清单出现重复 factor_id：{dup}")
    by_family = {}
    by_tier = {}
    for e in entries:
        by_family[e["family"]] = by_family.get(e["family"], 0) + 1
        by_tier[e["source_tier"]] = by_tier.get(e["source_tier"], 0) + 1
    payload = {
        "generated_at": "2026-11-13",
        "generator": "scripts/build_factor_catalog.py",
        "purpose": "可指认的因子清单：注册表种子，注册必须覆盖全部条目（缺项即失败）",
        "counts": {"total": len(entries), "by_family": by_family, "by_tier": by_tier},
        "families": {
            "builtin_indicator": "src/indicators 的 23 个指标因子（由 factors.pipeline 统一入口输出）",
            "margin": "4 个两融因子（SL-DEV-005/007 事前锁定公式，逐字迁入）",
            "alpha158": "Qlib Alpha158 的 158 个价量因子（MIT，纯 pandas 移植）",
        },
        "source_tiers": {
            "原创": "本项目自研或研究脚本既有公式",
            "照搬": "外部公式原文移植（Alpha158）",
            "适配": "外部公式改写口径后使用（本清单暂无）",
        },
        "factors": entries,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"out": OUT, "total": len(entries),
                      "by_family": by_family, "by_tier": by_tier}, ensure_ascii=False))


if __name__ == "__main__":
    main()
