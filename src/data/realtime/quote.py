"""行情数据结构与 source 标记（DS-AR-005 §1.1 / §1.2）。

source 三/四值：realtime / realtime_degraded / post_close（不新增第四值 beyond contract）。
L1 报价 + L3 五档盘口 + 时间戳（TR-001 首批）。

DS-DE-136（承接 DS-AR-059 追加项A：L3 盘口定五档）：StockQuote 由一档（bid1/ask1）
补齐至五档（bid1~5/ask1~5），对齐业界免费五档能力。R7 只增不改——新增 16 个五档字段，
不删 bid1/ask1 原字段、不改既有字段语义、不改 QuoteSource 枚举与 source 标记口径。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class QuoteSource(str, Enum):
    """source 标记枚举（DS-AR-005 §1.1 / §2.2）。"""
    REALTIME = "realtime"
    REALTIME_DEGRADED = "realtime_degraded"
    POST_CLOSE = "post_close"

    @classmethod
    def is_realtime_family(cls, value: str) -> bool:
        return value in (cls.REALTIME.value, cls.REALTIME_DEGRADED.value)


@dataclass
class StockQuote:
    """通用行情记录（L1 + L3 五档盘口 + 时间戳）。

    五档档序约定（DS-DE-136）：
      bid1~5：买一~买五，价格递减（bid1 >= bid2 >= ... >= bid5）
      ask1~5：卖一~卖五，价格递增（ask1 <= ask2 <= ... <= ask5）
      且 bid1 <= ask1。
    档位缺失（该源不提供/解析失败）→ 该档 price 填 0.0、volume 填 0（R1 不臆测补全），
    由调用方据 source 标记判断深度是否降级（N-5 显式告知，不静默）。
    """
    code: str
    name: str = ""
    price: float = 0.0
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    prev_close: float = 0.0
    volume: int = 0
    amount: float = 0.0
    bid1_price: float = 0.0
    bid1_volume: int = 0
    ask1_price: float = 0.0
    ask1_volume: int = 0
    # --- DS-DE-136 五档扩展（bid2~5 / ask2~5，R7 只增不改）---
    bid2_price: float = 0.0
    bid2_volume: int = 0
    bid3_price: float = 0.0
    bid3_volume: int = 0
    bid4_price: float = 0.0
    bid4_volume: int = 0
    bid5_price: float = 0.0
    bid5_volume: int = 0
    ask2_price: float = 0.0
    ask2_volume: int = 0
    ask3_price: float = 0.0
    ask3_volume: int = 0
    ask4_price: float = 0.0
    ask4_volume: int = 0
    ask5_price: float = 0.0
    ask5_volume: int = 0
    timestamp: str = ""
    source: str = QuoteSource.REALTIME.value

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "price": self.price,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "prev_close": self.prev_close,
            "volume": self.volume,
            "amount": self.amount,
            "bid1_price": self.bid1_price,
            "bid1_volume": self.bid1_volume,
            "ask1_price": self.ask1_price,
            "ask1_volume": self.ask1_volume,
            # DS-DE-136 五档扩展输出
            "bid2_price": self.bid2_price,
            "bid2_volume": self.bid2_volume,
            "bid3_price": self.bid3_price,
            "bid3_volume": self.bid3_volume,
            "bid4_price": self.bid4_price,
            "bid4_volume": self.bid4_volume,
            "bid5_price": self.bid5_price,
            "bid5_volume": self.bid5_volume,
            "ask2_price": self.ask2_price,
            "ask2_volume": self.ask2_volume,
            "ask3_price": self.ask3_price,
            "ask3_volume": self.ask3_volume,
            "ask4_price": self.ask4_price,
            "ask4_volume": self.ask4_volume,
            "ask5_price": self.ask5_price,
            "ask5_volume": self.ask5_volume,
            "timestamp": self.timestamp,
            "source": self.source,
        }
