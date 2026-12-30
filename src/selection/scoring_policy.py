"""S3 评分策略 · 因子元数据与有效评分集合（SL-DEV-066 · SL-AR-043 口径契约）。

唯一职责：
  * 盘清 ``src/factors/pipeline.py`` → ``src/indicators/`` 的 23 项既有输出的元数据
    （来源 / 方向 / 可用时点 / 水平量 / 重复组 / 判定；历史 IC·RankIC 见证据 E1）。
  * 定义「有效评分集合」：价格与规模水平量退出评分、重复组不叠权。
  * 方向：本单**不新增翻转**。依 SL-AR-042 §一，翻转须同时满足「同号负向 +
    经济学可反向解释 + 整体乘 −1 重算 + 计入试验格」；本单 §五 禁止消耗试验格，
    故 23 项一律保留因子既有方向（+1），不做 ×−1。

边界（派单 §五）：不改指标定义、不改权重体系、不改信号阈值、不新增指标、不写库。
本模块只做「哪些因子进入评分」的静态判定，不计算因子值、不读库、不发起网络请求。

23 项来源计数：technical 14 + flow 5 + fundamental 1（dollar_volume_proxy）
+ sentiment 3 = 23（fundamental 财务字段 SG-002 pending_fundamental_data，
库内无值，故不计入；见 src/indicators/fundamental.py）。
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# 23 项因子元数据
# ---------------------------------------------------------------------------
# source   : 来源模块（technical / flow / fundamental / sentiment）
# level    : "price"（价格水平量）/ "scale"（规模水平量）/ None（非水平量）
# dup_group: 重复组名（同组公式等价、数值恒等）或 None
# direction: 评分方向。本单不翻转，恒为 +1（保留因子既有方向）。
# disposition:
#   "exclude_level" 水平量退出评分（价格/规模水平量，无截面信号意义）
#   "exclude_dup"   重复组内被剔项（与主项公式等价，不叠权）
#   "keep"          保留进入评分
#
# 重复组判定依据（E2 实测，factor_validation_results 同口径 IC/RankIC 完全相等）：
#   MA20_BOLLMID   : boll_mid 即 20 日均线，与 ma_20 公式等价（boll_mid = MA(close,20)）
#   VOLRATIO_TURNOVER: vol_ratio = volume/volume_ma20 与 turnover_anomaly = volume/volume_ma20 同式
FACTOR_META: dict[str, dict] = {
    # ---- technical.compute_all（14 项）----
    "ma_5":         {"source": "technical", "level": "price", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "ma_10":        {"source": "technical", "level": "price", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "ma_20":        {"source": "technical", "level": "price", "dup_group": "MA20_BOLLMID",
                     "direction": 1, "disposition": "exclude_level"},
    "ma_60":        {"source": "technical", "level": "price", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "ma_bias_20":   {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "macd_dif":     {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "macd_dea":     {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "macd_hist":    {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "rsi_14":       {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "boll_mid":     {"source": "technical", "level": "price", "dup_group": "MA20_BOLLMID",
                     "direction": 1, "disposition": "exclude_level"},
    "boll_upper":   {"source": "technical", "level": "price", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "boll_lower":   {"source": "technical", "level": "price", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "boll_width":   {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "boll_pctb":    {"source": "technical", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    # ---- flow.compute_all（5 项）----
    "amount_ma5":   {"source": "flow", "level": "scale", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "amount_ratio": {"source": "flow", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    "vol_ma5":      {"source": "flow", "level": "scale", "dup_group": None,
                     "direction": 1, "disposition": "exclude_level"},
    "vol_ratio":    {"source": "flow", "level": None, "dup_group": "VOLRATIO_TURNOVER",
                     "direction": 1, "disposition": "keep"},
    "flow_proxy":   {"source": "flow", "level": None, "dup_group": None,
                     "direction": 1, "disposition": "keep"},
    # ---- fundamental.compute_all（1 项；财务字段 pending，库内无值）----
    "dollar_volume_proxy": {"source": "fundamental", "level": "scale", "dup_group": None,
                            "direction": 1, "disposition": "exclude_level"},
    # ---- sentiment.compute_all（3 项）----
    "limit_up_flag":    {"source": "sentiment", "level": None, "dup_group": None,
                         "direction": 1, "disposition": "keep"},
    "turnover_anomaly": {"source": "sentiment", "level": None, "dup_group": "VOLRATIO_TURNOVER",
                         "direction": 1, "disposition": "exclude_dup"},
    "limit_streak":     {"source": "sentiment", "level": None, "dup_group": None,
                         "direction": 1, "disposition": "keep"},
}

# 重复组 → (主项, 被剔项)。主项保留、被剔项不叠权。
DUP_GROUPS: dict[str, tuple[str, str]] = {
    "MA20_BOLLMID": ("ma_20", "boll_mid"),
    "VOLRATIO_TURNOVER": ("vol_ratio", "turnover_anomaly"),
}

# 退出评分的因子（水平量 + 重复被剔项）
SCORING_EXCLUDE: frozenset[str] = frozenset(
    f for f, m in FACTOR_META.items() if m["disposition"] != "keep"
)

# 有效评分集合（声明顺序，剔除水平量与重复被剔项后保留的因子）
SCORING_FACTORS: tuple[str, ...] = tuple(
    f for f, m in FACTOR_META.items() if m["disposition"] == "keep"
)


def select_scoring_factors(available) -> list[str]:
    """从可用因子列中选出「有效评分集合」。

    仅保留 :data:`SCORING_FACTORS` 中声明、且在 ``available`` 里实际有值的因子，
    保持声明顺序。价格/规模水平量与重复被剔项在此被剔除（不参与评分、不叠权）。

    参数:
      available: 截面面板中实际有值的因子列名序列（如 ``z.columns``）。
    返回:
      有效评分因子名列表（可能为空；空集由调用方按「无有效项」处理，
      不得用零分/原全列/默认方向补齐）。
    """
    avail = set(available)
    return [f for f in SCORING_FACTORS if f in avail]


def is_level_factor(factor: str) -> bool:
    """因子是否为价格/规模水平量（退出评分）。"""
    m = FACTOR_META.get(factor)
    return bool(m and m["level"])


def is_duplicate_removed(factor: str) -> bool:
    """因子是否为重复组内被剔项（不叠权）。"""
    m = FACTOR_META.get(factor)
    return bool(m and m["disposition"] == "exclude_dup")


def factor_direction(factor: str) -> int:
    """因子评分方向。本单不翻转，恒为 +1（保留既有方向）。"""
    m = FACTOR_META.get(factor)
    return m["direction"] if m else 1
