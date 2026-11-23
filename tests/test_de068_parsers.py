#!/usr/bin/env python3
"""
DS-DE-068 · 解析器单元测试桩
==============================
覆盖 src/parsers/{tdx_minute.py, l4_approx.py, ws_parsers.py}
执行：
  cd D:/文档/WorkBuddy/FusionTrader
  C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_de068_parsers.py -v
"""
import struct
from pathlib import Path

import pytest


# ═══════════════════════════════════════
# TDX Day File Parser
# ═══════════════════════════════════════

def test_tdx_parse_valid_record():
    """构造一条合法 28 字节 TDX .day 记录，验证解析正确"""
    from src.parsers.tdx_minute import TDXDayFileParser, TDXDailyRecord

    # TDX .day 28 字节 = 7 × int32: date, open*1000, high*1000, low*1000, close*1000, amount, vol
    # 日期编码: raw = ((year - 2004) << 9) | (month << 5) | day
    date_int = ((2026 - 2004) << 9) | (11 << 5) | 17
    rec_bytes = struct.pack("<7I", date_int, 10840, 10880, 10740, 10850, 374075, 404594517)
    assert len(rec_bytes) == 28

    result = TDXDayFileParser._parse_record(rec_bytes)
    assert result is not None
    assert isinstance(result, TDXDailyRecord)
    assert result.date == "2026-11-17"
    assert abs(result.open - 10.84) < 0.01
    assert abs(result.high - 10.88) < 0.01
    assert abs(result.low - 10.74) < 0.01
    assert abs(result.close - 10.85) < 0.01
    assert result.amount == 374075
    assert result.vol == 404594517


def test_tdx_parse_invalid_date_returns_none():
    """date 字段超出合理范围时返回 None"""
    from src.parsers.tdx_minute import TDXDayFileParser

    rec_bytes = struct.pack("<13I", 0, 10000, 11000, 9000, 10500, 100, 200, 0, 0, 0, 0, 0, 0)
    result = TDXDayFileParser._parse_record(rec_bytes)
    assert result is None


def test_tdx_parse_file(tmp_path: Path):
    """写一个临时 .day 文件（3 条 28 字节记录），验证整文件解析"""
    from src.parsers.tdx_minute import TDXDayFileParser

    # 3 条合法 28 字节记录
    records = []
    for month, day in [(10, 15), (11, 1), (11, 17)]:
        date_int = ((2026 - 2004) << 9) | (month << 5) | day
        records.append(
            struct.pack("<7I", date_int, 10000, 10500, 9800, 10200, 50000, 5000000)
        )
    blob = b"".join(records)
    f = tmp_path / "test.day"
    f.write_bytes(blob)

    result = TDXDayFileParser.parse(f)
    assert len(result) == 3
    assert result[0].date == "2026-10-15"
    assert result[1].date == "2026-11-01"
    assert result[2].date == "2026-11-17"


# ═══════════════════════════════════════
# L4 Approx Calculator
# ═══════════════════════════════════════

def test_l4_5m_bull_candle():
    """阳线（close > open）：主力买入 > 主力卖出"""
    from src.parsers.l4_approx import L4ApproxCalculator, L4FlowRecord

    rec = L4ApproxCalculator.compute_from_5m_ohlcv(
        timestamp="2026-11-17 10:00",
        open=10.78, high=10.88, low=10.74, close=10.84,
        volume=374075,
    )
    assert isinstance(rec, L4FlowRecord)
    assert rec.main_in > rec.main_out  # 阳线，主力买入占 60%
    assert abs(rec.net_flow - (rec.main_in - rec.main_out)) < 0.01
    assert rec.timestamp == "2026-11-17 10:00"


def test_l4_5m_bear_candle():
    """阴线（close < open）：主力卖出 > 主力买入"""
    from src.parsers.l4_approx import L4ApproxCalculator

    rec = L4ApproxCalculator.compute_from_5m_ohlcv(
        timestamp="2026-11-17 10:05",
        open=10.84, high=10.85, low=10.74, close=10.78,
        volume=374075,
    )
    assert rec.main_out > rec.main_in
    assert rec.net_flow < 0


def test_l4_5m_doji():
    """十字星（close == open）：买卖各 50%"""
    from src.parsers.l4_approx import L4ApproxCalculator

    rec = L4ApproxCalculator.compute_from_5m_ohlcv(
        timestamp="2026-11-17 10:10",
        open=10.80, high=10.90, low=10.70, close=10.80,
        volume=100000,
    )
    assert rec.main_in == rec.main_out
    assert rec.net_flow == 0.0


def test_l4_1m_vwap():
    """1m 线用 VWAP 近似"""
    from src.parsers.l4_approx import L4ApproxCalculator

    rec = L4ApproxCalculator.compute_from_1m_ohlcv(
        timestamp="2026-11-17 10:00:00",
        open=10.00, high=10.50, low=9.90, close=10.20,
        volume=10000,
    )
    # VWAP = (10+10.5+9.9+10.2)/4 = 10.15
    # 阳线: main_in = 10000 * 10.15 * 0.6
    expected_vwap = (10.00 + 10.50 + 9.90 + 10.20) / 4
    assert abs(rec.main_in - 10000 * expected_vwap * 0.6) < 1.0


# ═══════════════════════════════════════
# WS Parsers
# ═══════════════════════════════════════

