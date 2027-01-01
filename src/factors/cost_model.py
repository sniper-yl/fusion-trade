"""SL-2 执行成本模型（SL-AR-042 三 3.2 + A5 确认，守门人参数表）。

口径（R11，参数值不可改）：
- 佣金万 2.5（2.5bp），每笔最低 5 元 → 临界 notional = 20,000 元
- 印花税 卖出单边 5bp
- 过户费 双边各 0.1bp
- 滑点 10/20bp 两档（单边，假设值）
- G5：net_ret = gross_ret - turnover * C_roundtrip_bps / 10000（货币净收益，禁用 IC 减费用）
"""
from __future__ import annotations

from dataclasses import dataclass

# 单边费率（bp）
COMMISSION_BPS = 2.5
MIN_COMMISSION_YUAN = 5.0
STAMP_BPS = 5.0            # 卖出单边
TRANSFER_BPS = 0.1         # 双边各 0.1bp
SLIP_BPS = (10, 20)        # 敏感度区间，单边
MIN_NOTIONAL = 20_000.0    # 佣金最低 5 元的临界 notional

# 往返总成本（换手 1.0、滑点 10bp/边）= 2*(2.5+0.1) + 2*10 + 5(卖出) = 30.2bp
ROUNDTRIP_BPS_SLIP10 = 2 * (COMMISSION_BPS + TRANSFER_BPS) + 2 * SLIP_BPS[0] + STAMP_BPS
ROUNDTRIP_BPS_SLIP20 = 2 * (COMMISSION_BPS + TRANSFER_BPS) + 2 * SLIP_BPS[1] + STAMP_BPS


@dataclass(frozen=True)
class CostModel:
    """单边/往返成本参数（不可变，R11）。"""

    commission_bps: float = COMMISSION_BPS
    stamp_bps: float = STAMP_BPS
    transfer_bps: float = TRANSFER_BPS
    slip_bps: int = 10
    min_notional: float = MIN_NOTIONAL

    @property
    def roundtrip_bps(self) -> float:
        """往返总成本（bp）：2*(commission+transfer) + 2*slip + stamp(卖出)。"""
        return 2 * (self.commission_bps + self.transfer_bps) + 2 * self.slip_bps + self.stamp_bps


def commission_cost(notional: float, commission_bps: float = COMMISSION_BPS,
                    min_notional: float = MIN_NOTIONAL,
                    min_yuan: float = MIN_COMMISSION_YUAN) -> float:
    """佣金（元）：max(notional * bps/10000, min_yuan)，临界 notional=20,000。"""
    return max(notional * commission_bps / 10_000.0, min_yuan)


def net_return(gross_ret: float, turnover: float, cost_bps: float) -> float:
    """G5 货币净收益：net = gross - turnover * C/10000（禁用 IC 减费用）。"""
    return gross_ret - turnover * cost_bps / 10_000.0


def roundtrip_cost_bps(slip_bps: int = 10, **kwargs) -> float:
    """往返成本（bp）。"""
    return CostModel(slip_bps=slip_bps, **kwargs).roundtrip_bps