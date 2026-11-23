"""生成 Alpha158 三模块（可重复执行，输出即源码）。

来源：`data/sl-dev009/alpha158_source.json`（由 qlib 0.9.7 的
`Alpha158DL.get_feature_config()` 导出，158 条，MIT 许可）。
本脚本只做"公式搬运 + 命名规范 + 注册元数据"，不含任何因子计算逻辑。

用法：
    python scripts/gen_alpha158.py
产物：
    src/factors/alpha158.py
    src/factors/alpha158_expressions.py
    src/factors/alpha158_registry.py
"""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "data", "sl-dev009", "alpha158_source.json")
OUT_DIR = os.path.join(ROOT, "src", "factors")

WINDOWS = (5, 10, 20, 30, 60)

# 基名 → (组别, 实现模板)。{c}/{o}/{h}/{l}/{v}/{w} 为占位符。
TEMPLATES = {
    # ---- K 线形态（9） ----
    "KMID": ("kbar", "(_c - _o) / _o"),
    "KLEN": ("kbar", "(_h - _l) / _o"),
    "KMID2": ("kbar", "(_c - _o) / (_h - _l + 1e-12)"),
    "KUP": ("kbar", "(_h - _gt(_o, _c)) / _o"),
    "KUP2": ("kbar", "(_h - _gt(_o, _c)) / (_h - _l + 1e-12)"),
    "KLOW": ("kbar", "(_lt(_o, _c) - _l) / _o"),
    "KLOW2": ("kbar", "(_lt(_o, _c) - _l) / (_h - _l + 1e-12)"),
    "KSFT": ("kbar", "(2 * _c - _h - _l) / _o"),
    "KSFT2": ("kbar", "(2 * _c - _h - _l) / (_h - _l + 1e-12)"),
    # ---- 价格位置（4） ----
    "OPEN": ("price", "_o / _c"),
    "HIGH": ("price", "_h / _c"),
    "LOW": ("price", "_l / _c"),
    "VWAP": ("price", "_vwap / _c"),
    # ---- 滚动统计（29 个指标 × 5 窗口） ----
    "ROC": ("rolling", "_ref(_c, {w}) / _c"),
    "MA": ("rolling", "_ts_mean(_c, {w}) / _c"),
    "STD": ("rolling", "_ts_std(_c, {w}) / _c"),
    "BETA": ("rolling", "_ts_slope(_c, {w}) / _c"),
    "RSQR": ("rolling", "_ts_rsquare(_c, {w})"),
    "RESI": ("rolling", "_ts_resi(_c, {w}) / _c"),
    "MAX": ("rolling", "_ts_max(_h, {w}) / _c"),
    "MIN": ("rolling", "_ts_min(_l, {w}) / _c"),
    "QTLU": ("rolling", "_ts_quantile(_c, {w}, 0.8) / _c"),
    "QTLD": ("rolling", "_ts_quantile(_c, {w}, 0.2) / _c"),
    "RANK": ("rolling", "_ts_rank(_c, {w})"),
    "RSV": ("rolling", "(_c - _ts_min(_l, {w})) / (_ts_max(_h, {w}) - _ts_min(_l, {w}) + 1e-12)"),
    "IMAX": ("rolling", "_ts_idxmax(_h, {w}) / {w}"),
    "IMIN": ("rolling", "_ts_idxmin(_l, {w}) / {w}"),
    "IMXD": ("rolling", "(_ts_idxmax(_h, {w}) - _ts_idxmin(_l, {w})) / {w}"),
    "CORR": ("rolling", "_ts_corr(_c, _log(_v + 1), {w})"),
    "CORD": ("rolling",
             "_ts_corr(_c / _ref(_c, 1), _log(_v / _ref(_v, 1) + 1), {w})"),
    "CNTP": ("rolling", "_ts_mean((_c > _ref(_c, 1)).astype(float), {w})"),
    "CNTN": ("rolling", "_ts_mean((_c < _ref(_c, 1)).astype(float), {w})"),
    "CNTD": ("rolling",
             "_ts_mean((_c > _ref(_c, 1)).astype(float), {w})"
             " - _ts_mean((_c < _ref(_c, 1)).astype(float), {w})"),
    "SUMP": ("rolling",
             "_ts_sum(_greater(_c - _ref(_c, 1), 0), {w})"
             " / (_ts_sum((_c - _ref(_c, 1)).abs(), {w}) + 1e-12)"),
    "SUMN": ("rolling",
             "_ts_sum(_greater(_ref(_c, 1) - _c, 0), {w})"
             " / (_ts_sum((_c - _ref(_c, 1)).abs(), {w}) + 1e-12)"),
    "SUMD": ("rolling",
             "(_ts_sum(_greater(_c - _ref(_c, 1), 0), {w})"
             " - _ts_sum(_greater(_ref(_c, 1) - _c, 0), {w}))"
             " / (_ts_sum((_c - _ref(_c, 1)).abs(), {w}) + 1e-12)"),
    "VMA": ("rolling", "_ts_mean(_v, {w}) / (_v + 1e-12)"),
    "VSTD": ("rolling", "_ts_std(_v, {w}) / (_v + 1e-12)"),
    "WVMA": ("rolling",
             "_ts_std((_c / _ref(_c, 1) - 1).abs() * _v, {w})"
             " / (_ts_mean((_c / _ref(_c, 1) - 1).abs() * _v, {w}) + 1e-12)"),
    "VSUMP": ("rolling",
              "_ts_sum(_greater(_v - _ref(_v, 1), 0), {w})"
              " / (_ts_sum((_v - _ref(_v, 1)).abs(), {w}) + 1e-12)"),
    "VSUMN": ("rolling",
              "_ts_sum(_greater(_ref(_v, 1) - _v, 0), {w})"
              " / (_ts_sum((_v - _ref(_v, 1)).abs(), {w}) + 1e-12)"),
    "VSUMD": ("rolling",
              "(_ts_sum(_greater(_v - _ref(_v, 1), 0), {w})"
              " - _ts_sum(_greater(_ref(_v, 1) - _v, 0), {w}))"
              " / (_ts_sum((_v - _ref(_v, 1)).abs(), {w}) + 1e-12)"),
}

