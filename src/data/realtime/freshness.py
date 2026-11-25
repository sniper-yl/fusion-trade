"""时间戳新鲜度校验（DS-AR-005 §1.2 / TR-001 首批）。

职责：校验行情时间戳是否在可接受窗口内（如 ≤3 秒、≤30 秒）；
超窗标记为 stale，触发降级或告警。
不发起网络请求，纯逻辑判断。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class FreshnessStatus(str, Enum):
    FRESH = "fresh"
    STALE = "stale"
    INVALID = "invalid"


@dataclass
class FreshnessResult:
    status: FreshnessStatus
    age_seconds: Optional[float] = None
    message: str = ""
    quote_timestamp: Optional[datetime] = None
    check_time: Optional[datetime] = None


class FreshnessCheck:
    """时间戳新鲜度校验器。

    支持两种模式：
    - 绝对延迟阈值：如 ≤3 秒（秒级推送）、≤30 秒（分钟级轮询）
    - 交易日历感知：非交易时段、停牌等特殊情况处理
    """

    def __init__(
        self,
        fresh_threshold_seconds: float = 3.0,
        degraded_threshold_seconds: float = 60.0,
        trading_hours_only: bool = True,
    ) -> None:
        self.fresh_threshold = fresh_threshold_seconds
        self.degraded_threshold = degraded_threshold_seconds
        self.trading_hours_only = trading_hours_only

    def check(
        self,
        quote_ts: str,
        check_time: Optional[datetime] = None,
        force_trading_hours: bool = False,
    ) -> FreshnessResult:
        """校验单条报价的时间戳新鲜度。

        Args:
            quote_ts: 行情时间戳字符串，支持多种格式（YYYY-MM-DD HH:MM:SS 等）
            check_time: 校验基准时间，默认 datetime.now()
            force_trading_hours: 强制按交易时段逻辑判定（测试用）

        Returns:
            FreshnessResult
        """
        if check_time is None:
            check_time = datetime.now()

        # 解析时间戳
        quote_dt = self._parse_timestamp(quote_ts)
        if quote_dt is None:
            return FreshnessResult(
                status=FreshnessStatus.INVALID,
                message=f"无法解析时间戳: {quote_ts}",
                quote_timestamp=None,
                check_time=check_time,
            )

        # 计算年龄（秒）
        age = (check_time - quote_dt).total_seconds()
        if age < 0:
            # 未来时间（可能是时区问题或数据源异常）
            return FreshnessResult(
                status=FreshnessStatus.INVALID,
                age_seconds=age,
                message=f"时间戳在未来: {age:.1f}s",
                quote_timestamp=quote_dt,
                check_time=check_time,
            )

        # 交易时段判定（支持强制交易时段模式，用于测试）
        is_trading = force_trading_hours or (not self.trading_hours_only) or self._is_trading_hours(check_time)

        # 非交易时段的宽容度（非交易时段允许更大延迟）
        if not is_trading:
            # 非交易时段，放宽阈值
            if age <= self.degraded_threshold:
                return FreshnessResult(
                    status=FreshnessStatus.FRESH,
                    age_seconds=age,
                    message="非交易时段，放宽阈值通过",
                    quote_timestamp=quote_dt,
                    check_time=check_time,
                )
            return FreshnessResult(
                status=FreshnessStatus.STALE,
                age_seconds=age,
                message=f"非交易时段但超阈值: {age:.1f}s > {self.degraded_threshold}s",
                quote_timestamp=quote_dt,
                check_time=check_time,
            )

        # 交易时段内正常判定
        if age <= self.fresh_threshold:
            return FreshnessResult(
                status=FreshnessStatus.FRESH,
                age_seconds=age,
                message="新鲜",
                quote_timestamp=quote_dt,
                check_time=check_time,
            )
        elif age <= self.degraded_threshold:
            return FreshnessResult(
                status=FreshnessStatus.STALE,
                age_seconds=age,
                message=f"轻度陈旧: {age:.1f}s > {self.fresh_threshold}s",
                quote_timestamp=quote_dt,
                check_time=check_time,
            )
        else:
            return FreshnessResult(
                status=FreshnessStatus.STALE,
                age_seconds=age,
                message=f"严重陈旧: {age:.1f}s > {self.degraded_threshold}s",
                quote_timestamp=quote_dt,
                check_time=check_time,
            )

    def _parse_timestamp(self, ts: str) -> Optional[datetime]:
        """解析多种时间戳格式。

        支持：
        - "YYYY-MM-DD HH:MM:SS"
        - "YYYY-MM-DD HH:MM:SS.fff"
        - "HH:MM:SS"（默认今日）
        - 新浪/腾讯/东财各种格式
        """
        if not ts or not isinstance(ts, str):
            return None

        ts = ts.strip()
        if not ts:
            return None

        # 尝试标准格式
        fmts = [
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y%m%d%H%M%S",
            "%H:%M:%S",
        ]
        for fmt in fmts:
            try:
                return datetime.strptime(ts, fmt)
            except ValueError:
                continue

        # 只有时间部分，补今日
        if len(ts) <= 8 and ":" in ts:
            try:
                t = datetime.strptime(ts, "%H:%M:%S").time()
                return datetime.combine(datetime.now().date(), t)
            except ValueError:
                pass

        return None

    def _is_trading_hours(self, dt: datetime) -> bool:
        """判断是否在 A 股交易时段（09:30-11:30, 13:00-15:00，工作日）。"""
        # 周一至周五
        if dt.weekday() >= 5:
            return False
        t = dt.time()
        return (t >= datetime.strptime("09:30", "%H:%M").time() and t <= datetime.strptime("11:30", "%H:%M").time()) or \
               (t >= datetime.strptime("13:00", "%H:%M").time() and t <= datetime.strptime("15:00", "%H:%M").time())


def check_batch_freshness(
    quotes: list,
    fresh_threshold: float = 3.0,
    degraded_threshold: float = 60.0,
) -> dict:
    """批量校验多条报价的新鲜度，返回统计。

    Args:
        quotes: StockQuote 列表或包含 timestamp/source 的 dict 列表
        fresh_threshold: 新鲜阈值（秒）
        degraded_threshold: 降级阈值（秒）

    Returns:
        dict: {"total": n, "fresh": n, "stale": n, "invalid": n, "details": [...]}
    """
    checker = FreshnessCheck(fresh_threshold, degraded_threshold)
    results = {"total": 0, "fresh": 0, "stale": 0, "invalid": 0, "details": []}
    for q in quotes:
        ts = q.get("timestamp") if isinstance(q, dict) else getattr(q, "timestamp", "")
        src = q.get("source") if isinstance(q, dict) else getattr(q, "source", "")
        res = checker.check(ts)
        results["total"] += 1
        if res.status == FreshnessStatus.FRESH:
            results["fresh"] += 1
        elif res.status == FreshnessStatus.STALE:
            results["stale"] += 1
        else:
            results["invalid"] += 1
        results["details"].append({
            "source": src,
            "status": res.status.value,
            "age_seconds": res.age_seconds,
            "message": res.message,
        })
    return results