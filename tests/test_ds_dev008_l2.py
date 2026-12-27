"""DS-DEV-008 · L2 实时分时实装测试。

覆盖验收六项：
  ① 腾讯 L2 解析（真实响应片段 + 点数，用 ar037 实测样本 fixture）
  ② N-5 单调时间戳哨兵：停帧判定（构造 last_min 落后墙钟）
  ③ 降级链三级 + 三态标记不混填
  ④ 创/科创未测前缀一律盘后兜底
  ⑤ N-3 多轮回退穷尽 / N-4 阈值实测校准
  ⑥ 零越界（不写库、不改 indicators、单源标注）
"""
from __future__ import annotations

import sys
from datetime import datetime

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.realtime import (
    L2FreshnessSentinel, MinutePoint, MinuteSeries, SentinelResult,
    TencentMinuteParser, is_l2_supported, l2_scope_reason, normalize_code,
    L2_SUPPORTED_PREFIXES, L2_UNVERIFIED_PREFIXES, calibration_report,
)
from src.data.realtime import calibration
from src.data.realtime.service import MinuteFetchResult, RealtimeService

# ---------------------------------------------------------------------------
# 真实响应片段（取自 data/ar037/ar037_l2_endpoint_probe.json，2026-11-17 盘中实测）
# ---------------------------------------------------------------------------
REAL_TENCENT_RAW = (
    '{"code":0,"msg":"","data":{"sh600000":{"data":{"data":['
    '"0930 10.78 9402 10135356.00","0931 10.75 53293 57513208.54",'
    '"0932 10.82 63920 68969035.53","0933 10.79 72249 77975398.55",'
    '"0934 10.79 78385 84588557.54","0935 10.79 84415 91096849.54"],'
    '"date":"20261117"},"qt":{}}}}'
)


def _wall(y, mo, d, h, mi, s=0):
    return datetime(y, mo, d, h, mi, s)


# 2026-11-17 是周二（交易日）
TRADING_WALL_1030 = _wall(2026, 11, 17, 10, 30)     # 盘中
TRADING_WALL_1000 = _wall(2026, 11, 17, 10, 0)      # 盘中
LUNCH_WALL = _wall(2026, 11, 17, 12, 0)             # 午休
AFTER_CLOSE_WALL = _wall(2026, 11, 17, 16, 0)       # 收盘后
WEEKEND_WALL = _wall(2026, 11, 21, 10, 30)          # 周六


def _series(last_hhmm: str, n: int = 5) -> MinuteSeries:
    """构造一条分时序列，最后点指定 HHMM（前面的点顺推）。"""
    pts = []
    for i in range(n):
        hh = int(last_hhmm[:2])
        mm = int(last_hhmm[2:])
        total = hh * 60 + mm - (n - 1 - i)
        pts.append(MinutePoint(hhmm=f"{total // 60:02d}{total % 60:02d}",
                               price=10.0 + i * 0.01, cum_volume=1000 * (i + 1),
                               cum_amount=10000.0 * (i + 1)))
    return MinuteSeries(code="sh600000", date="20261117", points=pts, source="realtime")