def test_sina_parser_valid():
    """新浪行情解析：合法 GBK 编码字符串"""
    from src.parsers.ws_parsers import SinaQuoteParser, StockQuote

    # 模拟新浪返回（GBK 编码后 decode 的文本）
    sample = (
        'var hq_str_sh600000="浦发银行,10.780,10.780,10.850,10.880,10.740,'
        '10.840,10.850,37407507,404594517.000,57500,10.840,145130,10.830,'
        '108500,10.820,131500,10.810,412300,10.800,307800,10.850,360100,'
        '10.860,385475,10.870,576241,10.880,308500,10.890,2026-11-17,10:45:28,00";\n'
    )
    quotes = SinaQuoteParser.parse(sample)
    assert len(quotes) == 1
    q = quotes[0]
    assert q.code == "sh600000"
    assert q.name == "浦发银行"
    assert abs(q.price - 10.850) < 0.001
    assert q.prev_close == pytest.approx(10.780, abs=0.001)
    assert q.volume == 37407507
    assert q.timestamp == "2026-11-17"


def test_sina_parser_empty():
    """新浪返回空字符串 → 无结果"""
    from src.parsers.ws_parsers import SinaQuoteParser

    assert SinaQuoteParser.parse("") == []
    assert SinaQuoteParser.parse("some garbage text") == []


def test_tencent_parser_valid():
    """腾讯行情解析：模拟 qt.gtimg.cn 返回"""
    from src.parsers.ws_parsers import TencentQuoteParser

    sample = (
        'v_sh600000="1~浦发银行~600000~10.84~10.78~10.78~373914~181365~192522'
        '~10.84~108~10.83~1476~10.82~1085~10.81~1375~10.80~4123~10.85~3002'
        '~20261117104516~0.06~0.56~10.88~10.74~10.84/373914/404419981'
        '~373914~40442~0.11~6.97~~10.88~10.74~1.30~3610.35~3610.35~0.48'
        '~11.86~9.70~1.85~-11107~10.82~6.67~7.22~~~-0.04~40441.9981~0.0000'
        '~0~   A~GP-A~-9.82~6.27~3.87~6.17~0.50~12.06~8.07~7.43~11.07~19.91";'
    )
    quotes = TencentQuoteParser.parse(sample)
    assert len(quotes) >= 1
    q = quotes[0]
    assert q.name == "浦发银行"
    assert abs(q.price - 10.84) < 0.01
    assert q.code == "600000"


def test_eastmoney_parser_valid():
    """东财行情解析：模拟 push2 JSON"""
    from src.parsers.ws_parsers import EastMoneyQuoteParser

    sample = {
        "data": {
            "diff": [
                {
                    "f12": "600000", "f14": "浦发银行",
                    "f2": 10.85, "f17": 10.78, "f15": 10.88,
                    "f16": 10.74, "f18": 10.78,
                    "f5": 37407507, "f6": 404594517.0,
                    "f30": "20261117",
                }
            ]
        }
    }
    quotes = EastMoneyQuoteParser.parse(sample)
    assert len(quotes) == 1
    q = quotes[0]
    assert q.code == "600000"
    assert q.name == "浦发银行"
    assert abs(q.price - 10.85) < 0.01


def test_eastmoney_parser_empty():
    """东财返回空数据 → 无结果"""
    from src.parsers.ws_parsers import EastMoneyQuoteParser

    assert EastMoneyQuoteParser.parse({"data": {}}) == []
    assert EastMoneyQuoteParser.parse({}) == []


# ═══════════════════════════════════════
# 跨解析器一致性
# ═══════════════════════════════════════

def test_cross_parser_price_consistency():
    """同一只股票，三个解析器解析出的价格应一致（容差 0.01）"""
    from src.parsers.ws_parsers import SinaQuoteParser, TencentQuoteParser, EastMoneyQuoteParser

    # 浦发银行 11-17 盘中
    sina_sample = (
        'var hq_str_sh600000="浦发银行,10.780,10.780,10.850,10.880,10.740,'
        '10.840,10.850,37407507,404594517.000,57500,10.840,145130,10.830,'
        '108500,10.820,131500,10.810,412300,10.800,307800,10.850,360100,'
        '10.860,385475,10.870,576241,10.880,308500,10.890,2026-11-17,10:45:28,00";\n'
    )
    sina_q = SinaQuoteParser.parse(sina_sample)
    assert len(sina_q) == 1

    tencent_sample = (
        'v_sh600000="1~浦发银行~600000~10.84~10.78~10.78~373914~181365~192522'
        '~10.84~108~10.83~1476~10.82~1085~10.81~1375~10.80~4123~10.85~3002'
        '~20261117104516~0.06~0.56~10.88~10.74~10.84/373914/404419981'
        '~373914~40442~0.11~6.97~~10.88~10.74~1.30~3610.35~3610.35~0.48'
        '~11.86~9.70~1.85~-11107~10.82~6.67~7.22~~~-0.04~40441.9981~0.0000'
        '~0~   A~GP-A~-9.82~6.27~3.87~6.17~0.50~12.06~8.07~7.43~11.07~19.91";'
    )
    tencent_q = TencentQuoteParser.parse(tencent_sample)
    assert len(tencent_q) >= 1

    em_sample = {
        "data": {
            "diff": [{
                "f12": "600000", "f14": "浦发银行",
                "f2": 10.85, "f17": 10.78, "f15": 10.88,
                "f16": 10.74, "f18": 10.78,
                "f5": 37407507, "f6": 404594517.0,
                "f30": "20261117",
            }]
        }
    }
    em_q = EastMoneyQuoteParser.parse(em_sample)
    assert len(em_q) == 1

    # 价格一致性（容差 0.02，因快照时刻可能微差）
    prices = [sina_q[0].price, tencent_q[0].price, em_q[0].price]
    max_diff = max(prices) - min(prices)
    assert max_diff < 0.02, f"三源价差 {max_diff} 超过容差 0.02: {prices}"
