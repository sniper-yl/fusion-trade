"""四步标准化 Pipeline（截面预处理，可配置 / 可插拔 / 可单测）。

四个步骤（顺序由配置决定，默认顺序即业界常规）：
  1. winsorize           去极值（MAD×k，默认 k=5，按派单字面不乘 1.4826）
  2. industry_neutralize 行业中性化（对行业哑变量回归取残差）
  3. mktcap_neutralize   市值中性化（对 log 流通市值回归取残差）
  4. zscore              标准化（ddof=0）

两种估计口径**不可混为一谈**，故同时支持、由配置显式选择：
  * **顺序残差化**（默认四步）：先扣行业、再扣市值，两步分别回归；
  * **联合残差化**（`industry_neutralize.params.joint_with_mktcap=true`）：
    行业哑变量 + log 市值放进**同一个**设计矩阵，一次回归取残差。
    这是 SL-DEV-007/008 研究脚本的口径，回放对拍必须用这一档才能逐值相等。

数据缺失的处置：**fail-closed（缺就拒绝）**
------------------------------------------------
与同日交付的 `load_guard` 保持同一规矩：缺失上下文（无行业映射、无市值）、
有效样本不足、设计矩阵秩亏、行业标签无区分度、截面标准差为 0 —— 一律抛
`PreprocessDataMissing`，**不返回原值、不静默降级**。

唯一的例外是**配置显式声明的 fallback**（`fallback[step]` 非空）：
  * `{"enabled": false}`            整步不执行（配置声明，非运行期降级）；
  * `{"enabled": true, "reason": …}` 运行期缺数据时允许保留上一步结果。
两种情况都会把 `fallback_used=True` / `is_admission_basis=False` 写进返回值的
**旁路标记**（`Series.attrs`），调用方必须显式检查才能拿去用；不读标记者
默认拿不到准入资格（`is_admission_basis()` 缺省返回 False）。

`diag` 只是诊断计数器，**不构成降级凭据**——这一点是 SL-DEV-009 修正重发的
核心要求（原实现只写 diag 就返回原值，下游看不出这期没做中性化）。

本模块纯计算：不读库、不读配置文件默认路径、不写任何存储。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_K = 5.0          # 派单 §3.2 / SL-DEV-007：±5×MAD
MIN_FIT_N = 3            # 回归最少有效样本（同 007）

# 返回值旁路标记键（放在 Series.attrs）
ATTR_NEUTRALIZED = "neutralized"
ATTR_FALLBACK_USED = "fallback_used"
ATTR_ADMISSION = "is_admission_basis"
ATTR_DEGRADED = "degraded_steps"
ATTR_MISSING = "missing_context"

DEFAULT_CONFIG = {
    "steps": [
        {"name": "winsorize", "params": {"method": "mad", "k": DEFAULT_K}},
        {"name": "industry_neutralize", "params": {}},
        {"name": "mktcap_neutralize", "params": {"log_mktcap": True}},
        {"name": "zscore", "params": {}},
    ],
    "fallback": {},
}

# 与 SL-DEV-007/008 的 preprocess(..., ind_neutral=True) 数值等价的配置
JOINT_NEUTRALIZE_CONFIG = {
    "steps": [
        {"name": "winsorize", "params": {"method": "mad", "k": DEFAULT_K}},
        {"name": "industry_neutralize", "params": {"joint_with_mktcap": True}},
        {"name": "mktcap_neutralize", "params": {"log_mktcap": True}},
        {"name": "zscore", "params": {}},
    ],
    "fallback": {},
}


class PipelineConfigError(ValueError):
    """配置不合法。"""


class PreprocessError(RuntimeError):
    """预处理失败基类。"""


class PreprocessDataMissing(PreprocessError):
    """缺数据 / 样本不足 / 矩阵秩亏 / 截面退化 —— 拒绝产出（fail-closed）。

    属性：step（步骤名）、reason（人话原因）、detail（补充信息，如缺失字段、
    有效样本数、受影响标的数），便于调用方定位是"哪一期、缺什么"。
    """

    def __init__(self, step, reason, *, detail=None):
        self.step = step
        self.reason = reason
        self.detail = dict(detail or {})
        msg = f"[{step}] {reason}"
        if self.detail:
            msg += "；" + "，".join(f"{k}={v}" for k, v in self.detail.items())
        super().__init__(msg)


class PreprocessNotAdmissible(PreprocessError):
    """结果带降级标记，不得进入准入流程。"""


def _as_float_series(x, index):
    if x is None:
        return None
    s = pd.Series(x, index=None) if not isinstance(x, pd.Series) else x
    return pd.to_numeric(s, errors="coerce").astype(float).reindex(index)


# ---------------------------------------------------------------------------
# 各步骤实现
# ---------------------------------------------------------------------------
def step_winsorize(v, ctx, params, diag):
    """去极值。

    MAD=0 时**不裁剪**：此时中位数±k×0 退化为中位数，按字面裁剪会把离散因子
    （如涨停标记：多数 0、少数 1）全部压成 0，摧毁信号。MAD=0 说明样本高度集中，
    正确处置是"无需去极值"（数学上的空操作），不是降级，故不抛错；
    但会在 attrs 里记 `degenerate_steps` 供审计。
    """
    method = params.get("method", "mad")
    if method != "mad":
        raise PipelineConfigError(f"winsorize 仅支持 method='mad'，收到 {method!r}")
    k = float(params.get("k", DEFAULT_K))
    finite = np.isfinite(v.to_numpy(float))
    if finite.sum() < MIN_FIT_N:
        raise PreprocessDataMissing(
            "winsorize", "有效样本不足，无法估计 MAD",
            detail={"finite": int(finite.sum()), "min_required": MIN_FIT_N})
    med = float(np.median(v.to_numpy(float)[finite]))
    mad = float(np.median(np.abs(v.to_numpy(float)[finite] - med)))
    if not np.isfinite(mad) or mad <= 0:
        diag["mad_zero_periods"] = diag.get("mad_zero_periods", 0) + 1
        diag.setdefault("degenerate_steps", set()).add("winsorize")
        return v
    lo, hi = med - k * mad, med + k * mad
    n_clip = int(((v < lo) | (v > hi)).sum())
    diag["winsor_clipped"] = diag.get("winsor_clipped", 0) + n_clip
    return v.clip(lo, hi)


def _ols_residual(v, mv, industry, *, use_mv, use_ind, diag, step):
    """对 [1, log(mv)?, 行业哑变量?] 做 OLS 取残差；口径与 SL-DEV-007 逐行一致。

    任何"做不了"的情形一律抛 PreprocessDataMissing（fail-closed）：
    无行业映射、行业无区分度、无市值、有效样本不足、设计矩阵秩亏。
    """
    cols = [np.ones(len(v))]
    ok = np.isfinite(v.to_numpy(float))
    lmv = None
    if use_mv:
        if mv is None:
            raise PreprocessDataMissing(step, "缺少市值（mv=None），无法做市值中性化",
                                        detail={"n": len(v)})
        lmv = np.log(pd.to_numeric(mv, errors="coerce").astype(float).to_numpy(float))
        ok = ok & np.isfinite(lmv) & (lmv > 0)
        cols.append(np.where(np.isfinite(lmv), lmv, 0.0))
    if use_ind:
        if industry is None:
            raise PreprocessDataMissing(step, "缺少行业映射（industry=None），无法做行业中性化",
                                        detail={"n": len(v)})
        ind = pd.Series(industry, index=v.index).astype(object)
        valid = ind.dropna()
        if len(valid) == 0:
            raise PreprocessDataMissing(
                step, "行业标签全为空，无法做行业中性化",
                detail={"n": len(v), "valid_industry": 0})
        dum = pd.get_dummies(valid, drop_first=True)
        if dum.shape[1] == 0:
            raise PreprocessDataMissing(
                step, "行业标签无区分度（仅一个类别），中性化退化为去均值",
                detail={"n": len(v), "valid_industry": len(valid),
                        "categories": int(valid.nunique())})
        D = dum.reindex(v.index, fill_value=0).to_numpy(dtype=float)
        diag["industry_dummies"] = int(D.shape[1])
        ok = ok & ind.notna().to_numpy()
        cols.append(D)

    X = np.column_stack(cols) if len(cols) > 1 else np.ones((len(v), 1))
    ok = ok & np.isfinite(X).all(axis=1)
    n_ok = int(ok.sum())
    if n_ok < MIN_FIT_N:
        raise PreprocessDataMissing(
            step, "有效样本不足，无法回归",
            detail={"valid": n_ok, "min_required": MIN_FIT_N, "n": len(v)})
    # 判秩前丢弃零方差列（业界标准：零方差列不携带任何信息，对残差无贡献）。
    # 截距列（第 0 列，全 1）是回归必须项，永不丢弃。被剔行的行业哑变量可能整列变 0，
    # 若不先丢弃会在 matrix_rank 上被误判为秩亏 → 整期失败；丢掉零信息列即可恢复满秩。
    # 这是"丢零信息列后可算"，不是降级，故在 diag 留痕（不静默）而非抛错。
    Xok = X[ok]
    var = Xok.var(axis=0)
    keep = (var > 0)
    keep[0] = True  # 截距列保护
    n_drop = int((~keep).sum())
    if n_drop > 0:
        diag["dropped_zero_var_cols"] = diag.get("dropped_zero_var_cols", 0) + n_drop
        Xok = Xok[:, keep]
    rank = int(np.linalg.matrix_rank(Xok))
    if rank < Xok.shape[1]:
        raise PreprocessDataMissing(
            step, "设计矩阵秩亏，回归不可识别",
            detail={"rank": rank, "n_cols": int(Xok.shape[1]),
                    "valid": n_ok, "dropped_zero_var_cols": n_drop})
    beta, *_ = np.linalg.lstsq(Xok, v.to_numpy(float)[ok], rcond=None)
    out = v.copy()
    out.iloc[np.where(ok)[0]] = v.to_numpy(float)[ok] - Xok @ beta
    diag["neutral_used"] = diag.get("neutral_used", 0) + n_ok
    return out


def step_industry_neutralize(v, ctx, params, diag):
    joint = bool(params.get("joint_with_mktcap", False))
    industry = ctx.get("industry")
    if joint:
        mv = _as_float_series(ctx.get("mv"), v.index)
        if mv is None:
            # 原实现此处静默降级为"仅行业"，等于偷换估计口径，必须拒绝
            raise PreprocessDataMissing(
                "industry_neutralize", "联合中性化需要市值，但 mv=None（不得退化为仅行业）",
                detail={"n": len(v)})
        diag["joint_neutralize"] = 1
        return _ols_residual(v, mv, industry, use_mv=True, use_ind=True,
                             diag=diag, step="industry_neutralize")
    return _ols_residual(v, None, industry, use_mv=False, use_ind=True,
                         diag=diag, step="industry_neutralize")


def step_mktcap_neutralize(v, ctx, params, diag):
    if diag.get("joint_neutralize"):
        diag["mktcap_skipped_joint_applied"] = diag.get("mktcap_skipped_joint_applied", 0) + 1
        return v
    mv = _as_float_series(ctx.get("mv"), v.index)
    if mv is None:
        raise PreprocessDataMissing("mktcap_neutralize", "缺少市值（mv=None）",
                                    detail={"n": len(v)})
    log_mv = bool(params.get("log_mktcap", True))
    if not log_mv:
        mv = np.exp(pd.to_numeric(mv, errors="coerce").astype(float))
    return _ols_residual(v, mv, None, use_mv=True, use_ind=False,
                         diag=diag, step="mktcap_neutralize")


def step_zscore(v, ctx, params, diag):
    ddof = int(params.get("ddof", 0))
    arr = v.to_numpy(float)
    mu, sd = float(np.nanmean(arr)), float(np.nanstd(arr, ddof=ddof))
    if not np.isfinite(sd) or sd <= 0:
        raise PreprocessDataMissing(
            "zscore", "截面标准差为 0（或全 NaN），标准化无定义",
            detail={"n": len(v), "finite": int(np.isfinite(arr).sum())})
    return (v - mu) / sd


STEPS = {
    "winsorize": step_winsorize,
    "industry_neutralize": step_industry_neutralize,
    "mktcap_neutralize": step_mktcap_neutralize,
    "zscore": step_zscore,
}


def available_steps():
    return tuple(STEPS)


# ---------------------------------------------------------------------------
# 旁路标记
# ---------------------------------------------------------------------------
def markers(series) -> dict:
    """读取旁路标记（缺省值按 fail-closed 口径：未标记＝不可准入）。"""
    a = getattr(series, "attrs", {}) or {}
    return {
        ATTR_NEUTRALIZED: bool(a.get(ATTR_NEUTRALIZED, False)),
        ATTR_FALLBACK_USED: bool(a.get(ATTR_FALLBACK_USED, False)),
        ATTR_ADMISSION: bool(a.get(ATTR_ADMISSION, False)),
        ATTR_DEGRADED: list(a.get(ATTR_DEGRADED, []) or []),
        ATTR_MISSING: dict(a.get(ATTR_MISSING, {}) or {}),
    }


def is_admission_basis(series) -> bool:
    """该结果能否作为准入依据。未标记的结果一律 False（不读标记就拿不到）。"""
    return markers(series)[ATTR_ADMISSION]


def assert_admission_basis(series):
    """准入前强制校验；带降级标记直接拒绝。返回 series 本身便于链式调用。"""
    m = markers(series)
    if not m[ATTR_ADMISSION]:
        raise PreprocessNotAdmissible(
            "预处理结果不可作为准入依据：" +
            (f"降级步骤={m[ATTR_DEGRADED]}" if m[ATTR_DEGRADED] else "缺少旁路标记"))
    return series


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
class StandardizePipeline:
    """配置驱动的截面标准化管线。无状态（每次 run 只依赖入参与配置）。"""

    def __init__(self, config=None):
        cfg = config if config is not None else DEFAULT_CONFIG
        self.config = self._normalize(cfg)

    @staticmethod
    def _normalize(cfg):
        if not isinstance(cfg, dict):
            raise PipelineConfigError("config 必须是 dict")
        steps = cfg.get("steps")
        if not isinstance(steps, list) or not steps:
            raise PipelineConfigError("config['steps'] 必须是非空 list")
        out_steps = []
        for i, s in enumerate(steps):
            if not isinstance(s, dict) or "name" not in s:
                raise PipelineConfigError(f"steps[{i}] 缺 name")
            name = s["name"]
            if name not in STEPS:
                raise PipelineConfigError(
                    f"未知步骤 {name!r}，可用：{sorted(STEPS)}")
            params = s.get("params", {})
            if params is None:
                params = {}
            if not isinstance(params, dict):
                raise PipelineConfigError(f"steps[{i}].params 必须是 dict")
            out_steps.append({"name": name, "params": dict(params)})
        fallback = cfg.get("fallback", {})
        if fallback is None:
            fallback = {}
        if not isinstance(fallback, dict):
            raise PipelineConfigError("config['fallback'] 必须是 dict")
        for k, v in fallback.items():
            if k not in STEPS:
                raise PipelineConfigError(f"fallback 指定了未知步骤 {k!r}")
            if not isinstance(v, dict):
                raise PipelineConfigError(f"fallback[{k}] 必须是 dict")
        return {"steps": out_steps, "fallback": dict(fallback)}

    @classmethod
    def from_dict(cls, cfg):
        return cls(cfg)

    def to_dict(self):
        return {"steps": [dict(s) for s in self.config["steps"]],
                "fallback": dict(self.config["fallback"])}

    def describe(self):
        return [s["name"] for s in self.config["steps"]]

    def run(self, factor, *, mv=None, industry=None, diag=None):
        """对单期截面因子做标准化。

        factor: pd.Series（索引为标的代码）
        mv: 当期流通市值（元），可选
        industry: 当期行业标签，可选
        diag: 可选 dict（原地累加诊断计数；传 defaultdict(int) 亦可）
        返回：变换后的 Series（索引与 factor 一致，缺失保持 NaN），
              旁路标记写在 `.attrs`（neutralized / fallback_used / is_admission_basis）。

        缺数据时抛 PreprocessDataMissing；仅当该步骤配置了非空 fallback 才放行，
        且放行结果一定带 fallback_used=True、is_admission_basis=False。
        """
        if not isinstance(factor, pd.Series):
            factor = pd.Series(factor)
        v = pd.to_numeric(factor, errors="coerce").astype(float).copy()
        d = diag if diag is not None else {}
        ctx = {"mv": mv, "industry": industry}

        degraded = []
        missing = {}
        neutralized = False

        for step in self.config["steps"]:
            name = step["name"]
            fb = self.config["fallback"].get(name)
            if fb is not None and fb.get("enabled", True) is False:
                # 配置声明整步不执行：属于显式降级，必须留标记
                d[f"{name}_disabled"] = 1
                d.setdefault("fallback_reasons", {})[name] = fb.get("reason", "")
                degraded.append(name)
                continue
            params = dict(step["params"])
            if fb:
                params.update(fb.get("params", {}))
            try:
                v = STEPS[name](v, ctx, params, d)
            except PreprocessDataMissing as exc:
                if fb is None:
                    raise
                # 显式 fallback：保留上一步结果，但必须打标记
                d[f"{name}_fallback"] = d.get(f"{name}_fallback", 0) + 1
                d.setdefault("fallback_reasons", {})[name] = fb.get(
                    "reason", "") or exc.reason
                missing[name] = exc.reason
                degraded.append(name)
                continue
            if name in ("industry_neutralize", "mktcap_neutralize"):
                neutralized = True

        v.attrs[ATTR_NEUTRALIZED] = bool(neutralized and not degraded)
        v.attrs[ATTR_FALLBACK_USED] = bool(degraded)
        v.attrs[ATTR_ADMISSION] = not degraded
        v.attrs[ATTR_DEGRADED] = list(degraded)
        v.attrs[ATTR_MISSING] = dict(missing)
        if d.get("degenerate_steps"):
            v.attrs["degenerate_steps"] = sorted(d["degenerate_steps"])
        return v


def preprocess(factor, mv=None, industry=None, *, joint_neutralize=True, diag=None):
    """便捷函数：按指定口径一次性预处理（默认联合中性化 = SL-DEV-007 口径）。

    缺行业/缺市值/秩亏 → 抛 PreprocessDataMissing（fail-closed），不返回原值。
    """
    cfg = JOINT_NEUTRALIZE_CONFIG if joint_neutralize else DEFAULT_CONFIG
    return StandardizePipeline(cfg).run(factor, mv=mv, industry=industry, diag=diag)