# ===========================================================================
# ① 腾讯 L2 解析（真实样本）
# ===========================================================================
class TestTencentParse:
    def test_parse_real_sample(self):
        """真实响应片段应解析出 6 点，首点 0930。"""
        s = TencentMinuteParser.parse(REAL_TENCENT_RAW, "sh600000")
        assert s.n_points == 6
        assert s.points[0].hhmm == "0930"
        assert s.points[0].price == 10.78
        assert s.points[-1].hhmm == "0935"
        assert s.date == "20261117"
        assert s.source == "realtime"

    def test_parse_normalizes_code(self):
        s = TencentMinuteParser.parse(REAL_TENCENT_RAW, "600000.SH")
        assert s.code == "sh600000"
        assert s.n_points == 6

    def test_parse_empty_returns_post_close(self):
        raw = '{"code":0,"msg":"","data":{"sh600000":{"data":{"data":[],"date":"20261117"}}}}'
        s = TencentMinuteParser.parse(raw, "sh600000")
        assert s.n_points == 0
        assert s.source == "post_close"
        assert "空" in (s.degraded_reason or "")

    def test_parse_bad_json_returns_post_close(self):
        s = TencentMinuteParser.parse("not json", "sh600000")
        assert s.n_points == 0
        assert s.source == "post_close"

    def test_parse_error_code_returns_post_close(self):
        s = TencentMinuteParser.parse('{"code":1,"msg":"err","data":{}}', "sh600000")
        assert s.source == "post_close"
        assert "code 非 0" in (s.degraded_reason or "")

    def test_minute_point_math(self):
        assert MinutePoint("0930", 10.0, 1, 1.0).minutes_of_day == 570
        assert MinutePoint("1130", 10.0, 1, 1.0).minutes_of_day == 690
        assert MinutePoint("1300", 10.0, 1, 1.0).minutes_of_day == 780
        assert MinutePoint("1500", 10.0, 1, 1.0).minutes_of_day == 900


# ===========================================================================
# ② N-5 单调时间戳哨兵（停帧判定）
# ===========================================================================
class TestL2Sentinel:
    def test_stall_when_last_lags_two_ticks(self):
        """墙钟 10:30，最后点 10:28 → 落后 2 tick → 判停帧。"""
        s = _series("1028")
        r = L2FreshnessSentinel(stall_ticks=2).check(s, TRADING_WALL_1030)
        assert r.stalled is True
        assert r.lag_ticks == 2
        assert r.in_trading_session is True
        assert r.source_label == "post_close"
        assert "停" in r.reason or "落后" in r.reason

    def test_no_stall_when_one_tick_behind(self):
        """墙钟 10:30，最后点 10:29 → 落后 1 tick < 2 → 正常。"""
        s = _series("1029")
        r = L2FreshnessSentinel(stall_ticks=2).check(s, TRADING_WALL_1030)
        assert r.stalled is False
        assert r.state == "fresh"
        assert r.source_label == "realtime"

    def test_ar037_regression_case(self):
        """裁定 DS-AR-037 §1.2 原文案例：墙钟 15:46，最后点 1530。

        该例在收盘后（15:46 > 15:30 且不在交易时段）→ 应为 post_close 静态态
        （裁定原文：「收盘后回退盘后静态展示本身即 N-5 显式告知态，非静默」）。
        """
        s = _series("1530")
        r = L2FreshnessSentinel().check(s, _wall(2026, 11, 17, 15, 46))
        assert r.in_trading_session is False
        assert r.stalled is False
        assert r.source_label == "post_close"
        assert "非交易时段" in r.reason

    def test_ar037_stall_variant_intraday(self):
        """同一「停 1530 帧」放到 14:30 盘中（若数据异常提前停）→ 判停帧。

        构造：墙钟 14:30（盘中），最后点 11:30（690）→ 落后 150 分钟 → 停帧。
        """
        s = _series("1130")
        r = L2FreshnessSentinel().check(s, _wall(2026, 11, 17, 14, 30))
        assert r.in_trading_session is True
        assert r.stalled is True
        assert r.source_label == "post_close"

    def test_lunch_break_is_post_close_not_stall(self):
        """午休 12:00：最后点 11:30 → 冻结态，判 post_close 而非停帧告警。"""
        s = _series("1130")
        r = L2FreshnessSentinel().check(s, LUNCH_WALL)
        assert r.stalled is False
        assert r.source_label == "post_close"

    def test_after_close_is_post_close(self):
        s = _series("1530")
        r = L2FreshnessSentinel().check(s, AFTER_CLOSE_WALL)
        assert r.stalled is False
        assert r.in_trading_session is False
        assert r.source_label == "post_close"

    def test_weekend_is_post_close(self):
        s = _series("1530")
        r = L2FreshnessSentinel().check(s, WEEKEND_WALL)
        assert r.in_trading_session is False
        assert r.source_label == "post_close"

    def test_opening_grace_suppresses_stall(self):
        """09:31 开盘宽容期内，最后点仍 1530（上一日）不应误判停帧。"""
        s = _series("1530")
        r = L2FreshnessSentinel(grace_minutes=3).check(s, _wall(2026, 11, 17, 9, 31))
        assert r.in_grace is True
        assert r.stalled is False

    def test_future_timestamp_treated_as_stall(self):
        """最后点领先墙钟（时间戳异常）→ 保守判断流，不静默。"""
        s = _series("1100")
        r = L2FreshnessSentinel().check(s, TRADING_WALL_1030)
        assert r.stalled is True
        assert "领先" in r.reason

    def test_empty_series_post_close(self):
        s = MinuteSeries(code="sh600000", date="", points=[], source="post_close")
        r = L2FreshnessSentinel().check(s, TRADING_WALL_1030)
        assert r.stalled is False
        assert r.source_label == "post_close"

    def test_effective_trading_minute_sessions(self):
        assert L2FreshnessSentinel.effective_trading_minute(TRADING_WALL_1030) == 630
        assert L2FreshnessSentinel.effective_trading_minute(LUNCH_WALL) == 690   # 冻结 11:30
        assert L2FreshnessSentinel.effective_trading_minute(AFTER_CLOSE_WALL) is None
        assert L2FreshnessSentinel.effective_trading_minute(WEEKEND_WALL) is None

    def test_stall_ticks_configurable(self):
        s = _series("1025")
        # 落后 5 tick：阈值 2 → 停；阈值 10 → 不停
        assert L2FreshnessSentinel(stall_ticks=2).check(s, TRADING_WALL_1030).stalled is True
        assert L2FreshnessSentinel(stall_ticks=10).check(s, TRADING_WALL_1030).stalled is False


