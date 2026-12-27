"""DS-DEV-012 · L2 主板分时激活测试（fetch_l2_timeseries + /api/realtime/l2）。

覆盖六例：
  ① 沪深主板 → fetch_l2_timeseries 返回腾讯分时（source=realtime）
  ② 创业板 sz30 / 科创板 sh68 → 降级 source=post_close + 显式 reason，且**不发请求**
  ③ 未知前缀（北交所）→ 盘后兜底
  ④ 单源如实标注（仅腾讯单源，禁称双源）
  ⑤ /api/realtime/l2 路由暴露（FastAPI TestClient，主板/降级两分支）
  ⑥ 零写库 + 单源标注（自证：web/server.py 路由无 SQL 写语句）
"""
from __future__ import annotations

import ast
import os
import re
import sys
from datetime import datetime

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.realtime.service import RealtimeService
from src.data.realtime.transport import RealtimeTransport
from src.data.realtime.degradation import DegradationManager
from src.proxy.config_loader import PoolConfig, DomainCfg, HealthCfg, SchedulingCfg

# 盘中墙钟（2026-11-17 周二），用于非宽容期判定
TRADING_WALL = datetime(2026, 11, 17, 9, 36)

# ar037 实测腾讯分时样本片段（6 点 0930→0935）
REAL_TENCENT_RAW = (
    '{"code":0,"msg":"","data":{"sh600000":{"data":{"data":['
    '"0930 10.78 9402 10135356.00","0931 10.75 53293 57513208.54",'
    '"0932 10.82 63920 68969035.53","0933 10.79 72249 77975398.55",'
    '"0934 10.79 78385 84588557.54","0935 10.79 84415 91096849.54"],'
    '"date":"20261117"},"qt":{}}}}'
)


def _make_service(l2_fetcher=None):
    dom = DomainCfg(host="h1", role="realtime", trust_env=False, max_concurrency=5)
    pool = PoolConfig(version="t", domains=[dom], health=HealthCfg(), scheduling=SchedulingCfg())
    return RealtimeService(RealtimeTransport(pool),
                           degradation_mgr=DegradationManager(),
                           l2_fetcher=l2_fetcher)


def _tencent_raw_for(code: str) -> str:
    """按请求 code 生成含该 code 数据节点的腾讯分时样本（供 mock fetcher 用）。"""
    c = code.lower().replace(".", "").replace("_", "")
    if not c.startswith(("sh", "sz")):
        c = ("sh" if c[0] in ("6", "9") else "sz") + c
    rows = '","'.join(
        f"09{30+i:02d} {10.78+i*0.01:.2f} {9402*(i+1)} {10135356.0*(i+1):.2f}"
        for i in range(6))
    return ('{"code":0,"msg":"","data":{"' + c + '":{"data":{"data":["'
            + rows + '"],"date":"20261117"},"qt":{}}}}')


# ===========================================================================
# ① 沪深主板 → 腾讯分时
# ===========================================================================
def test_01_main_board_returns_tencent_series():
    """沪深主板标的 → fetch_l2_timeseries 返回腾讯分时，source=realtime。"""
    svc = _make_service(l2_fetcher=lambda h, c: _tencent_raw_for(c))
    res = svc.fetch_l2_timeseries("sh600000", wall=TRADING_WALL)
    assert res.scope_ok is True
    assert res.series.n_points == 6
    assert res.series.points[0].hhmm == "0930"
    assert res.source == "realtime"
    assert res.series.source == "realtime"


def test_01b_shenzhen_main_board_returns_realtime():
    """深市主板 sz000001 → 同样走腾讯分时 realtime。"""
    svc = _make_service(l2_fetcher=lambda h, c: _tencent_raw_for(c))
    res = svc.fetch_l2_timeseries("sz000001", wall=TRADING_WALL)
    assert res.scope_ok is True
    assert res.series.n_points == 6
    assert res.source == "realtime"


# ===========================================================================
# ② 创/科创 → 降级 post_close，不发请求
# ===========================================================================
def test_02_gem_star_degrade_post_close_no_request():
    """创业板 sz30 / 科创板 sh68 → 降级 post_close + 显式 reason，不发请求。"""
    called = {"n": 0}

    def fetcher(h, c):
        called["n"] += 1
        return REAL_TENCENT_RAW

    svc = _make_service(l2_fetcher=fetcher)
    for code in ("sz300750", "sh688981"):
        res = svc.fetch_l2_timeseries(code, wall=TRADING_WALL)
        assert res.scope_ok is False, code
        assert res.source == "post_close", code
        assert res.series.n_points == 0
        assert res.series.degraded_reason, f"{code} 缺 degraded_reason"
    assert called["n"] == 0, "不支持的标的竟发了请求（R1 不硬凑）"


