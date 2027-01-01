# -*- coding: utf-8 -*-
"""SL-DEV-054 · Deflated Sharpe Ratio（DSCR）多试验过拟合校正 · 策略线。

回测夏普未做多试验校正时是"注水"的：N 次试验下，即使真实夏普为 0，最大夏普的
期望也 >0（选择偏误）。Bailey & López de Prado (2014) 的 Deflated Sharpe Ratio
把单次回测夏普经 E[max SR] 扣除后换算成概率（PSR），回答"这个夏普在 N 次试验下
是否仍显著"。

本模块在**不改动既有六门槛 / IC-ICIR 主路径**的前提下，提供一条并行的多试验校正
诊断（纯算子 + 接入原语，**自身不建库连接、不写文件、不含 SQL 写路径**；只读 I/O
与逐因子取证由 `scripts/sldev054/run_dscr.py` 承担）：

  E-1 DSCR 算子   `deflated_sharpe_ratio`     —— 输入回测夏普 + 试验次数 N + 试验
                                                 分布参数，输出校正后 DSCR 与显著判定。
  E-2 接入验证引擎 `annotate_admission_with_dscr` —— 把 DSCR 作为**附加诊断**挂到六门槛
                                                 结果上（不替代、不挤掉主路径）；显著判定
                                                 仅供守门人参考，不构成 gate/admission。
  E-3 试验次数来源 `resolve_n_trials`          —— N 取自试验次数台账（R6），**不自造、
                                                 不从结果反推**；缺 N → raise
                                                 `TrialCountNotRegistered("试验次数未登记")`。
  E-4 取证         `scripts/sldev054/run_dscr.py` —— 逐因子 DSCR 落 data/sldev054/。

口径纪律（R5/R6，对齐 SL-DEV-053 漂移闭环的锁定模式）：
  * 阈值 / 默认偏度峰度 / 最小 N 全部锁定在 `LOCKED_DSCR_CONFIG` 并给 sha256 指纹；
    `ensure_config_locked` 对任何偏离（含未知键）一律 raise，禁止静默改判。
  * N **只能**经 `resolve_n_trials` 从试验次数台账读取；台账缺失/不可解析 → 显式报错，
    绝不默认 N=1、绝不在代码里写死 N、绝不从回测结果反推 N（R6 死线）。
  * 显著判定（PSR ≥ 阈值）只产**诊断提示**，不构成 gate / admission 放行；admission 归守门人。
    本模块不判 gate/admission、不触 OOS 一次性判定权、不写库、不改 `src/factors/` 既有因子逻辑。

公式（Bailey, D.H. & López de Prado, M. (2014), "The Deflated Sharpe Ratio",
J. Portfolio Management 40(5), 96–109）：
    E[max SR] = σ · [ (1−γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(N·e)) ]      （N>1）
        γ = Euler–Mascheroni ≈ 0.5772156649，e ≈ 2.718281828，σ = 试验夏普标准差。
    PSR     = Φ( (SR − E[max SR]) · √(T−1) / √(1 − γ₃·SR + (γ₄−1)/4 · SR²) )
        T = 样本期数，γ₃ = 偏度，γ₄ = 绝对峰度（正态=3）。
    DSCR    = SR − E[max SR]（与 SR 同量纲的"扣水后"夏普）。

边界：不改 `src/factors/` 既有因子逻辑；不判 gate/admission；不写库；不触 OOS；
      不替代 IC/ICIR 主路径；N 不自造（R6）。
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import re
from typing import Any, Mapping

# ---------------------------------------------------------------------------
# 锁定口径（R5/R6：改这里 = 改口径，必须走守门人裁定并更新指纹）
# ---------------------------------------------------------------------------

LOCKED_DSCR_CONFIG: dict[str, Any] = {
    "psr_threshold": 0.95,      # PSR 显著阈值（α=0.05）；≥ 阈值 → significant
    "default_skewness": 0.0,    # 收益偏度 γ₃ 默认（正态假设）
    "default_kurtosis": 3.0,    # 收益绝对峰度 γ₄ 默认（正态=3）
    "min_n_trials": 1,          # 试验次数 N 下限（N<1 非法）
    "default_sr_std_fallback": 1.0,  # 试验夏普标准差 σ 缺省（仅诊断，须留痕）
}

# DSCR 公式常数（论文锁定，非可调参数）
_EULER_MASCHERONI = 0.5772156649015329
_E = math.e

LOCKED_DSCR_FINGERPRINT = "sha256:" + hashlib.sha256(
    json.dumps(LOCKED_DSCR_CONFIG, sort_keys=True).encode("utf-8")
).hexdigest()

# 只读自证用：禁止的写库调用名 + SQL 写语句模式（编译为正则，避免源码自匹配）。
_FORBIDDEN_CALL_NAMES = frozenset({
    "commit", "executemany", "executescript", "to_sql", "to_csv", "to_json",
    "write_parameter", "write_param", "save_param", "save_config", "update_config",
})
_SQL_WRITE_PATTERNS = (
    re.compile(r"\bUPDATE\s+[\w\"'\[\].]+\s+SET\b", re.IGNORECASE),
    re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE),
    re.compile(r"\bREPLACE\s+INTO\b", re.IGNORECASE),
    re.compile(r"\bDELETE\s+FROM\b", re.IGNORECASE),
    re.compile(r"\bALTER\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE),
    re.compile(r"\bCREATE\s+TABLE\b", re.IGNORECASE),
)
# 准入判决类函数名（本模块不得定义；用于只读自证「不判 gate/admission」）。
# 以 AST FunctionDef 名比对，避免子串自匹配；诊断函数 annotate_admission_with_dscr 不在此列。
_ADMISSION_DECISION_FUNCS = frozenset({
    "admit", "admit_factor", "gate_pass", "judge_admission", "decide_admission",
    "approve_admission", "admission_gate", "run_gate", "judge_gate", "pass_gate",
})


class DscrConfigDriftError(RuntimeError):
    """DSCR 口径/参数漂移（R5）：与锁定口径不一致即 raise，禁止静默改判。"""


class TrialCountNotRegistered(RuntimeError):
    """试验次数 N 未登记（R6 死线）。

    N 必须来自试验次数台账；台账缺失 / 不可解析 / 字段缺失 / N<1 时显式报错。
    调用方不得在代码里写死 N、不得从回测结果反推 N、不得在缺 N 时默认 N=1。
    """


# ---------------------------------------------------------------------------
# 口径锁定 / 指纹（R5）
# ---------------------------------------------------------------------------

def config_fingerprint(config: Mapping[str, Any] | None = None) -> str:
    """口径指纹（sha256）：用于锁定快照与漂移检测（对齐 SL-DEV-053）。"""
    cfg = dict(LOCKED_DSCR_CONFIG if config is None else config)
    blob = json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(blob).hexdigest()


def locked_config_snapshot() -> dict[str, Any]:
    """锁定配置的可序列化快照（含指纹；落盘留痕用）。"""
    return {
        "config": dict(LOCKED_DSCR_CONFIG),
        "fingerprint": LOCKED_DSCR_FINGERPRINT,
        "note": "SL-DEV-054 DSCR 口径锁定；改 LOCKED_DSCR_CONFIG 须守门人裁定并更新指纹",
    }


def ensure_config_locked(config: Mapping[str, Any] | None = None) -> None:
    """口径锁定检查（R5）：与 LOCKED_DSCR_CONFIG 不一致 → raise。

    允许 config=None（用锁定值）；任何键值偏离 / 未知键 → `DscrConfigDriftError`。
    """
    cfg = dict(LOCKED_DSCR_CONFIG if config is None else config)
    unknown = set(cfg) - set(LOCKED_DSCR_CONFIG)
    if unknown:
        raise DscrConfigDriftError(f"检测到未知 DSCR 口径键（禁止静默扩参）：{sorted(unknown)}")
    for key, expected in LOCKED_DSCR_CONFIG.items():
        got = cfg.get(key, expected)
        if got != expected:
            raise DscrConfigDriftError(
                f"DSCR 口径漂移：{key} 期望 {expected!r}，实际 {got!r}；"
                "改口径须守门人裁定并更新 LOCKED_DSCR_FINGERPRINT（R5）")


# ---------------------------------------------------------------------------
# E-3：试验次数台账解析（R6 死线 · 不自造 N）
# ---------------------------------------------------------------------------

def _default_ledger_candidates() -> list[str]:
    """仓库内试验次数台账的候选路径（只读查找顺序）。"""
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return [os.path.join(repo_root, "data", "trials_ledger.json")]


def _extract_n_from_ledger(ledger: Mapping[str, Any]) -> int:
    """从台账 dict 抽取试验次数 N。

    兼容多种登记写法（按优先级）：
      1. r6_ledger.trial_cells / .trial_cells_after（R6 检验格数）
      2. r6_ledger.experiments / .experiments_after（族实验次数）
      3. 顶层 trial_count / n_trials / trial_cells
    抽取不到或 N<1 → raise TrialCountNotRegistered。
    """
    r6 = ledger.get("r6_ledger", {}) or {}

    def _pick(d: Mapping[str, Any], *keys: str):
        for k in keys:
            if k in d and d[k] is not None:
                return d[k]
        return None

    # 1) R6 检验格数（现行口径，SL-253 实定 135 格）
    tc = r6.get("trial_cells") if "trial_cells" in r6 else _pick(
        r6, "trial_cells_after", "trial_cells_current", "trial_cells_value")
    if tc is None:
        tc = ledger.get("trial_cells")
    if tc is not None:
        n = tc.get("after", tc.get("current", tc.get("value"))) if isinstance(tc, Mapping) else tc
        try:
            n_int = int(n)
        except (TypeError, ValueError) as e:
            raise TrialCountNotRegistered(
                f"试验次数台账 trial_cells 无法解析为整数 N：{tc!r}（{e}）。"
                "N 须来自台账，不得自造/从结果反推（R6 死线）。") from e
        if n_int < 1:
            raise TrialCountNotRegistered(f"试验次数台账 trial_cells={n_int} < 1，非法（N 须 ≥1）。")
        return n_int

    # 2) 族实验次数
    exp = r6.get("experiments") if "experiments" in r6 else _pick(
        r6, "experiments_after", "experiments_current", "experiments_value")
    if exp is not None:
        n = exp.get("after", exp.get("current", exp.get("value"))) if isinstance(exp, Mapping) else exp
        try:
            n_int = int(n)
        except (TypeError, ValueError) as e:
            raise TrialCountNotRegistered(
                f"试验次数台账 experiments 无法解析为整数 N：{exp!r}（{e}）。") from e
        if n_int < 1:
            raise TrialCountNotRegistered(f"试验次数台账 experiments={n_int} < 1，非法。")
        return n_int

    # 3) 顶层兜底字段
    for key in ("trial_count", "n_trials", "trial_cells"):
        if key in ledger and ledger[key] is not None:
            try:
                n_int = int(ledger[key])
            except (TypeError, ValueError) as e:
                raise TrialCountNotRegistered(
                    f"试验次数台账 {key} 无法解析：{ledger[key]!r}（{e}）。") from e
            if n_int < 1:
                raise TrialCountNotRegistered(f"试验次数台账 {key}={n_int} < 1，非法。")
            return n_int

    raise TrialCountNotRegistered(
        "试验次数未登记：台账中缺少 N 字段（r6_ledger.trial_cells / experiments 或顶层 "
        "trial_count / n_trials / trial_cells 均缺）。N 必须来自试验次数台账（R6 死线），"
        "缺 N 时显式报错，不得默认、不得自造、不得从回测结果反推。")


def resolve_n_trials(ledger_path: str | None = None) -> int:
    """从试验次数台账解析当前试验次数 N（E-3 / R6 死线）。

    查找顺序：
      1. 显式 `ledger_path`；
      2. 仓库规范单点台账 `data/trials_ledger.json`。
    台账缺失 / 不可解析 / 无 N 字段 / N<1 → raise `TrialCountNotRegistered`。

    ⚠️ 本函数**只读台账**，不自造 N、不从回测结果反推 N。admission / 逐因子评估
       必须经本函数取 N，不得绕过、不得在调用处写死 N。
    """
    candidates: list[str] = []
    if ledger_path:
        candidates.append(ledger_path)
    else:
        candidates.extend(_default_ledger_candidates())

    for p in candidates:
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                ledger = json.load(f)
        except (OSError, ValueError) as e:
            raise TrialCountNotRegistered(
                f"试验次数台账解析失败（{p}）：{e}；N 须来自台账，不得自造（R6 死线）。") from e
        if not isinstance(ledger, Mapping):
            raise TrialCountNotRegistered(
                f"试验次数台账（{p}）须为 JSON 对象，实际 {type(ledger).__name__}。")
        return _extract_n_from_ledger(ledger)

    searched = "、".join(candidates)
    raise TrialCountNotRegistered(
        f"试验次数未登记：未找到试验次数台账（查找：{searched}）。"
        "N 必须来自试验次数台账（R6 死线），缺 N 时显式报错，不得默认、不得自造、"
        "不得从回测结果反推 N。")


# ---------------------------------------------------------------------------
# E-1：DSCR 算子核心
# ---------------------------------------------------------------------------

def expected_max_sharpe(n_trials: int, sr_std: float) -> float:
    """E[max SR]：N 次试验、试验夏普标准差 σ 下，最大夏普的期望值。

        E[max SR] = σ · [ (1−γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(N·e)) ]   （N>1）

    N=1 时 1−1/N=0 → Φ⁻¹(0)=−∞，单次试验无多重比较偏误，约定 E[max SR]=0（显式记注，
    不静默）。σ=0（试验无离散）→ E[max SR]=0。

    参数：
        n_trials: 试验次数 N（≥1）。
        sr_std:   试验夏普标准差 σ（≥0）。
    返回：E[max SR]（与 SR 同量纲）。
    """
    if n_trials < 1:
        raise ValueError(f"试验次数 N={n_trials} < 1，非法（N 须 ≥1）。")
    if sr_std < 0:
        raise ValueError(f"试验夏普标准差 σ={sr_std} < 0，非法。")
    if sr_std == 0 or n_trials == 1:
        return 0.0
    from scipy.stats import norm
    z1 = norm.ppf(1.0 - 1.0 / n_trials)
    z2 = norm.ppf(1.0 - 1.0 / (n_trials * _E))
    return float(sr_std * ((1.0 - _EULER_MASCHERONI) * z1 + _EULER_MASCHERONI * z2))


def deflated_sharpe_ratio(
    sr: float,
    n_trials: int,
    sr_std: float,
    n_periods: int | None = None,
    skewness: float | None = None,
    kurtosis: float | None = None,
    psr_threshold: float | None = None,
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Deflated Sharpe Ratio 算子（E-1 核心）。

    输入：
        sr:           回测夏普（单次回测的年化夏普；正/负/零均可）。
        n_trials:     试验次数 N（**必须来自台账**，经 resolve_n_trials 取；不自造）。
        sr_std:       试验夏普标准差 σ（≥0；试验间离散度）。
        n_periods:    样本期数 T（None → 按 T=1 保守，PSR 退化为阶跃，记注）。
        skewness:     收益偏度 γ₃（None → 用锁定默认 LOCKED_DSCR_CONFIG）。
        kurtosis:     收益绝对峰度 γ₄（None → 用锁定默认；正态=3）。
        psr_threshold: PSR 显著阈值（None → 用锁定默认 0.95）。
        config:       口径配置（None → 锁定值）；非锁定值 → raise DscrConfigDriftError。

    输出（dict）：
        sr / n_trials / sr_std / n_periods / skewness / kurtosis / psr_threshold  入参留痕
        e_max_sharpe   E[max SR]（多试验期望最大夏普）
        dscr           SR − E[max SR]（扣水后夏普，与 SR 同量纲）
        psr            校正后概率 PSR ∈ [0,1]
        significant    bool，psr ≥ psr_threshold
        is_admission_basis  恒 False（仅诊断，不构成准入依据；admission 归守门人）
        formula        公式标识（可复跑审计）
        config_fingerprint  本次所用口径指纹
        notes          附加说明（N=1 退化 / T 缺失 / σ 缺省等）

    ⚠️ 纪律：n_trials 须由调用方经 resolve_n_trials 从台账取得后传入（本函数不读台账，
       便于单测注入）；公式/阈值锁定，偏离即 raise（R5）。显著判定仅诊断，不放行 admission。
    """
    ensure_config_locked(config)
    cfg = dict(LOCKED_DSCR_CONFIG if config is None else config)
    if skewness is None:
        skewness = cfg["default_skewness"]
    if kurtosis is None:
        kurtosis = cfg["default_kurtosis"]
    if psr_threshold is None:
        psr_threshold = cfg["psr_threshold"]

    if n_trials < 1:
        raise ValueError(f"试验次数 N={n_trials} < 1，非法（N 须 ≥1）。")
    if sr_std < 0:
        raise ValueError(f"试验夏普标准差 σ={sr_std} < 0，非法。")

    notes: list[str] = []
    e_max = expected_max_sharpe(n_trials, sr_std)
    dscr = sr - e_max

    if n_periods is None:
        n_periods = 1
        notes.append("n_periods 未提供，按 T=1 保守计算（PSR 无显著性惩罚，退化为阶跃）")

    if n_periods < 2:
        psr = 1.0 if dscr > 0 else 0.0
        notes.append(f"T={n_periods}<2，PSR 退化为阶跃判定（dscr>0 → 1，否则 0）")
    else:
        from scipy.stats import norm
        denom_sq = 1.0 - skewness * sr + (kurtosis - 1.0) / 4.0 * sr * sr
        if denom_sq <= 0:
            raise ValueError(
                f"PSR 分母 1 − γ₃·SR + (γ₄−1)/4·SR² = {denom_sq:.6g} ≤ 0，输入非法"
                "（偏度/峰度/夏普组合导致方差非正）。")
        z = (sr - e_max) * math.sqrt(n_periods - 1) / math.sqrt(denom_sq)
        psr = float(norm.cdf(z))

    significant = bool(psr >= psr_threshold)

    return {
        "sr": float(sr),
        "n_trials": int(n_trials),
        "sr_std": float(sr_std),
        "n_periods": int(n_periods),
        "skewness": float(skewness),
        "kurtosis": float(kurtosis),
        "psr_threshold": float(psr_threshold),
        "e_max_sharpe": float(e_max),
        "dscr": float(dscr),
        "psr": psr,
        "significant": significant,
        "is_admission_basis": False,  # 仅诊断，不构成准入依据（admission 归守门人）
        "formula": "Bailey & López de Prado (2014) Deflated Sharpe Ratio",
        "config_fingerprint": config_fingerprint(cfg),
        "notes": "; ".join(notes),
    }