# ===========================================================================
# ④ 范围限定：创/科创未测 → 盘后兜底
# ===========================================================================
class TestL2Scope:
    @pytest.mark.parametrize("code", ["sh600000", "sh601318", "sh603288", "sh605499",
                                      "sz000001", "sz001979", "sz002415", "sz003816"])
    def test_main_board_supported(self, code):
        assert is_l2_supported(code) is True

    @pytest.mark.parametrize("code", ["sz300750", "sz301269", "sh688981", "sh689009"])
    def test_gem_star_unsupported(self, code):
        """创业板 sz30xxxx / 科创板 sh68xxxx 未实测 → 一律不支持（盘后兜底）。"""
        assert is_l2_supported(code) is False
        assert "未实测" in l2_scope_reason(code) or "盘后" in l2_scope_reason(code)

    def test_unknown_prefix_unsupported(self):
        assert is_l2_supported("bj430047") is False

    def test_prefix_constants_disjoint(self):
        """支持白名单与未测名单不得重叠（防配置漂移）。"""
        for sup in L2_SUPPORTED_PREFIXES:
            for unv in L2_UNVERIFIED_PREFIXES:
                assert not sup.startswith(unv) and not unv.startswith(sup)

    def test_normalize_code_variants(self):
        assert normalize_code("sh.600000") == "sh600000"
        assert normalize_code("600000.SH") == "sh600000"
        assert normalize_code("600000") == "sh600000"
        assert normalize_code("000001") == "sz000001"
        assert normalize_code("300750") == "sz300750"
        assert normalize_code("688981") == "sh688981"


# ===========================================================================
# ③ 降级链三级 + 三态标记不混填（service 层集成）
# ===========================================================================
def _make_service(l2_fetcher=None, transport=None):
    from src.data.realtime.transport import RealtimeTransport
    from src.data.realtime.degradation import DegradationManager
    from src.proxy.config_loader import PoolConfig, DomainCfg, HealthCfg, SchedulingCfg
    if transport is None:
        dom = DomainCfg(host="h1", role="realtime", trust_env=False, max_concurrency=5)
        pool = PoolConfig(version="t", domains=[dom], health=HealthCfg(), scheduling=SchedulingCfg())
        transport = RealtimeTransport(pool)
    return RealtimeService(transport, degradation_mgr=DegradationManager(),
                           l2_fetcher=l2_fetcher)