VOLUME_BASES = {"CORR", "CORD", "VMA", "VSTD", "WVMA", "VSUMP", "VSUMN", "VSUMD"}

HEADER = '''"""Alpha158 因子（158 个，Qlib 公式移植，MIT）。

来源
----
公式取自 `qlib.contrib.data.loader.Alpha158DL.get_feature_config()`（pyqlib 0.9.7，
MIT 许可），逐条原文见 `alpha158_expressions.py`。本项目**不依赖 pyqlib**，
不引入 qrun / MLflow；本模块是纯 pandas 实现。

算子口径（与 Qlib 对齐，详见 docs/alpha158_migration.md）
--------------------------------------------------------
* 滚动窗口统一 `min_periods=1`：Qlib 的 `Rolling` 即如此（`rolling(N, min_periods=1)`），
  因此窗口未满时也有值，早于窗口的历史不可得时才是 NaN；
* `Std` 用样本标准差（ddof=1），与 pandas `rolling().std()` 一致；
* `Rank` 用 `rolling(w).rank(pct=True)`（末值在窗口内的百分位，平均秩处理并列）；
* `IdxMax/IdxMin` 返回窗口内 1-based 位置（Qlib 的 `argmax()+1`）；
* `Slope/Rsquare/Resi` 为窗口内对 [0,1,…,n-1] 的 OLS；样本 <2 时 NaN；
* `Ref($close, n)` 结尾 `shift(n)`，n>0 为过去、n<0 为未来（label 用未来）。

命名规范：`alpha158_<组别>_<窗口>_<指标>`；无窗口的 K 线/价格类用 0。
"""
'''

