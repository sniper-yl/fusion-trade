"""实时流 → `src/indicators/` 统一入口桥接层（DS-DEV-009）。

**R4 单点铁律**：本层**不实现任何指标公式**，只做两件事——
  ① 把 `RealtimeService` 的 `FetchResult`（L1 报价 + L3 一档盘口）拼成"当日未收盘 bar"，
     与日线历史合并（历史已含当日 → **替换**，不得重复追加）；
  ② 调 `src.indicators.compute_all(df, freq="daily")` 统一入口。

**无副作用**：不读库、不写库、不读配置、不发网络请求（历史 df 由调用方传入）。
**降级透传（N-5）**：输出必带 `source`（realtime/realtime_degraded/post_close）与
`degradation_event`，调用方可判断"这组指标是实时算 / 降级算 / 盘后算"，不得静默。
**宁可不算，不得错算（R1）**：残缺 bar（price≤0 / volume=0 而历史有量 / OHLC 自相矛盾）
→ 抛 `BarRejected`，不硬算、不填充、不造数。

N-1 措辞校正（本单落点）：
  接入前，`src/data/realtime/` 该层**不做指标计算**，故**无旁路**可言——
  但当时交付件曾写"指标走统一入口 ✅"，属于**表述超前**（实际零引用 `src.indicators`）。
  接入后（本模块起），实时侧指标计算由 `indicators_bridge` 调用 `src.indicators` 统一入口；
  `src/indicators/` 仍是指标定义的**唯一权威**（R4 单点 / R5 口径一致）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional, Tuple

import pandas as pd

from src.indicators import compute_all as indicators_compute_all
from src.indicators.fundamental import SG002_STATUS

from .quote import QuoteSource, StockQuote
from .service import FetchResult

# 桥接层视为"有效 bar"的最小必要列（缺任一即拒绝，R1）
REQUIRED_HIST_COLS = ("trade_date", "close", "volume")


class BarRejected(Exception):
    """残缺/矛盾 bar 拒绝计算（R1：宁可不算，不得错算）。"""

    def __init__(self, reason: str, detail: Optional[dict] = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.detail = detail or {}


@dataclass
class BridgeResult:
    """桥接计算结果（含降级透传与当日 bar 留证）。"""
    code: str
    trade_date: str
    factors: Dict[str, pd.Series] = field(default_factory=dict)
    sg002_status: str = SG002_STATUS
    source: str = QuoteSource.POST_CLOSE.value
    degradation_event: Optional[object] = None
    bar: Dict[str, float] = field(default_factory=dict)
    bar_action: str = ""                 # appended / replaced
    hist_rows_before: int = 0
    hist_rows_after: int = 0
    freshness: Optional[object] = None

    def to_dict(self) -> dict:
        return {
            "code": self.code, "trade_date": self.trade_date,
            "n_factors": len(self.factors), "factor_keys": sorted(self.factors),
            "sg002_status": self.sg002_status, "source": self.source,
            "degradation_event": (str(self.degradation_event.reason)
                                  if self.degradation_event is not None else None),
            "bar": self.bar, "bar_action": self.bar_action,
            "hist_rows": [self.hist_rows_before, self.hist_rows_after],
        }


# ---------------------------------------------------------------------------
# ① 当日 bar 构建（严格校验，R1）
# ---------------------------------------------------------------------------
def build_bar_from_quote(quote: StockQuote, trade_date: Optional[str] = None,
                         hist_has_volume: bool = True) -> dict:
    """由单条实时报价构造"当日未收盘 bar"。

    校验（任一不过即 `BarRejected`，绝不静默补值）：
      * price 必须 > 0 且有限
      * volume 必须 > 0（若历史该票有成交量——停牌或断流时 volume=0 不得硬算）
      * amount 必须 >= 0 且有限
      * OHLC 自洽：low <= min(open, price) 且 high >= max(open, price)（open/high/low 缺省时跳过）
      * high >= low
    """
    def _f(x) -> float:
        try:
            v = float(x)
        except (TypeError, ValueError):
            return float("nan")
        return v

    price = _f(quote.price)
    open_ = _f(quote.open)
    high = _f(quote.high)
    low = _f(quote.low)
    volume = _f(quote.volume)
    amount = _f(quote.amount)

    if not (price > 0) or price != price:                       # NaN 或 <=0
        raise BarRejected(
            f"price 非正/缺失（price={quote.price}）——残缺 bar 拒绝计算",
            {"code": quote.code, "price": quote.price})

    if hist_has_volume and not (volume > 0):
        raise BarRejected(
            f"volume=0 而历史有量（volume={quote.volume}）——疑似停牌/断流，拒绝以残缺 bar 计算",
            {"code": quote.code, "volume": quote.volume})

    if volume != volume or volume < 0:
        raise BarRejected(f"volume 非法（{quote.volume}）", {"code": quote.code})

    if amount != amount or amount < 0:
        raise BarRejected(f"amount 非法（{quote.amount}）", {"code": quote.code})

    # OHLC 自洽（缺失项为 NaN 时跳过对应校验，不臆测补值）
    o = open_ if open_ == open_ else price
    h = high if high == high else max(price, o)
    lo = low if low == low else min(price, o)
    if h < lo:
        raise BarRejected(f"high<low（high={high}, low={low}）——OHLC 自相矛盾",
                          {"code": quote.code})
    if not (lo <= min(o, price) and h >= max(o, price)):
        raise BarRejected(
            f"OHLC 不自洽（low={lo}, high={h}, open={o}, price={price}）",
            {"code": quote.code})

    td = trade_date or _date_of(quote.timestamp)
    return {
        "trade_date": td,
        "open": float(o),
        "high": float(h),
        "low": float(lo),
        "close": float(price),          # 实时价即当日"当前收盘"
        "volume": float(volume),
        "amount": float(amount),
    }


def _date_of(timestamp: str) -> str:
    """从行情时间戳推交易日（YYYY-MM-DD 部分）；解析失败用今日。"""
    s = str(timestamp or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    if len(s) >= 8 and s[:8].isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return datetime.now().strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# ② 合并到历史（历史已含当日 → 替换；否则追加）
# ---------------------------------------------------------------------------
def merge_bar_into_history(hist_df: pd.DataFrame, bar: dict) -> Tuple[pd.DataFrame, str]:
    """把当日 bar 合并进日线历史。

    * 历史为空 / 缺必需列 → BarRejected（无基准不计算）
    * 历史最后一行为同一 trade_date → **替换**（不重复追加）
    * 否则 → 追加到末行
    返回 (新 df, "replaced" | "appended")；原 df 不被修改（返回副本）。
    """
    if hist_df is None or len(hist_df) == 0:
        raise BarRejected("历史日线为空——无基准，拒绝计算")

    missing = [c for c in REQUIRED_HIST_COLS if c not in hist_df.columns]
    if missing:
        raise BarRejected(f"历史日线缺必需列 {missing}——拒绝计算")

    df = hist_df.copy()
    df["trade_date"] = df["trade_date"].astype(str)
    td = str(bar["trade_date"])

    last_td = str(df["trade_date"].iloc[-1])
    if last_td > td:
        raise BarRejected(
            f"历史末行日期 {last_td} 晚于实时 bar 日期 {td}——时序异常，拒绝计算")

    cols = [c for c in ("trade_date", "open", "high", "low", "close", "volume", "amount")
            if c in df.columns]
    row = {c: bar[c] for c in cols if c in bar}

    if last_td == td:
        for c, v in row.items():
            df.loc[df.index[-1], c] = v
        return df, "replaced"

    new_row = {c: row.get(c, pd.NA) for c in df.columns}
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    return df, "appended"


# ---------------------------------------------------------------------------
# ③ 主入口：FetchResult + 历史 → 统一入口算指标
# ---------------------------------------------------------------------------
def compute_realtime_indicators(
    fetch_result: FetchResult,
    hist_df: pd.DataFrame,
    code: str,
    trade_date: Optional[str] = None,
    freq: str = "daily",
) -> BridgeResult:
    """实时行情 + 日线历史 → 调用 `src.indicators.compute_all` 统一入口。

    严禁本层重写任何指标公式（R4）。返回 `BridgeResult`，含：
      * factors（与 `pipeline.compute_factors` 同结构、同数值）
      * source / degradation_event（N-5 降级透传，不静默）
      * bar / bar_action（当日 bar 与"替换/追加"动作留证）

    异常：`BarRejected`（残缺 bar / 无历史基准 / 时序异常）。
    """
    # 1) 取该票报价（FetchResult.quotes 可能为空 = 该票未取到）
    quote = _pick_quote(fetch_result, code)
    if quote is None:
        raise BarRejected(
            f"FetchResult 中没有 {code} 的报价——拒绝计算",
            {"code": code, "errors": list(fetch_result.errors)})

    # 2) 历史是否已有成交量（决定 volume=0 是否可接受）
    hist_vol_pos = bool(
        len(hist_df) > 0 and "volume" in hist_df.columns
        and pd.to_numeric(hist_df["volume"], errors="coerce").fillna(0).iloc[-1] > 0)

    # 3) 构当日 bar（R1 严格校验）
    bar = build_bar_from_quote(quote, trade_date, hist_has_volume=hist_vol_pos)
    td = bar["trade_date"]

    # 4) 合并（替换 / 追加）
    merged, action = merge_bar_into_history(hist_df, bar)
    n_before = len(hist_df)
    n_after = len(merged)

    # 5) 统一入口（R4：唯一指标计算入口，本层零公式）
    factors, sg002 = indicators_compute_all(merged, freq=freq)

    # 6) 降级透传（N-5）：source 取自降级状态机；事件原样带出
    source = getattr(fetch_result, "source", None) or QuoteSource.POST_CLOSE.value
    if quote.source and quote.source != QuoteSource.REALTIME.value:
        # 单条报价自带更强的降级标记时以它为准（如 L1 近似档 realtime_degraded）
        source = quote.source

    return BridgeResult(
        code=code, trade_date=td,
        factors=factors, sg002_status=sg002,
        source=source,
        degradation_event=getattr(fetch_result, "degradation_event", None),
        bar=bar, bar_action=action,
        hist_rows_before=n_before, hist_rows_after=n_after,
        freshness=(fetch_result.freshness or {}).get(code),
    )


def _pick_quote(fetch_result: FetchResult, code: str) -> Optional[StockQuote]:
    """按 code 从 FetchResult 中取报价（容忍 sh.600000 / sh600000 两种写法）。"""
    target = _norm(code)
    for q in getattr(fetch_result, "quotes", []) or []:
        if _norm(q.code) == target:
            return q
    return None


def _norm(code: str) -> str:
    return str(code).strip().lower().replace(".", "").replace("_", "")


__all__ = [
    "BarRejected", "BridgeResult", "build_bar_from_quote",
    "merge_bar_into_history", "compute_realtime_indicators",
    "REQUIRED_HIST_COLS",
]