class TestL2DegradationChain:
    def test_l2_realtime_when_fresh(self):
        """盘中 + 数据推进 → source=realtime。"""
        svc = _make_service(l2_fetcher=lambda h, c: REAL_TENCENT_RAW)
        res = svc.fetch_l2_minute("sh600000", wall=TRADING_WALL_1030)
        # 真实样本最后点 0935，墙钟 10:30 → 落后 55 分钟 → 会判停帧
        # 用不含停帧的样本：构造墙钟 09:36 贴近
        res2 = svc.fetch_l2_minute("sh600000", wall=_wall(2026, 11, 17, 9, 36))
        assert res2.scope_ok is True
        assert res2.series.n_points == 6
        assert res2.source == "realtime"

    def test_l2_stall_degrades_to_post_close(self):
        """停帧 → source 降 post_close + 显式降级事件。"""
        svc = _make_service(l2_fetcher=lambda h, c: REAL_TENCENT_RAW)
        res = svc.fetch_l2_minute("sh600000", wall=TRADING_WALL_1030)
        assert res.sentinel.stalled is True
        assert res.series.source == "post_close"
        assert res.degradation_event is not None
        assert "停帧" in res.degradation_event.reason
        assert svc.get_degradation_state().value == "post_close"

    def test_gem_star_goes_post_close_no_request(self):
        """创业板不支持的标的不发请求，直接盘后兜底。"""
        called = {"n": 0}

        def fetcher(h, c):
            called["n"] += 1
            return REAL_TENCENT_RAW

        svc = _make_service(l2_fetcher=fetcher)
        res = svc.fetch_l2_minute("sz300750", wall=TRADING_WALL_1030)
        assert res.scope_ok is False
        assert res.source == "post_close"
        assert called["n"] == 0              # 未发请求（R1 不硬凑）
        assert res.series.n_points == 0

    def test_l2_fetch_error_falls_back_post_close(self):
        def boom(h, c):
            raise RuntimeError("网络断开")

        svc = _make_service(l2_fetcher=boom)
        res = svc.fetch_l2_minute("sh600000", wall=TRADING_WALL_1030)
        assert res.source == "post_close"
        assert res.series.n_points == 0
        assert any("抓取失败" in e for e in res.errors)

    def test_three_state_labels_never_mixed(self):
        """三态标记互斥：每次结果 source 必属三值之一，且不与其它值混填。"""
        valid = {"realtime", "realtime_degraded", "post_close"}
        svc = _make_service(l2_fetcher=lambda h, c: REAL_TENCENT_RAW)
        for wall in (TRADING_WALL_1030, LUNCH_WALL, AFTER_CLOSE_WALL):
            res = svc.fetch_l2_minute("sh600000", wall=wall)
            assert res.source in valid
            if res.series is not None:
                assert res.series.source in valid
                assert res.series.source == res.source

    def test_l1_fallback_marks_approximation(self):
        """L1 快照近似必须标 is_approximation=True，不冒充真实分时。"""
        from src.data.realtime.quote import StockQuote
        svc = _make_service()
        # 让 L1 抓取成功（手工塞 quotes）
        svc._fetch_sina = lambda sess, codes: "x"
        svc._sina_parser.parse = lambda raw: [
            StockQuote(code="sh600000", price=10.9, volume=100, amount=1090.0,
                       timestamp="2026-11-17 10:29:30")
        ]
        res = svc.fetch_l2_fallback_l1("sh600000")
        assert res.series.is_approximation is True
        assert res.source == "realtime_degraded"
        assert res.series.n_points == 1


