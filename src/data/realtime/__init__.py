"""实时行情通道（S9 / DS-DEV-007 / DS-DEV-008 / DS-DEV-009）。

**R4/R5 口径定位（DS-DEV-009 起生效，含 N-1 措辞校正）**：
  * **接入前（DS-DEV-007/008 阶段）**：本包（`src/data/realtime/`）**不做任何指标计算**，
    因此**不存在指标旁路**——但这不等于"已接入统一入口"。
    当时交付件曾写「指标走统一入口 ✅」，属**表述超前**（实测本包零引用 `src.indicators`），
    已由 `复核报告-DS-DEV-007-测试质量.md` §三 N-1 指出，本单校正。
  * **接入后（DS-DEV-009 起）**：实时侧的指标计算由 `indicators_bridge` 调用
    `src.indicators.compute_all` **统一入口**；`src/indicators/` 仍是指标定义的**唯一权威**
    （R4 单点，任何公式改动须另立架构裁定单）；`indicators_bridge` 内**零指标公式**。
  * 数值口径与盘后侧共用同一份代码，防 R5 口径漂移（桥接层提供逐因子等价测试）。

TR-001 首批：L1 报价 + L3 一档盘口 + 行情时间戳 + 时间戳新鲜度校验；
L2 分时：腾讯单源（DS-AR-037 裁定 B，仅沪/深主板）+ N-5 单调时间戳哨兵；
L4 资金流：留接口位（增强档未实装）。
降级三级：L0 realtime → L1 realtime_degraded（分钟级轮询）→ L2 post_close（盘后补算）。
source 标记：realtime / realtime_degraded / post_close，绝不混填（R1/R5）。
"""
from .transport import RealtimeTransport
from .quote import StockQuote, QuoteSource
from .freshness import FreshnessCheck, FreshnessResult, FreshnessStatus
from .degradation import DegradationState, DegradationManager, DegradationEvent
from .service import RealtimeService, FetchResult, MinuteFetchResult
from .minute import (
    MinutePoint, MinuteSeries, TencentMinuteParser, L2FreshnessSentinel, SentinelResult,
    is_l2_supported, l2_scope_reason, normalize_code,
    L2_SUPPORTED_PREFIXES, L2_UNVERIFIED_PREFIXES,
)
from .calibration import calibration_report
from .indicators_bridge import (
    BarRejected, BridgeResult, build_bar_from_quote,
    compute_realtime_indicators, merge_bar_into_history, REQUIRED_HIST_COLS,
)

__all__ = [
    "RealtimeTransport", "StockQuote", "QuoteSource",
    "FreshnessCheck", "FreshnessResult", "FreshnessStatus",
    "DegradationState", "DegradationManager", "DegradationEvent",
    "RealtimeService", "FetchResult", "MinuteFetchResult",
    "MinutePoint", "MinuteSeries", "TencentMinuteParser",
    "L2FreshnessSentinel", "SentinelResult",
    "is_l2_supported", "l2_scope_reason", "normalize_code",
    "L2_SUPPORTED_PREFIXES", "L2_UNVERIFIED_PREFIXES",
    "calibration_report",
    "BarRejected", "BridgeResult", "build_bar_from_quote",
    "compute_realtime_indicators", "merge_bar_into_history", "REQUIRED_HIST_COLS",
]