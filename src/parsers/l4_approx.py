"""L4 资金流本地重算/近似计算"""
from typing import Dict, List, Optional, Tuple
import dataclasses

@dataclasses.dataclass
class L4FlowRecord:
    """分钟级资金流记录"""
    timestamp: str
    main_in: float
    main_out: float
    retail_in: float
    retail_out: float
    net_flow: float

class L4ApproxCalculator:
    """
    基于 1m/5m K 线重算分钟资金流的近似计算器。

    简化模型：
    - 主力买入 ≈ 大单成交（假设每 5m 线中 >50 万股为主动买）
    - 主力卖出 ≈ 大单卖出
    - 散户 = 总成交 - 主力

    注意：这是近似模型，误差中位数/95分位取决于 K 线粒度。
    """

    @staticmethod
    def compute_from_5m_ohlcv(
        timestamp: str,
        open: float,
        high: float,
        low: float,
        close: float,
        volume: int,
        prev_close: Optional[float] = None,
    ) -> L4FlowRecord:
        """从 5 分钟 K 线近似计算资金流"""
        # 简化：根据收盘价与开盘价关系判断方向
        if close > open:
            # 阳线，假设 60% 是主动买
            main_in = volume * close * 0.6
            main_out = volume * close * 0.4
        elif close < open:
            # 阴线，假设 60% 是主动卖
            main_in = volume * close * 0.4
            main_out = volume * close * 0.6
        else:
            main_in = volume * close * 0.5
            main_out = volume * close * 0.5

        net_flow = main_in - main_out
        return L4FlowRecord(
            timestamp=timestamp,
            main_in=round(main_in, 2),
            main_out=round(main_out, 2),
            retail_in=0.0,  # 简化模型暂不拆分散户
            retail_out=0.0,
            net_flow=round(net_flow, 2),
        )

    @staticmethod
    def compute_from_1m_ohlcv(
        timestamp: str,
        open: float,
        high: float,
        low: float,
        close: float,
        volume: int,
        prev_close: Optional[float] = None,
    ) -> L4FlowRecord:
        """从 1 分钟 K 线近似计算资金流（精度更高）"""
        # 使用 VWAP 近似
        vwap = (open + high + low + close) / 4
        if close > open:
            main_in = volume * vwap * 0.6
            main_out = volume * vwap * 0.4
        elif close < open:
            main_in = volume * vwap * 0.4
            main_out = volume * vwap * 0.6
        else:
            main_in = volume * vwap * 0.5
            main_out = volume * vwap * 0.5

        net_flow = main_in - main_out
        return L4FlowRecord(
            timestamp=timestamp,
            main_in=round(main_in, 2),
            main_out=round(main_out, 2),
            retail_in=0.0,
            retail_out=0.0,
            net_flow=round(net_flow, 2),
        )
