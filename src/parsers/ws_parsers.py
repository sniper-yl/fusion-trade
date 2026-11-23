"""WebSocket/HTTP 行情源解析器"""
import json
import re
import dataclasses
from typing import Dict, List, Optional


@dataclasses.dataclass
class StockQuote:
    """通用行情记录"""
    code: str
    name: str
    price: float
    open: float
    high: float
    low: float
    prev_close: float
    volume: int
    amount: float
    timestamp: str

class SinaQuoteParser:
    """解析新浪行情接口返回（GBK 编码，逗号分隔）"""

    @staticmethod
    def parse(response_text: str) -> List[StockQuote]:
        """新浪格式：var hq_str_sh600000="浦发银行,price,open,high,low,...";"""
        quotes = []
        # 匹配 var hq_str_XXXX="data";
        pattern = r'var\s+hq_str_(\w+)="([^"]+)"'
        matches = re.findall(pattern, response_text)
        for code, data in matches:
            fields = data.split(",")
            if len(fields) < 32:
                continue
            try:
                q = StockQuote(
                    code=code,
                    name=fields[0],
                    price=float(fields[3]) if fields[3] else 0,
                    open=float(fields[1]) if fields[1] else 0,
                    high=float(fields[4]) if fields[4] else 0,
                    low=float(fields[5]) if fields[5] else 0,
                    prev_close=float(fields[2]) if fields[2] else 0,
                    volume=int(fields[8]) if fields[8] else 0,
                    amount=float(fields[9]) if fields[9] else 0,
                    timestamp=fields[30] if len(fields) > 30 else "",
                )
                quotes.append(q)
            except (ValueError, IndexError):
                continue
        return quotes


class TencentQuoteParser:
    """解析腾讯行情接口返回"""

    @staticmethod
    def parse(response_text: str) -> List[StockQuote]:
        """腾讯格式：v_sh600000="1~浦发银行~600000~price~prev_close~open~vol~...";"""
        quotes = []
        pattern = r'v_\w+="([^"]+)"'
        matches = re.findall(pattern, response_text)
        for data in matches:
            fields = data.split("~")
            if len(fields) < 35:
                continue
            try:
                q = StockQuote(
                    code=fields[2] if len(fields) > 2 else "",
                    name=fields[1] if len(fields) > 1 else "",
                    price=float(fields[3]) if fields[3] else 0,
                    open=float(fields[5]) if fields[5] else 0,
                    high=float(fields[4]) if fields[4] else 0,
                    low=float(fields[6]) if fields[6] else 0,
                    prev_close=float(fields[4]) if fields[4] else 0,
                    volume=int(fields[6]) if fields[6] else 0,
                    amount=float(fields[7]) if fields[7] else 0,
                    timestamp=fields[31] if len(fields) > 31 else "",
                )
                quotes.append(q)
            except (ValueError, IndexError):
                continue
        return quotes


class EastMoneyQuoteParser:
    """解析东方财富行情 API 返回（JSON）"""

    @staticmethod
    def parse(json_data: Dict) -> List[StockQuote]:
        quotes = []
        diff = json_data.get("data", {}).get("diff", [])
        if isinstance(diff, dict):
            diff = [diff]
        for item in diff:
            try:
                q = StockQuote(
                    code=item.get("f12", ""),
                    name=item.get("f14", ""),
                    price=float(item.get("f2", 0)),
                    open=float(item.get("f17", 0)),
                    high=float(item.get("f15", 0)),
                    low=float(item.get("f16", 0)),
                    prev_close=float(item.get("f18", 0)),
                    volume=int(item.get("f5", 0)),
                    amount=float(item.get("f6", 0)),
                    timestamp=item.get("f30", ""),
                )
                quotes.append(q)
            except (ValueError, TypeError):
                continue
        return quotes