# ===========================================================================
# ③ 未知前缀（北交所）→ 盘后兜底
# ===========================================================================
def test_03_unknown_prefix_falls_back():
    """北交所 bj / 未知前缀 → 不支持，盘后兜底。"""
    svc = _make_service(l2_fetcher=lambda h, c: REAL_TENCENT_RAW)
    res = svc.fetch_l2_timeseries("bj430047", wall=TRADING_WALL)
    assert res.scope_ok is False
    assert res.source == "post_close"
    assert res.series.n_points == 0


# ===========================================================================
# ④ 单源如实标注（禁称双源）
# ===========================================================================
def test_04_single_source_note_never_claims_dual():
    """L2 单源标注必须显式，且不得出现"双源"主张（PM-088）。"""
    svc = _make_service(l2_fetcher=lambda h, c: REAL_TENCENT_RAW)
    res = svc.fetch_l2_timeseries("sh600000", wall=TRADING_WALL)
    note = res.series.single_source_note
    assert "单源" in note
    # 去掉"禁称双源"的否定表述后，不得残留任何"双源"主张
    assert "双源" not in note.replace("禁称双源", "")


# ===========================================================================
# ⑤ /api/realtime/l2 路由暴露（主板 + 降级两分支）
# ===========================================================================
def test_05_api_realtime_l2_route():
    """FastAPI 路由 /api/realtime/l2?code= 暴露，主板返回点、降级返回 post_close。"""
    from fastapi.testclient import TestClient
    import web.server as server

    # 注入 mock service，避免真实网络（零外部依赖、零写库）
    class FakeSeries:
        code = "sh600000"; date = "20261117"; n_points = 2
        points = [type("P", (), {"hhmm": "0930", "price": 10.78,
                                  "cum_volume": 9402, "cum_amount": 10135356.0})()]
        source = "realtime"; source_name = "tencent_minute"
        degraded_reason = None; is_approximation = False
        single_source_note = "L2 仅腾讯单源（未经第二源交叉验证，禁称双源）"

    class FakeRes:
        series = FakeSeries(); source = "realtime"; scope_ok = True; errors = []

    class FakeSvc:
        def fetch_l2_timeseries(self, code, wall=None):
            return FakeRes()

    server._l2_service = FakeSvc()
    client = TestClient(server.app)

    r = client.get("/api/realtime/l2", params={"code": "sh600000"})
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "realtime"
    assert body["n_points"] == 2
    assert body["points"][0]["hhmm"] == "0930"
    assert "单源" in body["single_source_note"]

    # 降级分支：创业板 → post_close
    class FakeDegSeries(FakeSeries):
        code = "sz300750"; n_points = 0; points = []
        source = "post_close"; degraded_reason = "创业板（sz30xxxx）L2 端点未实测"

    class FakeDegRes:
        series = FakeDegSeries(); source = "post_close"; scope_ok = False; errors = []

    class FakeDegSvc:
        def fetch_l2_timeseries(self, code, wall=None):
            return FakeDegRes()

    server._l2_service = FakeDegSvc()
    r2 = client.get("/api/realtime/l2", params={"code": "sz300750"})
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["source"] == "post_close"
    assert b2["scope_ok"] is False
    assert "未实测" in b2["degraded_reason"]
    server._l2_service = None   # 还原，避免污染其它测试


# ===========================================================================
# ⑥ 零写库自证（路由层无 SQL 写语句）
# ===========================================================================
def test_06_api_route_zero_db_write():
    """web/server.py 的 /api/realtime/l2 路由不写任何库（零写库自证）。"""
    src = open(Path(__file__).resolve().parents[1] / "web/server.py", encoding="utf-8").read()
    # 抽出 realtime_l2 函数体
    start = src.find("def realtime_l2(")
    assert start != -1, "未找到 realtime_l2 路由"
    nxt = src.find("\n@app.", start)
    body = src[start:nxt if nxt != -1 else len(src)]
    write_re = re.compile(
        r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|"
        r"CREATE\s+TABLE|ALTER\s+TABLE|REPLACE\s+INTO|\.commit\(\)|executemany)", re.I)
    assert not write_re.search(body), "realtime_l2 路由出现 SQL 写语句"
    # 不造数：降级必须显式 reason，不得静默填充
    assert "degraded_reason" in body


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
