"""DS-DE-136 块D 单测：L3 五档盘口（≥6 用例）。

用例清单：
  1. StockQuote 五档字段可构造（16 新字段 + 4 旧字段）
  2. StockQuote to_dict 五档完整输出（31 字段）
  3. 腾讯五档解析（真实响应 fixture）
  4. 新浪五档解析（真实响应 fixture，量按股）
  5. 通达信五档解析（BspInfo payload）
  6. sanity 断言：档序递减（bid）/递增（ask）/bid1<=ask1
  7. sanity 违规：档序错乱被检出
  8. 三源字段对齐：同票三源 bid1/ask1 价量一致（600000 fixture）

运行：python -m pytest tests/test_l3_five_level.py -v
"""
import json
import sys
from pathlib import Path

import pytest

from _repo import REPO_ROOT

ROOT = REPO_ROOT
sys.path.insert(0, str(ROOT))

from src.data.realtime.quote import StockQuote, QuoteSource
from src.data.realtime.fivelevel import (
    parse_tencent_five_level,
    parse_sina_five_level,
    parse_tdx_five_level,
    check_five_level_sanity,
    FiveLevelResult,
)

# ----------------------------------------------------------------------
# fixtures（真实采集响应，DS-DE-136 dry-run 实测）
# ----------------------------------------------------------------------
TENCENT_FIXTURE = (
    'v_sh600000="1~浦发银行~600000~10.87~10.70~10.68~1018667~108016179~144913~'
    '10.86~493~10.85~402~10.83~25~10.81~17~10.80~239~'
    '10.87~1439~10.88~5978~10.89~3417~10.90~8365~10.91~1397~'
    '~~20261120153002~-0.18~-1.62~11.77~9.63~10.87~10.87~10.88~10.88~'
    '1018667~1080161790~0.30~10.71~10.87~0~10.88~6.69~3.86~~~0~2~4294966518";'
)

SINA_FIXTURE = (
    'var hq_str_sh600000="浦发银行,10.68,10.70,10.88,10.60,10.87,10.86,10.87,'
    '1008667,1080161790,49300,10.86,40200,10.85,2500,10.83,1700,10.81,23900,10.80,'
    '143872,10.87,597828,10.88,341700,10.89,836543,10.90,139700,10.91,'
    '2026-11-20,15:30:02,00";'
)

TDX_FIXTURE = {
    "HQInfo": {
        "HQDate": "20261120", "HQTime": "153002",
        "Close": 10.70, "Open": 10.68, "MaxP": 10.88, "MinP": 10.60,
        "Now": 10.87, "Volume": "1008667", "Amount": 1080161790,
    },
    "BaseInfo": {"Setcode": 1, "Code": "600000", "Name": "浦发银行"},
    "BspInfo": [
        {"BuyP": 10.86, "SellP": 10.87, "BuyV": "493", "SellV": "1439"},
        {"BuyP": 10.85, "SellP": 10.88, "BuyV": "402", "SellV": "5978"},
        {"BuyP": 10.83, "SellP": 10.89, "BuyV": "25", "SellV": "3417"},
        {"BuyP": 10.81, "SellP": 10.90, "BuyV": "17", "SellV": "8365"},
        {"BuyP": 10.80, "SellP": 10.91, "BuyV": "239", "SellV": "1397"},
    ],
}


# ----------------------------------------------------------------------
# 用例 1：StockQuote 五档字段可构造（块 A）
# ----------------------------------------------------------------------
def test_stockquote_five_level_fields():
    q = StockQuote(
        code="sh600000", name="浦发银行", price=10.87,
        bid1_price=10.86, bid1_volume=493, ask1_price=10.87, ask1_volume=1439,
        bid2_price=10.85, bid2_volume=402,
        bid3_price=10.83, bid3_volume=25,
        bid4_price=10.81, bid4_volume=17,
        bid5_price=10.80, bid5_volume=239,
        ask2_price=10.88, ask2_volume=5978,
        ask3_price=10.89, ask3_volume=3417,
        ask4_price=10.90, ask4_volume=8365,
        ask5_price=10.91, ask5_volume=1397,
    )
    # 新增 16 字段值正确
    assert q.bid2_price == 10.85
    assert q.bid5_volume == 239
    assert q.ask5_price == 10.91
    assert q.ask5_volume == 1397
    # 旧字段保留
    assert q.bid1_price == 10.86
    assert q.ask1_volume == 1439
    # source 口径不变
    assert q.source == QuoteSource.REALTIME.value


# ----------------------------------------------------------------------
# 用例 2：to_dict 五档完整输出
# ----------------------------------------------------------------------
def test_stockquote_to_dict_five_level():
    q = StockQuote(
        code="sh600000",
        bid1_price=10.86, bid1_volume=493, ask1_price=10.87, ask1_volume=1439,
        bid2_price=10.85, bid2_volume=402,
        bid3_price=10.83, bid3_volume=25,
        bid4_price=10.81, bid4_volume=17,
        bid5_price=10.80, bid5_volume=239,
        ask2_price=10.88, ask2_volume=5978,
        ask3_price=10.89, ask3_volume=3417,
        ask4_price=10.90, ask4_volume=8365,
        ask5_price=10.91, ask5_volume=1397,
    )
    d = q.to_dict()
    # 31 字段 = 原有15 + 五档新增16
    assert len(d) == 31
    # 16 个五档字段均在
    for f in [
        "bid1_price", "bid1_volume", "bid2_price", "bid2_volume",
        "bid3_price", "bid3_volume", "bid4_price", "bid4_volume",
        "bid5_price", "bid5_volume", "ask1_price", "ask1_volume",
        "ask2_price", "ask2_volume", "ask3_price", "ask3_volume",
        "ask4_price", "ask4_volume", "ask5_price", "ask5_volume",
    ]:
        assert f in d, f"to_dict 缺 {f}"


