"""L2 实时分时（TR-002）——腾讯分时端点 + N-5 单调时间戳哨兵。

依据：`裁定-DS-AR-037`（选 B）：
  * L2 主源 = 腾讯 `web.ifzq.gtimg.cn/appstock/app/minute/query`（唯一实测可用的 L2 源）
  * 范围限定 = 沪/深主板；创业板 sz30xxxx / 科创板 sh68xxxx 未测→一律盘后兜底（R1 不造数）
  * 实装前置 = N-5 单调时间戳哨兵必须先于分时线上线（接口即校验）
  * 单源如实标注：L2 **仅腾讯单源**，禁称「双源」

不写库、不改 indicators、仅内存消费（DS-AR-037 §二 合规条款）。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import List, Optional, Sequence, Tuple

from .calibration import L2_STALL_TICKS, L2_OPENING_GRACE_MINUTES

# ---------------------------------------------------------------------------
# 端点与范围
# ---------------------------------------------------------------------------
TENCENT_MINUTE_URL = "https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={code}"
L2_SOURCE_NAME = "tencent_minute"

# 已实测可达的沪/深主板前缀白名单（`data/ar037/ar037_l2_market_coverage.json`：
# sh600000 与 sz000001 各 267 点 09:30→15:30）。
# fail-closed：不在白名单一律判"不支持 L2"→ 走盘后兜底（创业板/科创板未测，禁硬凑实时）。
L2_SUPPORTED_PREFIXES: Tuple[str, ...] = (
    "sh600", "sh601", "sh603", "sh605",   # 沪市主板
    "sz000", "sz001", "sz002", "sz003",   # 深市主板（含原中小板 002/003）
)
# 明确登记"未测、必须盘后兜底"的前缀（用于告警文案，非放行）
L2_UNVERIFIED_PREFIXES: Tuple[str, ...] = ("sz30", "sh68")   # 创业板 / 科创板


def normalize_code(code: str) -> str:
    """归一为腾讯端点要求的 `sh600000` / `sz000001` 形式。

    接受 `sh.600000` / `600000.SH` / `sh600000` / `600000` 等写法。
    """
    s = str(code).strip().lower().replace(".", "").replace("_", "")
    # 600000.sh -> sh600000
    if len(s) > 2 and s[-2:] in ("sh", "sz") and s[:2] not in ("sh", "sz"):
        s = s[-2:] + s[:-2]
    if s.startswith(("sh", "sz")):
        return s
    # 裸 6 位数字：6/9 开头沪、0/2/3 开头深
    if s.isdigit() and len(s) == 6:
        return ("sh" if s[0] in ("6", "9") else "sz") + s
    return s


def is_l2_supported(code: str) -> bool:
    """该标的是否在 L2 已实测支持范围内（沪/深主板）。

    创业板（sz30xxxx）/ 科创板（sh68xxxx）与一切未知前缀 → False（盘后兜底，R1）。
    """
    c = normalize_code(code)
    if c.startswith(L2_UNVERIFIED_PREFIXES):
        return False
    return c.startswith(L2_SUPPORTED_PREFIXES)


def l2_scope_reason(code: str) -> str:
    """返回该标的不支持 L2 的具体原因（供显式降级告知，非静默）。"""
    c = normalize_code(code)
    if c.startswith("sz30"):
        return "创业板（sz30xxxx）L2 端点未实测，按 DS-AR-037 走盘后兜底"
    if c.startswith("sh68"):
        return "科创板（sh68xxxx）L2 端点未实测，按 DS-AR-037 走盘后兜底"
    return f"代码前缀 {c[:5]} 不在沪/深主板 L2 白名单，走盘后兜底"


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------
@dataclass
class MinutePoint:
    """单个分时点（腾讯格式：HHMM 价 累计量 累计额）。"""
    hhmm: str            # "0930"
    price: float
    cum_volume: int      # 累计成交量
    cum_amount: float    # 累计成交额

    @property
    def minutes_of_day(self) -> int:
        """HHMM -> 当日分钟数（0930 -> 570）。"""
        return int(self.hhmm[:2]) * 60 + int(self.hhmm[2:4])


@dataclass
class MinuteSeries:
    """分时序列（L2）。source 三态不混填（R1/R5）。"""
    code: str
    date: str                        # "20261117"
    points: List[MinutePoint] = field(default_factory=list)
    source: str = "post_close"       # realtime / realtime_degraded / post_close
    source_name: str = L2_SOURCE_NAME
    degraded_reason: Optional[str] = None
    is_approximation: bool = False   # True = L1 快照近似，非真实分时
    single_source_note: str = "L2 仅腾讯单源（未经第二源交叉验证，禁称双源）"

    @property
    def n_points(self) -> int:
        return len(self.points)

    @property
    def last_point(self) -> Optional[MinutePoint]:
        return self.points[-1] if self.points else None

    def to_dict(self) -> dict:
        return {
            "code": self.code, "date": self.date, "n_points": self.n_points,
            "first": self.points[0].hhmm if self.points else None,
            "last": self.points[-1].hhmm if self.points else None,
            "source": self.source, "source_name": self.source_name,
            "degraded_reason": self.degraded_reason,
            "is_approximation": self.is_approximation,
            "single_source_note": self.single_source_note,
        }


# ---------------------------------------------------------------------------
# 解析器：腾讯分时 JSON
# ---------------------------------------------------------------------------
class TencentMinuteParser:
    """腾讯 `app/minute/query` 响应解析。

    响应结构（实测，见 `data/ar037/ar037_l2_endpoint_probe.json`）：
      {"code":0,"msg":"","data":{"sh600000":{"data":{"data":["0930 10.78 9402 10135356.00", ...],
                                                      "date":"20261117"}, ...}}}
    无参/异常分支返回空序列（不造数）。
    """

    @staticmethod
    def parse(raw: str, code: str) -> MinuteSeries:
        c = normalize_code(code)
        try:
            doc = json.loads(raw) if isinstance(raw, str) else raw
        except (ValueError, TypeError):
            return MinuteSeries(code=c, date="", points=[], source="post_close",
                                degraded_reason="响应非 JSON，解析失败")
        if not isinstance(doc, dict) or doc.get("code") not in (0, "0"):
            return MinuteSeries(code=c, date="", points=[], source="post_close",
                                degraded_reason=f"响应 code 非 0：{doc.get('code') if isinstance(doc, dict) else 'n/a'}")
        node = (doc.get("data") or {}).get(c) or {}
        inner = node.get("data") or {}
        rows: Sequence[str] = inner.get("data") or []
        date = str(inner.get("date") or node.get("date") or "")
        points: List[MinutePoint] = []
        for line in rows:
            p = TencentMinuteParser._parse_line(line)
            if p is not None:
                points.append(p)
        if not points:
            return MinuteSeries(code=c, date=date, points=[], source="post_close",
                                degraded_reason="分时数据为空")
        return MinuteSeries(code=c, date=date, points=points, source="realtime")

    @staticmethod
    def _parse_line(line: str) -> Optional[MinutePoint]:
        parts = str(line).strip().split()
        if len(parts) < 4:
            return None
        hhmm = parts[0]
        if len(hhmm) != 4 or not hhmm.isdigit():
            return None
        try:
            return MinutePoint(hhmm=hhmm, price=float(parts[1]),
                               cum_volume=int(float(parts[2])), cum_amount=float(parts[3]))
        except (ValueError, IndexError):
            return None


# ---------------------------------------------------------------------------
# N-5 单调时间戳哨兵（实装前置，DS-AR-037 §1.2）
# ---------------------------------------------------------------------------
# A 股交易时段（含盘后固定价交易 15:00-15:30，腾讯仍推进）
_SESSIONS: Tuple[Tuple[int, int], ...] = (
    (570, 690),    # 09:30-11:30
    (780, 900),    # 13:00-15:00
    (900, 930),    # 15:00-15:30 盘后固定价（腾讯最后一帧 1530）
)
_LUNCH = (690, 780)          # 11:30-13:00 午休（冻结在 11:30）
_OPENING_GRACE_AT = (570, 780)   # 09:30 / 13:00 开盘时刻


@dataclass
class SentinelResult:
    """哨兵判定结果。"""
    state: str                   # fresh / stalled / post_close
    stalled: bool = False
    lag_ticks: Optional[int] = None
    reason: str = ""
    in_trading_session: bool = False
    in_grace: bool = False

    @property
    def should_degrade(self) -> bool:
        return self.stalled

    @property
    def source_label(self) -> str:
        """该判定对应的 source 标记（防混填）。"""
        if self.stalled:
            return "post_close"          # 停帧 → 分时线降盘后
        if not self.in_trading_session:
            return "post_close"          # 非交易时段 → 盘后静态（显式态）
        return "realtime"


class L2FreshnessSentinel:
    """N-5 单调时间戳哨兵：交易时段内最后点落后墙钟 ≥ N tick 即判停帧。

    语义（DS-AR-037 §1.2 口径）：
      * 交易时段内：`eff(墙钟) - last_min >= stall_ticks` → 停帧 → 显式降级 + 告警
      * 午休 / 收盘后：判 `post_close` 静态态（显式告知，非静默、非"停帧告警"）
      * 开盘宽容期（09:30-09:33 / 13:00-13:03）：只标 grace，不判停
    """

    def __init__(self, stall_ticks: int = L2_STALL_TICKS,
                 grace_minutes: int = L2_OPENING_GRACE_MINUTES) -> None:
        if stall_ticks < 1:
            raise ValueError("stall_ticks 须 >=1")
        self.stall_ticks = stall_ticks
        self.grace_minutes = grace_minutes

    # ---- 墙钟 -> 有效交易分钟（None = 完全非交易时段）----
    @staticmethod
    def effective_trading_minute(wall: datetime) -> Optional[int]:
        """返回"有效交易分钟"，用于与最后点比对。

        午休（11:30-13:00）返回 690（冻结在 11:30），以便与冻结的最后点相等；
        真正"是否在活跃交易"由 `is_active_session` 单独判定（午休不是活跃交易）。
        """
        if wall.weekday() >= 5:
            return None
        m = wall.hour * 60 + wall.minute
        for lo, hi in _SESSIONS:
            if lo <= m <= hi:
                return m
        if _LUNCH[0] < m < _LUNCH[1]:
            return _LUNCH[0]          # 午休冻结在 11:30
        return None

    @staticmethod
    def is_active_session(wall: datetime) -> bool:
        """是否处于"活跃交易"时段（午休 / 盘前 / 盘后 / 周末均非活跃）。"""
        if wall.weekday() >= 5:
            return False
        m = wall.hour * 60 + wall.minute
        for lo, hi in _SESSIONS:
            if lo <= m <= hi:
                return True
        return False

    def _in_opening_grace(self, wall: datetime) -> bool:
        if wall.weekday() >= 5:
            return False
        m = wall.hour * 60 + wall.minute
        for start in _OPENING_GRACE_AT:
            if start <= m < start + self.grace_minutes:
                return True
        return False

    def check(self, series: MinuteSeries, wall: Optional[datetime] = None) -> SentinelResult:
        """对一条分时序列做停帧判定。"""
        wall = wall or datetime.now()
        in_grace = self._in_opening_grace(wall)

        if not series.points:
            return SentinelResult(state="post_close", stalled=False,
                                  reason="分时序列为空，回退盘后静态", in_trading_session=False)

        last = series.last_point
        last_min = last.minutes_of_day
        active = self.is_active_session(wall)
        eff = self.effective_trading_minute(wall)

        # 非活跃交易（午休 / 盘前 / 盘后 / 周末）→ 盘后静态态（显式告知，非静默、非停帧告警）
        if not active:
            if eff is None:
                reason = (f"非交易时段（墙钟 {wall.strftime('%H:%M')}），"
                          f"回退盘后静态展示（显式告知，非静默）")
            else:
                reason = (f"午休时段（墙钟 {wall.strftime('%H:%M')}），分时冻结于 "
                          f"{last.hhmm}，按盘后静态展示（显式告知，非静默）")
            return SentinelResult(
                state="post_close", stalled=False, in_trading_session=False,
                reason=reason,
            )

        lag = eff - last_min

        # 开盘宽容期：最后一帧仍可能是上一交易日收尾（lag 为负或明显滞后）
        if in_grace and (lag < 0 or lag > 0):
            return SentinelResult(
                state="fresh", stalled=False, lag_ticks=lag, in_trading_session=True,
                in_grace=True,
                reason=(f"开盘宽容期内（滞后 {lag} 分钟，≤{self.grace_minutes} 分宽容），"
                        f"等待首帧，不判停"),
            )

        if lag < 0:
            # 最后点领先墙钟：数据日期异常，按停帧处理（保守，不静默）
            return SentinelResult(
                state="stalled", stalled=True, lag_ticks=lag, in_trading_session=True,
                reason=f"最后点 {last.hhmm} 领先墙钟 {abs(lag)} 分钟，时间戳异常→判断流",
            )

        if lag >= self.stall_ticks:
            return SentinelResult(
                state="stalled", stalled=True, lag_ticks=lag, in_trading_session=True,
                reason=f"最后点 {last.hhmm} 落后墙钟 {lag} 分钟（≥{self.stall_ticks} tick）→判断流，显式降级盘后",
            )

        return SentinelResult(state="fresh", stalled=False, lag_ticks=lag,
                              in_trading_session=True,
                              reason=f"正常推进（滞后 {lag} 分钟 < {self.stall_ticks} tick）")