# ---------------------------------------------------------------------------
# E-2：接入验证引擎（附加诊断，不替代六门槛 / IC-ICIR 主路径）
# ---------------------------------------------------------------------------

def annotate_admission_with_dscr(
    validation_result: Mapping[str, Any],
    n_trials: int,
    sr_std: float,
    n_periods: int | None = None,
    *,
    sharpe_key: str = "sharpe",
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """把 DSCR 作为**附加诊断**挂到六门槛验证结果上（E-2）。

    - 不修改、不替代既有六门槛字段（ic/icir/t_value/passed/...）；只**新增**一个
      `dscr` 子 dict。
    - 若结果里无回测夏普（`sharpe_key` 缺失或 None），不强行造数：`dscr` 记
      `{"status": "no_sharpe", ...}`，不产显著判定（缺输入不冒充判定）。
    - 显著判定 `significant` 仅供守门人参考，`is_admission_basis=False`，不构成放行。

    参数：
        validation_result: 六门槛/截面验证结果 dict（含回测夏普于 sharpe_key）。
        n_trials:          试验次数 N（调用方经 resolve_n_trials 从台账取）。
        sr_std:            试验夏普标准差 σ。
        n_periods:         样本期数 T（None → 从结果 n_samples / cross_section_periods 读）。
        sharpe_key:        结果中回测夏普的键名（默认 "sharpe"）。
        config:            口径配置（None → 锁定值）。

    返回：原结果的**浅拷贝 + dscr 子 dict**（不改动入参对象）。
    """
    ensure_config_locked(config)
    out = dict(validation_result)
    sr = validation_result.get(sharpe_key)
    if sr is None:
        out["dscr"] = {
            "status": "no_sharpe",
            "note": f"结果无回测夏普（键 {sharpe_key!r}）；DSCR 缺输入不冒充判定",
            "is_admission_basis": False,
        }
        return out

    if n_periods is None:
        n_periods = (validation_result.get("n_periods")
                     or validation_result.get("n_samples")
                     or validation_result.get("cross_section_periods"))

    dscr = deflated_sharpe_ratio(
        sr=float(sr),
        n_trials=n_trials,
        sr_std=sr_std,
        n_periods=int(n_periods) if n_periods is not None else None,
        config=config,
    )
    dscr["status"] = "computed"
    out["dscr"] = dscr
    return out


def deflated_sharpe_from_backtest(
    backtest_result: Mapping[str, Any],
    ledger_path: str | None = None,
    sr_std: float | None = None,
    n_periods: int | None = None,
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """从回测结果 + 试验次数台账 一次性算 DSCR（接入便捷入口，内部强制走台账取 N）。

    N 来源：内部调 `resolve_n_trials` 从台账取，**不自造**；台账缺 N → raise
    `TrialCountNotRegistered`。σ / T 缺省时用锁定缺省并记注（仅诊断）。
    """
    ensure_config_locked(config)
    cfg = dict(LOCKED_DSCR_CONFIG if config is None else config)
    if "sharpe" not in backtest_result:
        raise KeyError("backtest_result 缺少 'sharpe' 键，无法算 DSCR。")

    n_trials = resolve_n_trials(ledger_path)  # R6：N 只从台账

    if sr_std is None:
        sr_std = (backtest_result.get("sharpe_std")
                  or backtest_result.get("sr_std")
                  or backtest_result.get("std"))
        if sr_std is None:
            sr_std = cfg["default_sr_std_fallback"]  # 缺省仅诊断，须留痕

    if n_periods is None:
        n_periods = (backtest_result.get("n_periods")
                     or backtest_result.get("n_trades")
                     or backtest_result.get("n_observations"))

    out = deflated_sharpe_ratio(
        sr=float(backtest_result["sharpe"]),
        n_trials=n_trials,
        sr_std=float(sr_std),
        n_periods=int(n_periods) if n_periods is not None else None,
        config=config,
    )
    out["backtest_strategy"] = backtest_result.get("strategy", "")
    out["backtest_source"] = backtest_result.get("source", "")
    out["sr_std_used"] = float(sr_std)
    return out


# ---------------------------------------------------------------------------
# 只读 / 无写路径自证（对齐 SL-DEV-053 的 scan_source_for_auto_write）
# ---------------------------------------------------------------------------

def scan_source_for_auto_write(source_text: str | None = None) -> dict[str, Any]:
    """扫描本模块源码，确认无自动写库/放行路径（只读 + 仅诊断自证）。

    返回 dict：
        source / db_write_paths / has_auto_write_path / has_admission_judgement /
        is_readonly_diagnostic
    """
    if source_text is None:
        with open(os.path.abspath(__file__), encoding="utf-8") as f:
            source_text = f.read()
    tree = ast.parse(source_text)
    db_writes: list[dict[str, Any]] = []
    admission_funcs: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in _ADMISSION_DECISION_FUNCS:
                admission_funcs.append(node.name)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in _FORBIDDEN_CALL_NAMES:
                db_writes.append({"func": node.func.attr, "line": node.lineno})
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for pat in _SQL_WRITE_PATTERNS:
                if pat.search(node.value):
                    db_writes.append({"func": f"sql:{pat.pattern[:24]}", "line": node.lineno})
                    break
    has_admission_judgement = bool(admission_funcs)
    return {
        "source": os.path.abspath(__file__),
        "db_write_paths": db_writes,
        "admission_judgement_funcs": admission_funcs,
        "has_auto_write_path": bool(db_writes),
        "has_admission_judgement": has_admission_judgement,
        "is_readonly_diagnostic": not db_writes and not has_admission_judgement,
    }

# =============================================================================
# SL-1（SL-AR-042 §四）：m = m_cum + m_batch，α_Bonf = 0.05 / m
# m_cum 唯一来源 = data/trials_ledger.json 的 r6_ledger.trial_cells（现行 170）。
# 缺账本 / 未预注册 / 超预注册冻结格数 → fail-closed。
# =============================================================================

def resolve_m_total(m_batch: int | None = None, *, ledger_path: str | None = None,
                    frozen_m_batch: int | None = None) -> dict:
    """解析 SL-1 多重检验校正的 m 与 α_Bonf（只读台账，不自造）。

    - m_cum：`resolve_n_trials` 读 r6_ledger.trial_cells（缺账本 → TrialCountNotRegistered）
    - m_batch 必须已预注册且不超过冻结格数（未预注册/超格数 → ValueError，fail-closed）
    - 返回 {m_cum, m_batch, frozen_m_batch, m, alpha, alpha_bonf}
    """
    if m_batch is None:
        raise ValueError("m_batch 未预注册（冻结格数缺失）→ 拒绝起跑。")
    if frozen_m_batch is None:
        raise ValueError("未提供预注册冻结格数 frozen_m_batch → 拒绝起跑。")
    mb = int(m_batch)
    fb = int(frozen_m_batch)
    if mb < 1:
        raise ValueError(f"m_batch={mb} < 1，非法。")
    if mb > fb:
        raise ValueError(f"m_batch={mb} 超过预注册冻结格数 {fb} → 拒绝起跑（R3）。")
    m_cum = int(resolve_n_trials(ledger_path))
    m = m_cum + mb
    return {
        "m_cum": m_cum,
        "m_batch": mb,
        "frozen_m_batch": fb,
        "m": m,
        "alpha": 0.05,
        "alpha_bonf": 0.05 / m,
    }
