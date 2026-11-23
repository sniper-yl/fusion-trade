"""TDX 本地日线/分钟线文件解析器"""
import struct
from pathlib import Path
from typing import List, Tuple, Optional
import dataclasses

@dataclasses.dataclass
class TDXDailyRecord:
    """TDX .day 文件记录（28 字节/条 = 7 × int32）"""
    date: str
    open: float
    high: float
    low: float
    close: float
    amount: int
    vol: int

class TDXDayFileParser:
    """解析 TDX .day 日线文件（28 字节记录：date, open, high, low, close, amount, vol）"""

    RECORD_SIZE = 28  # bytes (7 × int32)

    @classmethod
    def parse(cls, file_path: Path) -> List[TDXDailyRecord]:
        """解析整个 .day 文件"""
        with open(file_path, "rb") as f:
            data = f.read()
        records = []
        for i in range(0, len(data), cls.RECORD_SIZE):
            chunk = data[i:i + cls.RECORD_SIZE]
            if len(chunk) < cls.RECORD_SIZE:
                break
            rec = cls._parse_record(chunk)
            if rec:
                records.append(rec)
        return records

    @classmethod
    def _parse_record(cls, chunk: bytes) -> Optional[TDXDailyRecord]:
        """解析单条 28 字节记录（7 × int32）"""
        if len(chunk) < 28:
            return None
        vals = struct.unpack("<7I", chunk[:28])
        date_int = vals[0]
        # TDX 日期编码：raw = ((year - 2004) << 9) | (month << 5) | day
        year = (date_int >> 9) + 2004
        month = (date_int >> 5) & 0x1F
        day = date_int & 0x1F
        if year < 1990 or year > 2100 or month < 1 or month > 12 or day < 1 or day > 31:
            return None
        return TDXDailyRecord(
            date=f"{year:04d}-{month:02d}-{day:02d}",
            open=vals[1] / 1000,
            high=vals[2] / 1000,
            low=vals[3] / 1000,
            close=vals[4] / 1000,
            amount=vals[5],
            vol=vals[6],
        )


# ── 单元测试桩 ──
if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        records = TDXDayFileParser.parse(path)
        print(f"Parsed {len(records)} records from {path}")
        for r in records[:5]:
            print(r)