# ===========================================================================
# ⑤ N-3 多轮回退穷尽 / N-4 阈值校准
# ===========================================================================
class TestN3MultiHostFallback:
    def test_exhausts_all_hosts_before_degrade(self):
        """N-3：首个 host 失败后必须继续试后续 host，全部失败才降级。"""
        from src.data.realtime.transport import RealtimeTransport
        from src.proxy.config_loader import PoolConfig, DomainCfg, HealthCfg, SchedulingCfg

        try_order = []

        class FakeTransport(RealtimeTransport):
            def __init__(self):
                # 不调父类 init，直接注入所需属性
                self._hosts = ["h1", "h2", "h3"]
                self._i = 0
                self.fused = []

            def dispatch(self, req_type="realtime"):
                if self._i < len(self._hosts):
                    h = self._hosts[self._i]
                    self._i += 1
                    try_order.append(h)
                    return h
                return None

            def build_session(self, host):
                return object()

            def fuse(self, host, reason):
                self.fused.append(host)
                return f"[降级]{host}"

        class FailParser:
            def parse(self, raw):
                raise RuntimeError("解析失败")

        svc = RealtimeService(FakeTransport())
        svc._sina_parser = FailParser()
        svc._fetch_sina = lambda sess, codes: "rawtext"

        res = svc.fetch_l1_l3(["sh600000"])
        # 三个 host 应全部被试（穷尽），非只试一个
        assert try_order == ["h1", "h2", "h3"]
        assert res.quotes == []
        assert res.source == "post_close"

    def test_stops_at_first_success(self):
        """第一个 host 成功即停止，不无谓穷尽。"""
        from src.data.realtime.transport import RealtimeTransport
        from src.data.realtime.quote import StockQuote

        try_order = []

        class FakeTransport(RealtimeTransport):
            def __init__(self):
                self._i = 0

            def dispatch(self, req_type="realtime"):
                self._i += 1
                if self._i == 1:
                    try_order.append("h1")
                    return "h1"
                try_order.append("h2")
                return "h2"

            def build_session(self, host):
                return object()

            def fuse(self, host, reason):
                return ""

        class OKParser:
            def parse(self, raw):
                return [StockQuote(code="sh600000", price=10.0, timestamp="2026-11-17 10:29:00")]

        svc = RealtimeService(FakeTransport())
        svc._sina_parser = OKParser()
        svc._fetch_sina = lambda sess, codes: "rawtext"
        res = svc.fetch_l1_l3(["sh600000"])
        assert try_order == ["h1"]
        assert len(res.quotes) == 1


class TestN4Calibration:
    def test_calibration_report_has_evidence(self):
        """N-4：每个阈值必须附实测依据。"""
        rep = calibration_report()
        for k, v in rep.items():
            assert "value" in v
            assert v.get("evidence"), f"{k} 缺实测依据"
            assert len(v["evidence"]) > 10, f"{k} 依据过短"

    def test_calibrated_values_differ_from_framework_defaults(self):
        """至少 4 个阈值偏离框架默认（证明真做了校准，非照抄）。"""
        rep = calibration_report()
        changed = [k for k, v in rep.items()
                   if v.get("framework_default") is not None
                   and v["value"] != v["framework_default"]]
        assert len(changed) >= 4, f"仅 {len(changed)} 个阈值相对默认值有变化：{changed}"

    def test_default_freshness_uses_calibrated(self):
        """服务默认 FreshnessCheck 使用校准值（5.0/15.0），非框架默认 3.0/60.0。"""
        from src.data.realtime.service import RealtimeService
        from src.data.realtime.transport import RealtimeTransport
        from src.proxy.config_loader import PoolConfig, DomainCfg, HealthCfg, SchedulingCfg
        dom = DomainCfg(host="h1", role="realtime", trust_env=False, max_concurrency=1)
        pool = PoolConfig(version="t", domains=[dom], health=HealthCfg(), scheduling=SchedulingCfg())
        svc = RealtimeService(RealtimeTransport(pool))
        assert svc._freshness.fresh_threshold == calibration.FRESH_THRESHOLD_SECONDS == 5.0
        assert svc._freshness.degraded_threshold == calibration.DEGRADED_THRESHOLD_SECONDS == 15.0

    def test_stall_ticks_per_ar037(self):
        """L2 停帧阈值 = 2 tick，与裁定 DS-AR-037 §1.2 明文一致。"""
        assert calibration.L2_STALL_TICKS == 2