OPS = '''
WINDOWS = (5, 10, 20, 30, 60)


def _s(df, col):
    if col not in df.columns:
        raise KeyError(f"Alpha158 需要字段 {col!r}，实际列：{list(df.columns)[:12]}")
    return pd.Series(df[col].to_numpy(dtype=float), index=df.index)


def _ref(s, n):
    return s.shift(n)


def _ts_mean(s, w):
    return s.rolling(w, min_periods=1).mean()


def _ts_sum(s, w):
    return s.rolling(w, min_periods=1).sum()


def _ts_std(s, w):
    # ddof=1，与 Qlib Rolling("std") 一致
    return s.rolling(w, min_periods=1).std()


def _ts_max(s, w):
    return s.rolling(w, min_periods=1).max()


def _ts_min(s, w):
    return s.rolling(w, min_periods=1).min()


def _ts_quantile(s, w, q):
    return s.rolling(w, min_periods=1).quantile(q)


def _ts_rank(s, w):
    return s.rolling(w, min_periods=1).rank(pct=True)


def _ts_corr(a, b, w):
    return a.rolling(w, min_periods=1).corr(b)


def _slope_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    if den <= 0:
        return np.nan
    return float(((x - xm) * (y - y.mean())).sum() / den)


def _rsquare_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    ss_tot = ((y - y.mean()) ** 2).sum()
    if den <= 0 or ss_tot <= 0:
        return np.nan
    slope = ((x - xm) * (y - y.mean())).sum() / den
    pred = y.mean() + slope * (x - xm)
    ss_res = ((y - pred) ** 2).sum()
    return float(1.0 - ss_res / ss_tot)


def _resi_win(y):
    y = y[~np.isnan(y)]
    if y.size < 2:
        return np.nan
    x = np.arange(y.size, dtype=float)
    xm = x.mean()
    den = ((x - xm) ** 2).sum()
    if den <= 0:
        return np.nan
    slope = ((x - xm) * (y - y.mean())).sum() / den
    pred = y.mean() + slope * (x - xm)
    return float(y[-1] - pred[-1])


def _ts_slope(s, w):
    return s.rolling(w, min_periods=1).apply(_slope_win, raw=True)


def _ts_rsquare(s, w):
    return s.rolling(w, min_periods=1).apply(_rsquare_win, raw=True)


def _ts_resi(s, w):
    return s.rolling(w, min_periods=1).apply(_resi_win, raw=True)


def _ts_idxmax(s, w):
    return s.rolling(w, min_periods=1).apply(
        lambda y: float(np.nanargmax(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _ts_idxmin(s, w):
    return s.rolling(w, min_periods=1).apply(
        lambda y: float(np.nanargmin(y) + 1) if np.isfinite(y).any() else np.nan, raw=True)


def _greater(a, b):
    return np.maximum(a, b)


# 模板里简称用 _gt/_lt（Greater/Less 的等价写法）
_gt = _greater


def _lt(a, b):
    return np.minimum(a, b)


def _log(a):
    return np.log(a)
'''

FOOTER = '''

def compute_all(df):
    """一次算完 158 个因子，返回 {factor_id: Series}（键与 alpha158_expressions 一致）。"""
    return {name: fn(df) for name, fn in FACTOR_FUNCS.items()}


def compute_one(name, df):
    """按名取单个因子（供注册表/研究脚本按需调用）。"""
    if name not in FACTOR_FUNCS:
        raise KeyError(f"未知 Alpha158 因子：{name}")
    return FACTOR_FUNCS[name](df)


LABEL_EXPRESSION = "Ref($close, -2)/Ref($close, -1) - 1"


def alpha158_label(df):
    """Alpha158 label【照搬】：close[t+2]/close[t+1]-1。

    语义：T+1 收盘成交、T+2 结算（与现有 5 日前瞻口径不同，仅并行对照，不改用）。
    """
    c = _s(df, "close")
    return c.shift(-2) / c.shift(-1) - 1.0
'''


