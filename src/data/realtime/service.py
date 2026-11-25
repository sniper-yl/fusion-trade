"""实时行情服务层（DS-DEV-007 TR-001 首批 + DS-DEV-008 L2 实装）。

职责：
  * L1 报价 + L3 一档盘口 + 时间戳新鲜度（DS-DEV-007）
  * L2 实时分时（腾讯单源 + N-5 单调时间戳哨兵，DS-DEV-008）
  * 分级降级：L2 腾讯 → 盘后 post_close → L1 快照近似
source 标记：realtime / realtime_degraded / post_close，绝不混填（R1/R5）。
不写生产库、不改 indicators、测试用 FT_TEST_DB。

DS-DEV-008 修复 DS-DEV-007 遗留：
  N-3 `fetch_l1_l3` 单次回退 → 循环穷尽全部可用 realtime host
  N-4 阈值改为 calibration.py 实测校准值（附依据）
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional

from .calibration import (
    FRESH_THRESHOLD_SECONDS, DEGRADED_THRESHOLD_SECONDS,
)
from .degradation import DegradationEvent, DegradationManager, DegradationState
from .freshness import (
    FreshnessCheck, FreshnessResult, FreshnessStatus, check_batch_freshness,
)
from .minute import (
    L2FreshnessSentinel, MinuteSeries, TencentMinuteParser,
    is_l2_supported, l2_scope_reason, normalize_code,
)
from .quote import StockQuote, QuoteSource
from .transport import RealtimeTransport
from src.proxy.config_loader import PoolConfig
from src.proxy.health import HealthMonitor


@dataclass
class FetchResult:
    """单次抓取结果。"""
    quotes: List[StockQuote] = field(default_factory=list)
    freshness: Dict[str, FreshnessResult] = field(default_factory=dict)
    degradation_event: Optional[DegradationEvent] = None
    errors: List[str] = field(default_factory=list)
    latency_ms: float = 0.0
    source: str = "realtime"


@dataclass
class MinuteFetchResult:
    """L2 分时抓取结果（含哨兵判定与降级态）。"""
    series: Optional[MinuteSeries] = None
    sentinel: Optional[object] = None            # SentinelResult
    degradation_event: Optional[DegradationEvent] = None
    source: str = "post_close"
    errors: List[str] = field(default_factory=list)
    latency_ms: float = 0.0
    scope_ok: bool = True                        # 是否在 L2 支持范围内


class RealtimeService:
    """实时行情服务（L1+L3 首批 + L2 分时实装）。"""

    def __init__(
        self,
        transport: RealtimeTransport,
        freshness_check: Optional[FreshnessCheck] = None,
        degradation_mgr: Optional[DegradationManager] = None,
        pool_config: Optional[PoolConfig] = None,
        l2_sentinel: Optional[L2FreshnessSentinel] = None,
        l2_fetcher: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        self._transport = transport
        # N-4：默认阈值取自 calibration.py（实测校准值，附依据）
        self._freshness = freshness_check or FreshnessCheck(
            fresh_threshold_seconds=FRESH_THRESHOLD_SECONDS,
            degraded_threshold_seconds=DEGRADED_THRESHOLD_SECONDS,
        )
        self._degradation = degradation_mgr or DegradationManager()
        self._pool_config = pool_config
        self._l2_sentinel = l2_sentinel or L2FreshnessSentinel()
        self._l2_fetcher = l2_fetcher        # (host, code) -> raw text；None 时用内置 requests
        self._l2_parser = TencentMinuteParser()

        from src.parsers.ws_parsers import (
            SinaQuoteParser, TencentQuoteParser, EastMoneyQuoteParser,
        )
        self._sina_parser = SinaQuoteParser()
        self._tencent_parser = TencentQuoteParser()
        self._eastmoney_parser = EastMoneyQuoteParser()

    # ------------------------------------------------------------------
    # L1 + L3（DS-DEV-007；本次修复 N-3 循环穷尽回退）
    # ------------------------------------------------------------------
    def fetch_l1_l3(self, codes: List[str]) -> FetchResult:
        """抓取 L1 报价 + L3 一档盘口 + 时间戳。

        **N-3 修复**：循环遍历全部可用 realtime host，穷尽后才判降级；
        不再"单次回退即判 L2"。每次失败即熔断该 host 并取下一个。
        """
        start = time.perf_counter()
        errors: List[str] = []
        tried: List[str] = []
        quotes: List[StockQuote] = []
        succeeded_host: Optional[str] = None

        # PM-502 开盘止血（2026-11-23）：代码格式双向映射。
        # 生产库/universe_snapshot 存带点格式（sh.600519），但新浪端点只认无点
        # （sh600519），带点请求返回 `var hq_str_sh.600519="";` 空串 → 全 host 误熔断 →
        # 永久 L2、written=0/failed=2731。请求侧归一化、返回侧还原为原始代码，
        # 保证调用方 poll_once 的 by_code.get(c) 按原始（带点）代码命中写库。
        _orig_codes = list(codes)
        _req_codes = [normalize_code(c) for c in _orig_codes]
        _norm_to_orig = {normalize_code(c): c for c in _orig_codes}

        half_open_done = False   # PM-502：全部 host 熔断后允许一次半开重试（防永久 L2 死锁）
        while True:
            host = self._transport.dispatch("realtime")
            if host is None:
                if not half_open_done and tried:
                    # 全部 host 已熔断 → 一次性半开恢复兜底域（hq.sinajs.cn）再试一轮。
                    # 东财域被本环境针对性拦截，恢复亦无用，故只放行新浪兜底。
                    # 清空 tried 以允许重新 dispatch 到已恢复 host；half_open_done 防无限重试。
                    half_open_done = True
                    if "hq.sinajs.cn" in tried:
                        self._transport.half_open_probe("hq.sinajs.cn")
                        tried = []
                        continue
                break                      # 已穷尽全部可用 host
            if host in tried:
                # dispatch 返回已试过的 host（并发额度被其它请求释放后的复现）→ 防死循环
                break
            tried.append(host)
            try:
                sess = self._transport.build_session(host)
                raw = self._fetch_sina(sess, _req_codes)
                if not raw:
                    raise RuntimeError("响应为空")
                parsed = self._sina_parser.parse(raw)
                if not parsed:
                    raise RuntimeError("解析结果为空")
                # 返回侧还原 + 类型归一（PM-502 开盘止血）：
                # ① 新浪解析出无点 code（sh600519）→ 映射回原始带点（sh.600519），供 poll_once 写库匹配；
                # ② ws_parsers.StockQuote（DE-068，无 source/五档字段）→ realtime.quote.StockQuote
                #    （DEV-007 bridge 用），否则 compute_realtime_indicators 访问 q.source 报
                #    AttributeError。此前因带点空串从未走到此步，属历史隐藏缺陷，本次一并修复。
                _converted = []
                for _q in parsed:
                    _orig = _norm_to_orig.get(_q.code, _q.code)
                    _converted.append(StockQuote(
                        code=_orig,
                        name=getattr(_q, "name", "") or "",
                        price=float(getattr(_q, "price", 0) or 0),
                        open=float(getattr(_q, "open", 0) or 0),
                        high=float(getattr(_q, "high", 0) or 0),
                        low=float(getattr(_q, "low", 0) or 0),
                        prev_close=float(getattr(_q, "prev_close", 0) or 0),
                        volume=int(getattr(_q, "volume", 0) or 0),
                        amount=float(getattr(_q, "amount", 0) or 0),
                        timestamp=getattr(_q, "timestamp", "") or "",
                        source=QuoteSource.REALTIME.value,
                    ))
                quotes = _converted
                succeeded_host = host
                break
            except Exception as e:                       # noqa: BLE001 — 逐 host 容错
                errors.append(f"host {host} 失败: {e}")
                self._transport.fuse(host, f"realtime 请求失败: {e}")
                continue                                  # 继续穷尽下一 host
            finally:
                # PM-502 开盘止血：dispatch 每次占用并发额度（+1），必须配对 release(-1)。
                # 原实现全程无 release → 3 个 host 各借 1 次即"满并发"→ dispatch 恒 None
                # → 永久 L2，重启也只撑 3 轮。此处用 hasattr+try 兼容既有单测的 FakeTransport。
                try:
                    if hasattr(self._transport, "release"):
                        self._transport.release(host)
                except Exception:                         # noqa: BLE001 — mock transport 无 inflight 时不阻断
                    pass

        latency_ms = (time.perf_counter() - start) * 1000

        if quotes:
            # 成功：若此前处于降级态则显式恢复（N-5：升回也告知）
            ev = None
            if self._degradation.is_degraded:
                ev = self._degradation.restore_to_l0(
                    f"回退到 {succeeded_host} 成功（共试 {len(tried)} 个 host）")
            return FetchResult(
                quotes=quotes,
                freshness=self._check_quotes(quotes),
                degradation_event=ev,
                errors=errors,
                latency_ms=latency_ms,
                source=self._degradation.source_label,
            )

        # 穷尽全部 host 仍失败 → 显式降级（先 L1 分钟级，再 L2 盘后）
        if not tried:
            ev = self._degradation.degrade_to_l2("无可用 realtime 代理（dispatch 返回 None）")
            errors.append("无可用 realtime 代理，已降级到盘后")
        else:
            self._degradation.degrade_to_l1(f"实时源全部失败（试过 {len(tried)} 个 host）")
            ev = self._degradation.degrade_to_l2("分钟级轮询亦不可用，回退盘后")
            errors.append(f"全部 {len(tried)} 个 realtime host 失败，已降级盘后")
        return FetchResult(
            quotes=[], freshness={}, degradation_event=ev,
            errors=errors, latency_ms=latency_ms,
            source=self._degradation.source_label,
        )

    def _check_quotes(self, quotes: List[StockQuote]) -> Dict[str, FreshnessResult]:
        out: Dict[str, FreshnessResult] = {}
        for q in quotes:
            out[q.code] = self._freshness.check(q.timestamp)
        return out

    def _fetch_sina(self, session, codes: List[str]) -> str:
        url = f"http://hq.sinajs.cn/list={','.join(codes)}"
        # PM-502 开盘止血：新浪对缺失 Referer/UA 的请求返回 403。dispatch 可能分到
        # 东财 host 的 session（无 Referer、且 trust_env 经环境代理）→ 请求新浪 URL
        # 得 403 → 逐个误熔断三个 host → 永久 L2。此处强制带新浪要求的头，
        # 且不改 session 自身配置（保持 dispatch/熔断语义与既有单测）。
        _sina_headers = {
            "Referer": "https://finance.sina.com.cn",
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"),
        }
        resp = session.get(url, timeout=5, headers=_sina_headers)
        resp.raise_for_status()
        resp.encoding = "gbk"
        return resp.text

    # ------------------------------------------------------------------
    # L2 实时分时（DS-DEV-008，腾讯单源 + N-5 哨兵）
    # ------------------------------------------------------------------
    def fetch_l2_minute(self, code: str, wall: Optional[datetime] = None) -> MinuteFetchResult:
        """抓取 L2 分时，并跑 N-5 单调时间戳哨兵。

        降级链（DS-AR-037 §四）：
          1. 范围外（创/科创/未知前缀）→ 直接盘后兜底（R1 不造数）
          2. 范围内 → 腾讯分时抓取 + 解析
          3. 抓取/解析失败 → 盘后 post_close
          4. 哨兵判停帧 → 盘后 post_close + 显式降级事件
          5. 哨兵判非交易时段 → 盘后 post_close 静态（显式态）
        """
        start = time.perf_counter()
        c = normalize_code(code)

        # 1) 范围判定（fail-closed）
        if not is_l2_supported(c):
            series = MinuteSeries(code=c, date="", points=[], source="post_close",
                                  degraded_reason=l2_scope_reason(c))
            return MinuteFetchResult(
                series=series, sentinel=None, source="post_close",
                errors=[l2_scope_reason(c)], latency_ms=0.0, scope_ok=False,
            )

        # 2) 抓取
        try:
            raw = self._fetch_tencent_minute(c)
        except Exception as e:                                # noqa: BLE001
            series = MinuteSeries(code=c, date="", points=[], source="post_close",
                                  degraded_reason=f"腾讯分时抓取失败：{e}")
            return MinuteFetchResult(
                series=series, sentinel=None, source="post_close",
                errors=[f"腾讯分时抓取失败：{e}"],
                latency_ms=(time.perf_counter() - start) * 1000,
            )

        series = self._l2_parser.parse(raw, c)
        latency_ms = (time.perf_counter() - start) * 1000

        # 3) 解析失败/空 → 盘后
        if not series.points:
            series.source = "post_close"
            return MinuteFetchResult(
                series=series, sentinel=None, source="post_close",
                errors=[f"腾讯分时解析为空：{series.degraded_reason}"],
                latency_ms=latency_ms,
            )

        # 4) N-5 哨兵
        sentinel = self._l2_sentinel.check(series, wall)
        ev = None
        if sentinel.stalled:
            # 停帧 → 显式降级（N-5 绝不静默）
            ev = self._degradation.degrade_to_l2(f"L2 停帧：{sentinel.reason}")
            series.source = "post_close"
            series.degraded_reason = sentinel.reason
        elif not sentinel.in_trading_session:
            # 非交易时段 → 盘后静态（显式态，非静默，但不改降级状态机）
            series.source = "post_close"
            series.degraded_reason = sentinel.reason
        else:
            series.source = "realtime"
            series.degraded_reason = None
            if self._degradation.is_degraded:
                ev = self._degradation.restore_to_l0(f"L2 恢复：{sentinel.reason}")

        return MinuteFetchResult(
            series=series, sentinel=sentinel, degradation_event=ev,
            source=series.source, errors=[], latency_ms=latency_ms, scope_ok=True,
        )

    def _fetch_tencent_minute(self, normalized_code: str) -> str:
        """抓取腾讯分时端点（3s/次节奏由调用方控制，单次请求不 sleep）。"""
        if self._l2_fetcher is not None:
            return self._l2_fetcher("web.ifzq.gtimg.cn", normalized_code)
        import requests
        sess = requests.Session()
        sess.trust_env = False                       # DS-AR-006 §1.3 铁律
        url = ("https://web.ifzq.gtimg.cn/appstock/app/minute/query?code="
               f"{normalized_code}")
        resp = sess.get(url, timeout=5)
        resp.raise_for_status()
        return resp.text

    # ------------------------------------------------------------------
    # DS-DEV-012 · 对外公开 API：fetch_l2_timeseries
    # ------------------------------------------------------------------
    def fetch_l2_timeseries(self, code: str, wall: Optional[datetime] = None) -> MinuteFetchResult:
        """L2 主板分时序列（DS-DEV-012 对外公开入口）。

        仅对沪深主板（sh600/601/603/605、sz000/001/002/003）返回腾讯分时；
        其余前缀（创业板 sz30 / 科创板 sh68 / 北交所 / 未知）**不发请求**，
        直接降级 source="post_close" + degraded_reason 显式告知（R1 不造数）。

        单源如实标注：L2 仅腾讯单源，MinuteSeries.single_source_note 携带
        "仅腾讯单源（未经第二源交叉验证，禁称双源）"，绝不称双源。

        降级链 / N-5 哨兵 / 三态标记复用 fetch_l2_minute（DS-DEV-008 已放行）。
        本方法不写库、不改 indicators，仅内存消费。
        """
        return self.fetch_l2_minute(code, wall=wall)

    # ------------------------------------------------------------------
    # L2 降级兜底：L1 快照近似（三级链最后一档）
    # ------------------------------------------------------------------
    def fetch_l2_fallback_l1(self, code: str) -> MinuteFetchResult:
        """L1 快照近似分时（降级链末档，is_approximation=True，不冒充真实分时）。"""
        res = self.fetch_l1_l3([normalize_code(code)])
        c = normalize_code(code)
        if not res.quotes:
            series = MinuteSeries(code=c, date="", points=[], source="post_close",
                                  degraded_reason="L1 快照亦不可得，仅剩盘后静态")
            return MinuteFetchResult(series=series, sentinel=None, source="post_close",
                                     errors=res.errors, latency_ms=res.latency_ms)
        q = res.quotes[0]
        from .minute import MinutePoint
        hhmm = (q.timestamp[11:16].replace(":", "") if len(q.timestamp) >= 16
                else datetime.now().strftime("%H%M"))
        pt = MinutePoint(hhmm=hhmm, price=q.price, cum_volume=q.volume, cum_amount=q.amount)
        series = MinuteSeries(code=c, date=datetime.now().strftime("%Y%m%d"),
                              points=[pt], source="realtime_degraded",
                              degraded_reason="L2 不可用，降级为 L1 快照单点近似（非真实分时）",
                              is_approximation=True)
        return MinuteFetchResult(series=series, sentinel=None, source="realtime_degraded",
                                 errors=["L2 降级为 L1 快照近似"], latency_ms=res.latency_ms)

    # ------------------------------------------------------------------
    # L4 仍留接口位（增强档，非本单范围）
    # ------------------------------------------------------------------
    def fetch_l4_fund_flow(self, code: str) -> FetchResult:
        """L4 分钟资金流（TR-003，留接口位，增强档未实装）。"""
        return FetchResult(
            quotes=[], freshness={}, degradation_event=None,
            errors=["L4 分钟资金流接口位留置，增强档未实装（DS-AR-034）"],
            latency_ms=0.0, source="post_close",
        )

    # ------------------------------------------------------------------
    # 状态查询
    # ------------------------------------------------------------------
    def get_degradation_state(self) -> DegradationState:
        return self._degradation.state

    def get_source_label(self) -> str:
        return self._degradation.source_label

    def get_degradation_events(self) -> List[DegradationEvent]:
        return self._degradation.get_events()


def make_realtime_service(
    pool_config: PoolConfig,
    health: Optional[HealthMonitor] = None,
    freshness_threshold: float = FRESH_THRESHOLD_SECONDS,
    degraded_threshold: float = DEGRADED_THRESHOLD_SECONDS,
    l2_fetcher: Optional[Callable[[str, str], str]] = None,
) -> RealtimeService:
    """工厂函数：创建完整实时行情服务（L1+L3+L2）。"""
    transport = RealtimeTransport(pool_config, health)
    freshness = FreshnessCheck(freshness_threshold, degraded_threshold)
    degradation = DegradationManager()
    return RealtimeService(transport, freshness, degradation, pool_config,
                           l2_fetcher=l2_fetcher)