# ===========================================================================
# ⑥ 零越界：单源标注 / 不写库 / 不改 indicators
# ===========================================================================
class TestZeroBoundary:
    def test_single_source_note_present(self):
        """L2 单源必须显式标注，禁称双源。"""
        s = MinuteSeries(code="sh600000", date="20261117", points=[], source="realtime")
        assert "单源" in s.single_source_note
        assert "双源" not in s.single_source_note.replace("禁称双源", "")

    def test_no_db_write_in_realtime_modules(self):
        """realtime 模块不含对生产核心表的 SQL 写语句（零写库自证·DS-DE-143 白名单更新）。

        白名单口径：仅允许 src/data/realtime/ 下已批准模块对**实时库独立表**的建表/写入。
        白名单精确到 (模块文件名, 允许的表名)，不整体豁免 realtime 目录。
        任何对 fusiontrader.db 生产核心表的写语句仍须 FAIL（防回归）。
        """
        import ast
        import os
        import re
        base = str(Path(__file__).resolve().parents[1] / "src/data/realtime")

        # DS-DE-143 白名单：已批准的合规写库例外（模块文件名 → 允许的目标表名）
        APPROVED_WRITE_TABLES = {
            "fivelevel_store.py": {"realtime_five_level_snapshot"},  # DS-DE-136 裁定新建的实时库独立表
        }

        write_re = re.compile(
            r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|"
            r"CREATE\s+TABLE|ALTER\s+TABLE|REPLACE\s+INTO)", re.I)

        # 提取 SQL 语句中的目标表名
        table_re = re.compile(
            r"(?:INSERT\s+INTO|CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS|"
            r"CREATE\s+TABLE|DELETE\s+FROM|UPDATE|REPLACE\s+INTO)\s+"
            r"(\w+)", re.I)

        offenders = []
        for fn in sorted(os.listdir(base)):
            if not fn.endswith(".py"):
                continue
            src = open(os.path.join(base, fn), encoding="utf-8").read()
            approved_tables = APPROVED_WRITE_TABLES.get(fn, set())

            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if write_re.search(node.value):
                        # 提取目标表名
                        table_match = table_re.search(node.value)
                        target_table = table_match.group(1).lower() if table_match else None

                        # 白名单检查：已批准模块中的 SQL 语句
                        if fn in APPROVED_WRITE_TABLES:
                            # target_table=None（docstring/注释中的关键字）→ 跳过
                            if target_table is None:
                                continue
                            # 目标表在白名单中 → 跳过
                            if target_table in approved_tables:
                                continue
                            # 目标表不在白名单中 → 仍标记为 offender
                            offenders.append((fn, node.value[:80],
                                              f"target_table={target_table}",
                                              f"approved={sorted(approved_tables)}"))
                        else:
                            # 非白名单模块 → 一律标记
                            offenders.append((fn, node.value[:80],
                                              f"target_table={target_table}"))
        assert not offenders, (
            f"realtime 模块出现对非白名单表的 SQL 写语句（生产核心表或未批准表）：{offenders}"
        )

    def test_no_indicators_import_modification(self):
        """不改 indicators：realtime 模块不得重算指标（仅允许调用 compute_all）。"""
        import os
        base = str(Path(__file__).resolve().parents[1] / "src/data/realtime")
        for fn in sorted(os.listdir(base)):
            if not fn.endswith(".py"):
                continue
            src = open(os.path.join(base, fn), encoding="utf-8").read()
            # 不得出现自写 MA/RSI 等指标计算
            for bad in ("def ma_system", "def macd", "def rsi", "def bollinger"):
                assert bad not in src, f"{fn} 出现指标计算实现（应走 indicators 统一入口）"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])