def _factor_id(group, window, base):
    return f"alpha158_{group}_{window}_{base.lower()}"


def build_items():
    src = json.load(open(SOURCE, encoding="utf-8"))
    items = []
    kbar_names = {"KMID", "KLEN", "KMID2", "KUP", "KUP2", "KLOW", "KLOW2",
                  "KSFT", "KSFT2"}
    price_names = {"OPEN", "HIGH", "LOW", "VWAP"}
    for it in src["items"]:
        name, expr = it["name"], it["expression"]
        # 注意：KMID2/KUP2/KLOW2/KSFT2 的尾号是名字的一部分，不是窗口
        if name in kbar_names or name in price_names:
            base, window = name, 0
        else:
            m = re.match(r"^([A-Z]+?)(\d+)?$", name)
            if m is None:
                raise SystemExit(f"无法解析 Alpha158 名称：{name}")
            base = m.group(1)
            window = int(m.group(2)) if m.group(2) else 0
        if base not in TEMPLATES:
            raise SystemExit(f"未覆盖的 Alpha158 基名：{name} -> {base}")
        group, tmpl = TEMPLATES[base]
        if group == "rolling" and window not in WINDOWS:
            raise SystemExit(f"未知窗口：{name}")
        body = tmpl.format(w=window)
        fields = sorted({f for f in re.findall(r"\$([a-z_]+)", expr)})
        items.append({
            "name": name, "factor_id": _factor_id(group, window, base),
            "group": group, "window": window, "base": base,
            "expression": expr, "body": body, "fields": fields,
        })
    ids = [i["factor_id"] for i in items]
    assert len(ids) == len(set(ids)) == 158, (len(ids), len(set(ids)))
    return items


def gen_alpha158(items):
    lines = [HEADER, "\nimport numpy as np\nimport pandas as pd\n", OPS]
    lines.append("\n# ---------------------------------------------------------------------------\n"
                 "# K 线形态（9）\n"
                 "# ---------------------------------------------------------------------------\n")
    for it in [i for i in items if i["group"] == "kbar"]:
        lines.append(f'\ndef {it["factor_id"]}(df):\n'
                     f'    """{it["name"]}: {it["expression"]}"""\n'
                     f'    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),\n'
                     f'                       _s(df, "high"), _s(df, "low"))\n'
                     f'    return {it["body"]}\n')
    lines.append("\n# ---------------------------------------------------------------------------\n"
                 "# 价格位置（4）\n"
                 "# ---------------------------------------------------------------------------\n")
    for it in [i for i in items if i["group"] == "price"]:
        extra = '    _vwap = _s(df, "vwap")\n' if "vwap" in it["fields"] else ""
        lines.append(f'\ndef {it["factor_id"]}(df):\n'
                     f'    """{it["name"]}: {it["expression"]}"""\n'
                     f'    _c, _o, _h, _l = (_s(df, "close"), _s(df, "open"),\n'
                     f'                       _s(df, "high"), _s(df, "low"))\n'
                     f'{extra}    return {it["body"]}\n')
    for w in WINDOWS:
        lines.append(f"\n# ---------------------------------------------------------------------------\n"
                     f"# 滚动统计 · 窗口 {w}（29）\n"
                     f"# ---------------------------------------------------------------------------\n")
        for it in [i for i in items if i["group"] == "rolling" and i["window"] == w]:
            lines.append(f'\ndef {it["factor_id"]}(df):\n'
                         f'    """{it["name"]}: {it["expression"]}"""\n'
                         f'    _c, _v = _s(df, "close"), _s(df, "volume")\n'
                         f'    _h, _l = _s(df, "high"), _s(df, "low")\n'
                         f'    return {it["body"]}\n')
    lines.append("\nFACTOR_FUNCS = {\n")
    for it in items:
        lines.append(f'    "{it["factor_id"]}": {it["factor_id"]},\n')
    lines.append("}\n\nALPHA158_COUNT = len(FACTOR_FUNCS)\n")
    lines.append(FOOTER)
    return "".join(lines)