# ----------------------------------------------------------------------
# 用例 3：腾讯五档解析（真实响应 fixture）
# ----------------------------------------------------------------------
def test_parse_tencent_five_level():
    results = parse_tencent_five_level(TENCENT_FIXTURE)
    assert len(results) == 1
    r = results[0]
    assert r.ok
    assert r.vendor == "tencent"
    assert r.volume_unit == "hand"
    q = r.quote
    assert q.code == "600000"
    assert q.bid1_price == pytest.approx(10.86)
    assert q.bid1_volume == 493
    assert q.ask1_price == pytest.approx(10.87)
    assert q.ask1_volume == 1439
    assert q.bid5_price == pytest.approx(10.80)
    assert q.ask5_price == pytest.approx(10.91)
    assert r.sanity_pass


# ----------------------------------------------------------------------
# 用例 4：新浪五档解析（真实响应 fixture，量按股）
# ----------------------------------------------------------------------
def test_parse_sina_five_level():
    results = parse_sina_five_level(SINA_FIXTURE)
    assert len(results) == 1
    r = results[0]
    assert r.ok
    assert r.vendor == "sina"
    assert r.volume_unit == "share"  # 新浪量按股
    q = r.quote
    assert q.code == "600000"
    assert q.bid1_price == pytest.approx(10.86)
    assert q.bid1_volume == 49300  # 新浪按股
    assert q.ask1_price == pytest.approx(10.87)
    assert q.ask1_volume == 143872
    assert r.sanity_pass


# ----------------------------------------------------------------------
# 用例 5：通达信五档解析（BspInfo payload）
# ----------------------------------------------------------------------
def test_parse_tdx_five_level():
    r = parse_tdx_five_level(TDX_FIXTURE, "sh600000")
    assert r.ok
    assert r.vendor == "tdx"
    assert r.volume_unit == "hand"
    q = r.quote
    assert q.code == "sh600000"
    assert q.bid1_price == pytest.approx(10.86)
    assert q.bid1_volume == 493
    assert q.ask5_price == pytest.approx(10.91)
    assert r.sanity_pass


# ----------------------------------------------------------------------
# 用例 6：sanity 断言——正确档序全通过
# ----------------------------------------------------------------------
def test_sanity_pass_correct_order():
    q = StockQuote(
        code="t",
        bid1_price=10.86, bid2_price=10.85, bid3_price=10.83, bid4_price=10.81, bid5_price=10.80,
        ask1_price=10.87, ask2_price=10.88, ask3_price=10.89, ask4_price=10.90, ask5_price=10.91,
    )
    ok, violations = check_five_level_sanity(q)
    assert ok
    assert violations == []


# ----------------------------------------------------------------------
# 用例 7：sanity 违规——档序错乱被检出
# ----------------------------------------------------------------------
def test_sanity_catch_wrong_order():
    # bid3 > bid2（买档应递减，这里递增了）→ 应被检出
    q = StockQuote(
        code="t",
        bid1_price=10.86, bid2_price=10.85, bid3_price=10.90, bid4_price=10.81, bid5_price=10.80,
        ask1_price=10.87,
    )
    ok, violations = check_five_level_sanity(q)
    assert not ok
    assert any("bid3" in v for v in violations)

    # bid1 > ask1（买一>卖一，异常）
    q2 = StockQuote(code="t2", bid1_price=11.00, ask1_price=10.50)
    ok2, v2 = check_five_level_sanity(q2)
    assert not ok2
    assert any("bid1" in v for v in v2)


# ----------------------------------------------------------------------
# 用例 8：三源字段对齐——同票三源 bid1 价量一致（600000 fixture）
# ----------------------------------------------------------------------
def test_three_source_bid1_consistency():
    tencent_r = parse_tencent_five_level(TENCENT_FIXTURE)[0]
    sina_r = parse_sina_five_level(SINA_FIXTURE)[0]
    tdx_r = parse_tdx_five_level(TDX_FIXTURE, "sh600000")

    qt = tencent_r.quote
    qs = sina_r.quote
    qd = tdx_r.quote

    # 三源 bid1 价格一致（腾讯/tdx/新浪同一价位 10.86）
    assert qt.bid1_price == pytest.approx(qd.bid1_price, abs=0.001)
    assert qt.bid1_price == pytest.approx(qs.bid1_price, abs=0.001)
    # 三源 ask1 价格一致
    assert qt.ask1_price == pytest.approx(qd.ask1_price, abs=0.001)
    assert qt.ask1_price == pytest.approx(qs.ask1_price, abs=0.001)
    # 三源 bid1 量：腾讯/tdx 按手（493），新浪按股（49300），比值=100
    assert qt.bid1_volume == qd.bid1_volume  # 腾讯/tdx 同按手
    assert qs.bid1_volume == qt.bid1_volume * 100  # 新浪股=手×100


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
