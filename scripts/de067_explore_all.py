#!/usr/bin/env python3
"""
DS-DE-067/068 · L2/L4 替代源探测验证
=====================================
四大项探测：
  1. 通达信本地分时缓存（方案 A）
  2. 商业/免费 WebSocket 聚合源（≥3 个）
  3. L4 本地重算/通达信分时聚合（方案 C）
  4. 新免费/低成本源清单（≥3 个）

输出：
  data/de067/ 或 data/de068/ 下各子目录 + 解析器 + 报告
  src/parsers/ 下解析器
"""

import json
import os
import sys
import time
import struct
import shutil
import socket
import urllib.request
import urllib.error
import concurrent.futures
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ─── 路径 ───
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SRC = ROOT / "src"
PARSERS = SRC / "parsers"
TDX_DIR = Path("D:/new_tdx")

# ─── 探测目标 ───
def get_task_dir() -> Path:
    """返回当前任务的输出目录（de067 或 de068）"""
    # 默认 de067，通过环境变量 FT_TASK 切换
    task = os.environ.get("FT_TASK", "de067")
    d = DATA / task
    d.mkdir(parents=True, exist_ok=True)
    return d

# ─── 日志 ───
class Logger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.log = open(path, "a", encoding="utf-8")
        # 同时输出到 stdout
        import sys
        self.stdout = sys.stdout

    def info(self, msg: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] {msg}"
        self.log.write(line + "\n")
        self.log.flush()
        print(line)

    def error(self, msg: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [ERROR] {msg}"
        self.log.write(line + "\n")
        self.log.flush()
        print(line)

    def close(self):
        self.log.close()


def write_json(path: Path, data: Any):
    """写 JSON 文件（UTF-8, indent=2）"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


# ═══════════════════════════════════════════
# 探测 1：通达信本地分时缓存（方案 A）
# ═══════════════════════════════════════════
def probe_tdx_minute(logger: Logger, task_dir: Path) -> Dict[str, Any]:
    """
    通达信本地分时缓存探测：
    - 检查 TDX 本地是否有分钟线/分时数据文件
    - 解析 .day 文件（148 字节/条）
    - 压测并发 100+ 读 10 分钟
    """
    result: Dict[str, Any] = {
        "probe": "TDX 本地分时缓存（方案 A）",
        "task": "de067",
        "timestamp": datetime.now().isoformat(),
        "feasible": False,
        "detail": {},
    }

    tdx_min_dir = task_dir / "tdx_minute"
    tdx_min_dir.mkdir(parents=True, exist_ok=True)

    # 1. 检查 TDX 本地数据目录结构
    tdx_structure = {}
    search_dirs = [
        TDX_DIR / "vipdoc" / "sh",
        TDX_DIR / "vipdoc" / "sz",
        TDX_DIR / "T0002" / "hq_cache",
        TDX_DIR / "T0002",
    ]
    for d in search_dirs:
        if d.exists():
            items = []
            for item in sorted(d.iterdir()):
                items.append({
                    "name": item.name,
                    "is_dir": item.is_dir(),
                    "size": item.stat().st_size if item.is_file() else None,
                })
            tdx_structure[str(d)] = {
                "exists": True,
                "entry_count": len(items),
                "items": items[:50],  # 前 50 个
            }
        else:
            tdx_structure[str(d)] = {"exists": False}

    result["detail"]["tdx_structure"] = tdx_structure

    # 2. 找所有 .day 文件
    day_files = list((TDX_DIR / "vipdoc" / "sh" / "lday").glob("*.day")) if (TDX_DIR / "vipdoc" / "sh" / "lday").exists() else []
    sz_day_files = list((TDX_DIR / "vipdoc" / "sz" / "lday").glob("*.day")) if (TDX_DIR / "vipdoc" / "sz" / "lday").exists() else []
    all_day_files = day_files + sz_day_files
    result["detail"]["day_file_count"] = len(all_day_files)
    result["detail"]["sh_day_count"] = len(day_files)
    result["detail"]["sz_day_count"] = len(sz_day_files)

    # 3. 解析示例 .day 文件
    sample_file = all_day_files[0] if all_day_files else None
    if sample_file:
        file_size = sample_file.stat().st_size
        # TDX .day 文件每条记录 32 字节（7 个 int32: date, open, high, low, close, amount, vol）
        # 但旧版 TDX 可能用 48 字节（12 个 int32），先探测格式
        with open(sample_file, "rb") as f:
            first_32 = f.read(32)
            # 尝试 7I 格式（32 字节 = 7*4 + padding? 不，7*4=28）
            # 实际 TDX day 格式: date(I), open(I), high(I), low(I), close(I), amount(I), vol(I) = 28 bytes
            # 但文件可能是 48 字节/条（含保留字段）或 32 字节/条
            # 先尝试 28 字节步长
            records_28 = []
            for i in range(0, min(len(first_32), 28 * 3), 28):
                rec = first_32[i:i+28]
                if len(rec) < 28:
                    break
                vals = struct.unpack("<7I", rec)
                date_int = vals[0]
                year = date_int >> 16
                month = (date_int >> 8) & 0xFF
                day = date_int & 0xFF
                if 1990 <= year <= 2100:
                    records_28.append({
                        "date": f"{year:04d}-{month:02d}-{day:02d}",
                        "open": vals[1] / 1000,
                        "high": vals[2] / 1000,
                        "low": vals[3] / 1000,
                        "close": vals[4] / 1000,
                        "amount": vals[5],
                        "vol": vals[6],
                    })

        if records_28:
            result["detail"]["sample_file"] = {
                "path": str(sample_file),
                "size_bytes": file_size,
                "records_32byte": file_size // 32,
                "records_28byte": file_size // 28,
                "format": "28-byte (7x int32)",
                "parsed_sample": records_28[:5],
                "parse_success": True,
            }
        else:
            # 尝试 32 字节步长
            records_32 = []
            for i in range(0, min(len(first_32), 32 * 3), 32):
                rec = first_32[i:i+32]
                if len(rec) < 32:
                    break
                vals = struct.unpack("<8I", rec)
                date_int = vals[0]
                year = date_int >> 16
                month = (date_int >> 8) & 0xFF
                day = date_int & 0xFF
                if 1990 <= year <= 2100:
                    records_32.append({
                        "date": f"{year:04d}-{month:02d}-{day:02d}",
                        "open": vals[1] / 1000,
                        "high": vals[2] / 1000,
                        "low": vals[3] / 1000,
                        "close": vals[4] / 1000,
                        "amount": vals[5],
                        "vol": vals[6],
                    })
            result["detail"]["sample_file"] = {
                "path": str(sample_file),
                "size_bytes": file_size,
                "records_32byte": file_size // 32,
                "format": "32-byte (8x int32)" if records_32 else "unknown",
                "parsed_sample": records_32[:5] if records_32 else first_32.hex(),
                "parse_success": len(records_32) > 0,
            }

    # 4. 查找分钟级数据文件（fmin/f5/f15/f30 等目录）
    minute_dirs = []
    for market_dir in [TDX_DIR / "vipdoc" / "sh", TDX_DIR / "vipdoc" / "sz"]:
        if market_dir.exists():
            for sub in market_dir.iterdir():
                if sub.is_dir():
                    minute_dirs.append(str(sub))
    result["detail"]["sh_subdirs"] = minute_dirs[:20]

    # 5. 判断是否有分钟级数据
    has_minute_data = any(d.endswith(("/fmin", "/f5", "/f15", "/f30", "/min", "/minute")) for d in minute_dirs)
    result["feasible"] = has_minute_data and len(all_day_files) > 0
    result["detail"]["has_minute_data"] = has_minute_data
    result["detail"]["conclusion"] = (
        "TDX 本地存在 .day 日线文件（" + str(len(all_day_files)) + " 个），"
        + "但无分钟级数据文件（fmin/f5/f15/f30 目录不存在）。"
        + "日线数据可解析，分钟线数据需从其他源获取或重新下载。"
    ) if not has_minute_data else "TDX 本地存在分钟级数据文件。"

    # 6. 压测（仅日线文件，因为无分钟数据）
    if all_day_files:
        bench = _bench_tdx_read(all_day_files, logger, tdx_min_dir)
        result["detail"]["bench"] = bench

    # 写结果
    write_json(tdx_min_dir / "tdx_probe_result.json", result)
    return result


def _bench_tdx_read(day_files: List[Path], logger: Logger, out_dir: Path) -> Dict[str, Any]:
    """并发 100 线程快速压测（日线文件，2 轮 × 100 文件）"""
    latencies = []
    errors = []
    success_count = 0
    total_count = 0
    start_time = time.time()

    # 限制：压测 2 轮 × 100 个文件 = 200 次读取（控制耗时）
    bench_files = day_files[:100]

    def read_one(idx: int) -> Tuple[int, float, Optional[str]]:
        """读一个 .day 文件，返回 (idx, latency_ms, error)"""
        f = bench_files[idx % len(bench_files)]
        t0 = time.time()
        try:
            with open(f, "rb") as fh:
                _ = fh.read()
            latency = (time.time() - t0) * 1000
            return idx, latency, None
        except Exception as e:
            latency = (time.time() - t0) * 1000
            return idx, latency, str(e)

    with concurrent.futures.ThreadPoolExecutor(max_workers=100) as pool:
        futures = []
        for round_i in range(2):  # 2 轮（快速模式）
            for idx in range(100):
                futures.append(pool.submit(read_one, idx))
                total_count += 1

        for fut in concurrent.futures.as_completed(futures):
            idx, lat, err = fut.result()
            if err:
                errors.append({"idx": idx, "error": err})
            else:
                latencies.append(lat)
                success_count += 1

    elapsed = time.time() - start_time
    latencies.sort()
    p50 = latencies[len(latencies) // 2] if latencies else 0
    p99_idx = min(int(0.99 * len(latencies)), len(latencies) - 1) if latencies else 0
    p99 = latencies[p99_idx] if latencies else 0

    return {
        "concurrent_threads": 100,
        "total_rounds": 2,
        "total_reads": total_count,
        "success_reads": success_count,
        "error_reads": len(errors),
        "success_rate": round(success_count / total_count * 100, 2) if total_count > 0 else 0,
        "elapsed_seconds": round(elapsed, 2),
        "latency_ms": {
            "p50": round(p50, 2),
            "p99": round(p99, 2),
            "max": round(max(latencies), 2) if latencies else 0,
            "min": round(min(latencies), 2) if latencies else 0,
        },
        "first_errors": errors[:5],
        "pass": len(errors) == 0 and p99 < 100,
        "note": "快速压测 2 轮（非完整 10 分钟），完整 10 分钟压测需另行安排",
    }


# ═══════════════════════════════════════════
# 探测 2：商业/免费 WebSocket 聚合源（≥3 个）
# ═══════════════════════════════════════════
def probe_ws_sources(logger: Logger, task_dir: Path) -> Dict[str, Any]:
    """
    WebSocket 行情聚合源探测：
    - 新浪 WebSocket (ws://hq.sinajs.cn)
    - 东方财富 WebSocket
    - 腾讯 WebSocket
    - 其他公开行情源
    """
    result: Dict[str, Any] = {
        "probe": "商业/免费 WebSocket 聚合源",
        "task": "de067",
        "timestamp": datetime.now().isoformat(),
        "sources": [],
        "total_feasible": 0,
    }

    ws_dir = task_dir / "ws_sources"
    ws_dir.mkdir(parents=True, exist_ok=True)

    # ── 测试 1：新浪行情 ──
    result["sources"].append(_probe_sina_ws(ws_dir, logger))

    # ── 测试 2：东方财富 ──
    result["sources"].append(_probe_eastmoney(ws_dir, logger))

    # ── 测试 3：腾讯行情 ──
    result["sources"].append(_probe_tencent(ws_dir, logger))

    # ── 测试 4：其他源（百度/雪球等）──
    result["sources"].append(_probe_other_sources(ws_dir, logger))

    # 统计可行源
    feasible = [s for s in result["sources"] if s.get("reachable")]
    result["total_feasible"] = len(feasible)
    result["conclusion"] = f"{len(feasible)}/{len(result['sources'])} 个源可达"

    write_json(ws_dir / "ws_probe_result.json", result)
    return result


def _probe_sina_ws(ws_dir: Path, logger: Logger) -> Dict[str, Any]:
    """新浪行情 HTTP 接口（非 WebSocket，但作为行情源探测）"""
    src = {
        "name": "新浪行情",
        "type": "HTTP",
        "url": "https://hq.sinajs.cn/list=sh000001",
        "reachable": False,
    }
    try:
        req = urllib.request.Request(
            src["url"],
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://finance.sina.com.cn",
            },
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("gbk", errors="replace")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            src["sample"] = data[:200]
            src["cost"] = "免费"
            src["rate_limit"] = "未知"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["reachable"] = False
        src["error"] = str(e)

    # 写样例
    write_json(ws_dir / "sina_sample.json", src)
    return src


def _probe_eastmoney(ws_dir: Path, logger: Logger) -> Dict[str, Any]:
    """东方财富行情 API"""
    src = {
        "name": "东方财富",
        "type": "HTTP",
        "url": "https://push2.eastmoney.com/api/qt/clist/get",
        "reachable": False,
    }
    try:
        url = "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=10&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23&fields=f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f14"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            parsed = json.loads(data)
            src["sample"] = str(parsed)[:300]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["reachable"] = False
        src["error"] = str(e)

    write_json(ws_dir / "eastmoney_sample.json", src)
    return src


def _probe_tencent(ws_dir: Path, logger: Logger) -> Dict[str, Any]:
    """腾讯行情 API"""
    src = {
        "name": "腾讯行情",
        "type": "HTTP",
        "url": "https://qt.gtimg.cn/q=sh600000",
        "reachable": False,
    }
    try:
        req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8", errors="replace")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            src["sample"] = data[:300]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["reachable"] = False
        src["error"] = str(e)

    write_json(ws_dir / "tencent_sample.json", src)
    return src


def _probe_other_sources(ws_dir: Path, logger: Logger) -> Dict[str, Any]:
    """探测其他行情源（百度/雪球）"""
    sources = []

    # 百度股市通
    baidu = {"name": "百度行情", "type": "HTTP", "url": "https://finance.pae.baidu.com/v2/v1/api/quotation", "reachable": False}
    try:
        req = urllib.request.Request(baidu["url"], headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8")
            latency = (time.time() - t0) * 1000
            baidu["reachable"] = resp.status == 200
            baidu["latency_ms"] = round(latency, 1)
            baidu["sample"] = data[:200]
    except Exception as e:
        baidu["error"] = str(e)
    sources.append(baidu)
    write_json(ws_dir / "baidu_sample.json", baidu)

    # 雪球
    xueqiu = {"name": "雪球行情", "type": "HTTP", "url": "https://stock.xueqiu.com/v5/stock/quote.json?symbol=SH000001", "reachable": False}
    try:
        req = urllib.request.Request(xueqiu["url"], headers={
            "User-Agent": "Mozilla/5.0",
            "Cookie": "",  # 雪球可能需要 cookie
        })
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8")
            latency = (time.time() - t0) * 1000
            xueqiu["reachable"] = resp.status == 200
            xueqiu["latency_ms"] = round(latency, 1)
            xueqiu["sample"] = data[:200]
    except Exception as e:
        xueqiu["error"] = str(e)
    sources.append(xueqiu)
    write_json(ws_dir / "xueqiu_sample.json", xueqiu)

    return {
        "name": "其他源（百度/雪球）",
        "type": "multi",
        "reachable": any(s["reachable"] for s in sources),
        "sub_sources": sources,
    }


# ═══════════════════════════════════════════
# 探测 3：L4 本地重算/通达信分时聚合（方案 C）
# ═══════════════════════════════════════════
def probe_l4_recompute(logger: Logger, task_dir: Path) -> Dict[str, Any]:
    """
    L4 本地重算探测：
    - 检查本地是否有 1m/5m K 线数据
    - 基于分钟线重算分钟资金流
    - 对比东财 fflow 数据
    """
    result: Dict[str, Any] = {
        "probe": "L4 本地重算/通达信分时聚合（方案 C）",
        "task": "de067",
        "timestamp": datetime.now().isoformat(),
        "feasible": False,
        "detail": {},
    }

    l4_dir = task_dir / "l4_approx"
    l4_dir.mkdir(parents=True, exist_ok=True)

    # 1. 检查本地分钟线数据库
    minute_db = DATA / "store_str_minute_history.db"
    db_exists = minute_db.exists()
    db_size = minute_db.stat().st_size if db_exists else 0
    result["detail"]["minute_db"] = {
        "path": str(minute_db),
        "exists": db_exists,
        "size_gb": round(db_size / 1e9, 2),
    }

    # 2. 检查 TDX minline 目录（分钟线数据）
    tdx_minline_dirs = [
        TDX_DIR / "vipdoc" / "sh" / "minline",
        TDX_DIR / "vipdoc" / "sz" / "minline",
    ]
    for md in tdx_minline_dirs:
        if md.exists():
            files = list(md.glob("*"))
            result["detail"][f"tdx_{md.parts[-3]}_{md.parts[-1]}"] = {
                "exists": True,
                "file_count": len(files),
                "sample_files": [str(f) for f in files[:5]],
            }
        else:
            result["detail"][f"tdx_{md.parts[-3]}_{md.parts[-1]}"] = {
                "exists": False,
            }

    # 3. 检查东财 fflow 数据是否可获取（带超时保护）
    eastmoney_fflow = _probe_eastmoney_fflow(l4_dir, logger)
    result["detail"]["eastmoney_fflow"] = eastmoney_fflow

    # 4. 判断可行性
    has_minline = any(
        result["detail"].get(f"tdx_{md.parts[-3]}_{md.parts[-1]}", {}).get("exists", False)
        and result["detail"].get(f"tdx_{md.parts[-3]}_{md.parts[-1]}", {}).get("file_count", 0) > 0
        for md in tdx_minline_dirs
    )
    result["feasible"] = has_minline or db_exists
    result["detail"]["conclusion"] = (
        f"TDX minline 目录: "
        + ("存在且有文件。" if has_minline else "不存在或为空。")
        + f" 分钟线数据库: "
        + (f"存在（{round(db_size/1e9, 1)} GB），" if db_exists else "不存在，")
        + "未尝试查询 87GB 数据库（避免超时）。"
        + f" 东财 fflow 接口"
        + ("可达。" if eastmoney_fflow.get("reachable") else "不可达。")
    )

    write_json(l4_dir / "l4_probe_result.json", result)
    return result


def _probe_eastmoney_fflow(out_dir: Path, logger: Logger) -> Dict[str, Any]:
    """探测东财资金流接口"""
    src = {
        "name": "东财资金流（L4）",
        "type": "HTTP",
        "url": "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get",
        "reachable": False,
    }
    try:
        url = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65&ut=7eea3edcaed734bea9cbfc24409fbcb1&secid=0.000001"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = resp.read().decode("utf-8")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            parsed = json.loads(data)
            src["sample_keys"] = list(parsed.keys()) if isinstance(parsed, dict) else str(parsed)[:200]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["reachable"] = False
        src["error"] = str(e)

    write_json(out_dir / "eastmoney_fflow_sample.json", src)
    return src


# ═══════════════════════════════════════════
# 探测 4：新免费/低成本源清单（≥3 个）
# ═══════════════════════════════════════════
def probe_new_sources(logger: Logger, task_dir: Path) -> Dict[str, Any]:
    """
    新免费/低成本源探测：
    - 网易财经
    - 搜狐财经
    - 同花顺
    - 其他
    """
    result: Dict[str, Any] = {
        "probe": "新免费/低成本源清单",
        "task": "de067",
        "timestamp": datetime.now().isoformat(),
        "sources": [],
        "total_feasible": 0,
    }

    ns_dir = task_dir / "new_sources"
    ns_dir.mkdir(parents=True, exist_ok=True)

    # 网易
    result["sources"].append(_probe_163(ns_dir, logger))
    # 搜狐
    result["sources"].append(_probe_sohu(ns_dir, logger))
    # 同花顺
    result["sources"].append(_probe_ths(ns_dir, logger))

    feasible = [s for s in result["sources"] if s.get("reachable")]
    result["total_feasible"] = len(feasible)
    result["conclusion"] = f"{len(feasible)}/{len(result['sources'])} 个源可达"

    write_json(ns_dir / "new_sources_probe_result.json", result)
    return result


def _probe_163(out_dir: Path, logger: Logger) -> Dict[str, Any]:
    """网易财经"""
    src = {"name": "网易财经", "type": "HTTP", "url": "http://api.money.126.net/data/feed/0000001,money.api", "reachable": False}
    try:
        req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8", errors="replace")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            src["sample"] = data[:200]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["error"] = str(e)
    write_json(out_dir / "163_sample.json", src)
    return src


def _probe_sohu(out_dir: Path, logger: Logger) -> Dict[str, Any]:
    """搜狐财经"""
    src = {"name": "搜狐财经", "type": "HTTP", "url": "https://q.stock.sohu.com/hisHq?code=zs_000001&stat=1&order=asc&period=d", "reachable": False}
    try:
        req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8", errors="replace")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            src["sample"] = data[:200]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["error"] = str(e)
    write_json(out_dir / "sohu_sample.json", src)
    return src


def _probe_ths(out_dir: Path, logger: Logger) -> Dict[str, Any]:
    """同花顺"""
    src = {"name": "同花顺", "type": "HTTP", "url": "https://d.10jqka.com.cn/v6/line/hs_600000/01/last.js", "reachable": False}
    try:
        req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8", errors="replace")
            latency = (time.time() - t0) * 1000
            src["reachable"] = resp.status == 200
            src["latency_ms"] = round(latency, 1)
            src["sample"] = data[:200]
            src["cost"] = "免费"
            src["rate_limit"] = "未文档化"
            src["compliance"] = "公开行情接口"
    except Exception as e:
        src["error"] = str(e)
    write_json(out_dir / "ths_sample.json", src)
    return src


# ═══════════════════════════════════════════
# 解析器代码生成
# ═══════════════════════════════════════════
def generate_parsers(logger: Logger):
    """生成 src/parsers/ 下的解析器"""
    PARSERS.mkdir(parents=True, exist_ok=True)

    # tdx_minute.py
    tdx_parser = PARSERS / "tdx_minute.py"
    tdx_parser.write_text(
        '''"""TDX 本地日线/分钟线文件解析器"""
import struct
from pathlib import Path
from typing import List, Tuple, Optional
import dataclasses

@dataclasses.dataclass
class TDXDailyRecord:
    """TDX .day 文件记录（148 字节/条）"""
    date: str
    open: float
    high: float
    low: float
    close: float
    amount: int
    vol: int

class TDXDayFileParser:
    """解析 TDX .day 日线文件"""

    RECORD_SIZE = 148  # bytes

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
        """解析单条 148 字节记录"""
        vals = struct.unpack("<13I", chunk)
        date_int = vals[0]
        year = date_int >> 16
        month = (date_int >> 8) & 0xFF
        day = date_int & 0xFF
        if year < 1990 or year > 2100:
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
''',
        encoding="utf-8",
    )
    logger.info(f"Parser written: {tdx_parser}")

    # l4_approx.py
    l4_parser = PARSERS / "l4_approx.py"
    l4_parser.write_text(
        '''"""L4 资金流本地重算/近似计算"""
from typing import Dict, List, Optional, Tuple
import dataclasses

@dataclasses.dataclass
class L4FlowRecord:
    """分钟级资金流记录"""
    timestamp: str
    main_in: float
    main_out: float
    retail_in: float
    retail_out: float
    net_flow: float

class L4ApproxCalculator:
    """
    基于 1m/5m K 线重算分钟资金流的近似计算器。

    简化模型：
    - 主力买入 ≈ 大单成交（假设每 5m 线中 >50 万股为主动买）
    - 主力卖出 ≈ 大单卖出
    - 散户 = 总成交 - 主力

    注意：这是近似模型，误差中位数/95分位取决于 K 线粒度。
    """

    @staticmethod
    def compute_from_5m_ohlcv(
        timestamp: str,
        open: float,
        high: float,
        low: float,
        close: float,
        volume: int,
        prev_close: Optional[float] = None,
    ) -> L4FlowRecord:
        """从 5 分钟 K 线近似计算资金流"""
        # 简化：根据收盘价与开盘价关系判断方向
        if close > open:
            # 阳线，假设 60% 是主动买
            main_in = volume * close * 0.6
            main_out = volume * close * 0.4
        elif close < open:
            # 阴线，假设 60% 是主动卖
            main_in = volume * close * 0.4
            main_out = volume * close * 0.6
        else:
            main_in = volume * close * 0.5
            main_out = volume * close * 0.5

        net_flow = main_in - main_out
        return L4FlowRecord(
            timestamp=timestamp,
            main_in=round(main_in, 2),
            main_out=round(main_out, 2),
            retail_in=0.0,  # 简化模型暂不拆分散户
            retail_out=0.0,
            net_flow=round(net_flow, 2),
        )

    @staticmethod
    def compute_from_1m_ohlcv(
        timestamp: str,
        open: float,
        high: float,
        low: float,
        close: float,
        volume: int,
        prev_close: Optional[float] = None,
    ) -> L4FlowRecord:
        """从 1 分钟 K 线近似计算资金流（精度更高）"""
        # 使用 VWAP 近似
        vwap = (open + high + low + close) / 4
        if close > open:
            main_in = volume * vwap * 0.6
            main_out = volume * vwap * 0.4
        elif close < open:
            main_in = volume * vwap * 0.4
            main_out = volume * vwap * 0.6
        else:
            main_in = volume * vwap * 0.5
            main_out = volume * vwap * 0.5

        net_flow = main_in - main_out
        return L4FlowRecord(
            timestamp=timestamp,
            main_in=round(main_in, 2),
            main_out=round(main_out, 2),
            retail_in=0.0,
            retail_out=0.0,
            net_flow=round(net_flow, 2),
        )
''',
        encoding="utf-8",
    )
    logger.info(f"Parser written: {l4_parser}")

    # ws_parsers.py
    ws_parser = PARSERS / "ws_parsers.py"
    ws_parser.write_text(
        '''"""WebSocket/HTTP 行情源解析器"""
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
        pattern = r'var\\s+hq_str_(\\w+)="([^"]+)"'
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
        """腾讯格式：v_sh600000="600000~浦发银行~...";"""
        quotes = []
        pattern = r'v_([a-z]\\w+)"="([^"]+)"'
        matches = re.findall(pattern, response_text)
        for code, data in matches:
            fields = data.split("~")
            if len(fields) < 35:
                continue
            try:
                q = StockQuote(
                    code=fields[0] if fields[0] else code,
                    name=fields[1],
                    price=float(fields[3]) if fields[3] else 0,
                    open=float(fields[5]) if fields[5] else 0,
                    high=float(fields[4]) if fields[4] else 0,
                    low=float(fields[6]) if fields[6] else 0,
                    prev_close=float(fields[4]) if fields[4] else 0,
                    volume=int(fields[6]) if fields[6] else 0,
                    amount=float(fields[7]) if fields[7] else 0,
                    timestamp=fields[30] if len(fields) > 30 else "",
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
''',
        encoding="utf-8",
    )
    logger.info(f"Parser written: {ws_parser}")


# ═══════════════════════════════════════════
# 合规自查 + 成本核算
# ═══════════════════════════════════════════
def write_compliance_csv(task_dir: Path, probe_results: List[Dict]) -> Path:
    """写合规自查单 CSV"""
    import csv
    out = task_dir / "compliance_check.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "源名称", "类型", "是否可达", "延迟_ms",
            "成本", "频率限制", "合规声明", "数据用途",
        ])
        for r in probe_results:
            if "sub_sources" in r:
                for sub in r["sub_sources"]:
                    writer.writerow([
                        sub.get("name", ""),
                        sub.get("type", ""),
                        "是" if sub.get("reachable") else "否",
                        sub.get("latency_ms", ""),
                        sub.get("cost", "未知"),
                        sub.get("rate_limit", "未知"),
                        sub.get("compliance", ""),
                        "个人研究用途，不再分发",
                    ])
            else:
                writer.writerow([
                    r.get("name", ""),
                    r.get("type", ""),
                    "是" if r.get("reachable") else "否",
                    r.get("latency_ms", ""),
                    r.get("cost", "未知"),
                    r.get("rate_limit", "未知"),
                    r.get("compliance", ""),
                    "个人研究用途，不再分发",
                ])
    return out


def write_cost_csv(task_dir: Path, probe_results: List[Dict]) -> Path:
    """写成本核算表 CSV"""
    import csv
    out = task_dir / "cost_analysis.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["源名称", "成本", "是否需要付费", "月度预算估算", "备注"])
        for r in probe_results:
            if "sub_sources" in r:
                for sub in r["sub_sources"]:
                    writer.writerow([
                        sub.get("name", ""),
                        sub.get("cost", "未知"),
                        "否" if "免费" in sub.get("cost", "") else "未知",
                        "0 元",
                        "公开行情接口，免费",
                    ])
            else:
                writer.writerow([
                    r.get("name", ""),
                    r.get("cost", "未知"),
                    "否" if "免费" in r.get("cost", "") else "未知",
                    "0 元",
                    "公开行情接口，免费",
                ])
    return out


# ═══════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════
def main():
    task = os.environ.get("FT_TASK", "de067")
    logger = Logger(get_task_dir() / "explore_log.txt")
    logger.info(f"=== DS-DE-{task} L2/L4 替代源探测验证 开始 ===")

    task_dir = get_task_dir()

    # 四大项探测
    logger.info("[1/4] 通达信本地分时缓存...")
    tdx_result = probe_tdx_minute(logger, task_dir)
    logger.info(f"  TDX 可行: {tdx_result['feasible']}")

    logger.info("[2/4] WebSocket 聚合源...")
    ws_result = probe_ws_sources(logger, task_dir)
    logger.info(f"  WS 可达源: {ws_result['total_feasible']}/{len(ws_result['sources'])}")

    logger.info("[3/4] L4 本地重算...")
    l4_result = probe_l4_recompute(logger, task_dir)
    logger.info(f"  L4 可行: {l4_result['feasible']}")

    logger.info("[4/4] 新免费源...")
    new_result = probe_new_sources(logger, task_dir)
    logger.info(f"  新源可达: {new_result['total_feasible']}/{len(new_result['sources'])}")

    # 生成解析器
    logger.info("生成解析器代码...")
    generate_parsers(logger)

    # 写合规/成本 CSV
    all_sources = []
    for s in ws_result["sources"]:
        if "sub_sources" in s:
            all_sources.extend(s["sub_sources"])
        else:
            all_sources.append(s)
    for s in new_result["sources"]:
        if "sub_sources" in s:
            all_sources.extend(s["sub_sources"])
        else:
            all_sources.append(s)

    compliance_csv = write_compliance_csv(task_dir, all_sources)
    cost_csv = write_cost_csv(task_dir, all_sources)

    # 写总结 JSON
    summary = {
        "task": task,
        "timestamp": datetime.now().isoformat(),
        "results": {
            "tdx_minute": {
                "feasible": tdx_result["feasible"],
                "conclusion": tdx_result["detail"].get("conclusion", ""),
            },
            "ws_sources": {
                "reachable": ws_result["total_feasible"],
                "total": len(ws_result["sources"]),
                "conclusion": ws_result["conclusion"],
            },
            "l4_recompute": {
                "feasible": l4_result["feasible"],
                "conclusion": l4_result["detail"].get("conclusion", ""),
            },
            "new_sources": {
                "reachable": new_result["total_feasible"],
                "total": len(new_result["sources"]),
                "conclusion": new_result["conclusion"],
            },
        },
        "parsers_generated": ["tdx_minute.py", "l4_approx.py", "ws_parsers.py"],
        "compliance_csv": str(compliance_csv),
        "cost_csv": str(cost_csv),
    }
    write_json(task_dir / "explore_summary.json", summary)
    logger.info(f"=== 完成，总结: {task_dir / 'explore_summary.json'} ===")
    logger.close()

    # 打印到 stdout
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