def gen_expressions(items):
    out = ['"""Alpha158 表达式映射表（Qlib DSL → 本模块函数），158 条完整。\n\n'
           '本文件由 `scripts/gen_alpha158.py` 生成，勿手改。\n'
           '`EXPRESSIONS` 的值是 qlib 0.9.7 的原文表达式，用于口径审计；\n'
           '`FUNCTIONS` 是等价的本地实现函数名；`OPERATOR_MAP` 给出算子换算。\n"""\n\n']
    out.append("LABEL_EXPRESSION = 'Ref($close, -2)/Ref($close, -1) - 1'\n\n")
    out.append("EXPRESSIONS = {\n")
    for it in items:
        out.append(f'    "{it["factor_id"]}": {it["expression"]!r},\n')
    out.append("}\n\n")
    out.append("FUNCTIONS = {\n")
    for it in items:
        out.append(f'    "{it["factor_id"]}": "{it["factor_id"]}",\n')
    out.append("}\n\n")
    out.append('''EXPRESSION_TO_FACTOR = {v: k for k, v in EXPRESSIONS.items()}

OPERATOR_MAP = {
    "Ref($x, n)": "x.shift(n)（n>0 过去，n<0 未来）",
    "Mean($x, w)": "x.rolling(w, min_periods=1).mean()",
    "Sum($x, w)": "x.rolling(w, min_periods=1).sum()",
    "Std($x, w)": "x.rolling(w, min_periods=1).std()  # ddof=1",
    "Max($x, w)": "x.rolling(w, min_periods=1).max()",
    "Min($x, w)": "x.rolling(w, min_periods=1).min()",
    "Quantile($x, w, q)": "x.rolling(w, min_periods=1).quantile(q)",
    "Rank($x, w)": "x.rolling(w, min_periods=1).rank(pct=True)",
    "IdxMax($x, w)": "窗口内 argmax+1（1-based）",
    "IdxMin($x, w)": "窗口内 argmin+1（1-based）",
    "Slope($x, w)": "窗口内对 [0..n-1] 的 OLS 斜率",
    "Rsquare($x, w)": "窗口内 OLS 的 R²",
    "Resi($x, w)": "窗口内 OLS 末点残差",
    "Corr($x, $y, w)": "x.rolling(w, min_periods=1).corr(y)",
    "Greater(a, b)": "np.maximum(a, b)",
    "Less(a, b)": "np.minimum(a, b)",
    "Abs(x)": "x.abs()",
    "Log(x)": "np.log(x)",
}


def unmapped_check():
    """自检：158 条表达式的字段是否都能在本模块字段集中找到。"""
    allowed = {"open", "high", "low", "close", "volume", "vwap"}
    bad = {}
    for fid, expr in EXPRESSIONS.items():
        fields = set(re.findall(r"\\$([a-z_]+)", expr))
        extra = fields - allowed
        if extra:
            bad[fid] = sorted(extra)
    return bad
''')
    out.append("\nQLIB_NAME_TO_FACTOR = {\n")
    for it in items:
        out.append(f'    "{it["name"]}": "{it["factor_id"]}",\n')
    out.append("}\n")
    out.append("\nimport re  # noqa: E402  （unmapped_check 用）\n")
    return "".join(out)


def gen_registry(items):
    out = ['''"""Alpha158 批量注册（158 个）。

把 `alpha158.py` 的实现登记进 `FactorRegistry`：版本 1.0.0、状态 draft、
来源档位「照搬」（Qlib MIT 公式）、formula 为 qlib 原文表达式。

边界：只写注册表（`data/factor_registry/factor_registry.sqlite`），不写生产库。
"""
from __future__ import annotations

import json
import os

from .alpha158 import ALPHA158_COUNT, FACTOR_FUNCS
from .alpha158_expressions import EXPRESSIONS
from .registry import FactorExistsError, FactorMeta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CATALOG_PATH = os.path.join(ROOT, "config", "factor_catalog.json")

SOURCE_TIER = "照搬"
VERSION = "1.0.0"

# 组别 → 注册表 category
GROUP_CATEGORY = {"kbar": "price", "price": "price", "rolling": "technical"}
VOLUME_BASES = ("corr", "cord", "vma", "vstd", "wvma", "vsump", "vsumn", "vsumd")


def _split(factor_id):
    # alpha158_<group>_<window>_<base>
    parts = factor_id.split("_")
    return parts[1], int(parts[2]), "_".join(parts[3:])


def _category(factor_id):
    group, _w, base = _split(factor_id)
    if group == "rolling" and base in VOLUME_BASES:
        return "volume"
    return GROUP_CATEGORY[group]


def _fields(expr):
    import re
    return [f for f in ("open", "high", "low", "close", "volume", "vwap")
            if f"${f}" in expr]


def alpha158_metas(author="sl-dev-009"):
    """返回 158 条元数据（不写库）。"""
    metas = []
    for fid in sorted(FACTOR_FUNCS):
        group, window, base = _split(fid)
        expr = EXPRESSIONS[fid]
        metas.append(FactorMeta(
            fid,
            name=f"Alpha158 {base.upper()}{window if window else ''}",
            category=_category(fid),
            formula=expr,
            params={"window": window, "qlib_group": group, "qlib_name": base.upper()},
            dependencies=_fields(expr),
            version=VERSION,
            status="draft",
            author=author,
            lineage={"parents": [], "changes": [],
                     "source": "qlib.contrib.data.loader.Alpha158DL (MIT)"},
            metrics={"source_tier": SOURCE_TIER},
        ))
    return metas


def register_alpha158(registry, *, author="sl-dev-009", actor="seed-alpha158",
                      skip_existing=True):
    """批量注册 158 个 Alpha158 因子。返回 (新增列表, 跳过列表)。"""
    added, skipped = [], []
    for meta in alpha158_metas(author=author):
        if registry.get(meta.factor_id) is not None:
            if not skip_existing:
                raise FactorExistsError(f"factor_id 已存在：{meta.factor_id}")
            skipped.append(meta.factor_id)
            continue
        registry.register(meta, actor=actor)
        added.append(meta.factor_id)
    return added, skipped


def verify_catalog_coverage(registry, catalog_path=CATALOG_PATH):
    """校验注册表覆盖 `config/factor_catalog.json` 的全部条目；缺项即失败。"""
    with open(catalog_path, encoding="utf-8") as fh:
        catalog = json.load(fh)
    want = {f["factor_id"] for f in catalog["factors"]}
    have = {m.factor_id for m in registry.list()}
    missing = sorted(want - have)
    extra = sorted(have - want)
    return {"catalog": len(want), "registry": len(have),
            "missing": missing, "extra": extra,
            "ok": not missing and not extra and ALPHA158_COUNT == 158}
''']
    return "".join(out)


def main():
    items = build_items()
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "alpha158.py"), "w", encoding="utf-8") as fh:
        fh.write(gen_alpha158(items))
    with open(os.path.join(OUT_DIR, "alpha158_expressions.py"), "w", encoding="utf-8") as fh:
        fh.write(gen_expressions(items))
    with open(os.path.join(OUT_DIR, "alpha158_registry.py"), "w", encoding="utf-8") as fh:
        fh.write(gen_registry(items))
    print(f"generated 158 factors -> {OUT_DIR}")
    for group in ("kbar", "price", "rolling"):
        n = len([i for i in items if i["group"] == group])
        print(f"  {group}: {n}")


if __name__ == "__main__":
    main()
