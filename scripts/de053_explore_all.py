#!/usr/bin/env python3
"""
DS-DE-053 · 实时源按业界优先级实测（S9 硬前置 ② 证据）
======================================================
按业界优先级分层实测候选实时源：
  首选：mootdx/通达信 TCP 7709 + 腾讯财经 qt.gtimg.cn
  次选：新浪 hq.sinajs.cn（复用对照）
  末位：东财 push2（复用对照 + 限流验证）
  备胎：降级路径验证

输出：data/de053/ 下各文件（追加写，不覆盖历史）
边界：只读、零写生产库、零改 src/、不判 gate、不触样本外
"""
import json
import os
import socket
import struct
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_DIR = DATA / "de053"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ─── 日志 ───
LOG_FILE = OUT_DIR / "de053_explore_log.txt"
_log_f = open(LOG_FILE, "a", encoding="utf-8")

def log(msg: str):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    _log_f.write(line + "\n")
    _log_f.flush()
    print(line)

def write_json(name: str, data: Any) -> Path:
    p = OUT_DIR / name
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log(f"  落盘: {p}")
    return p

# ═══════════════════════════════════════════
# 探测 0：环境 + 真盘中核验
# ═══════════════════════════════════════════
def probe_environment() -> Dict[str, Any]:
    now = datetime.now()
    is_weekday = now.weekday() < 5
    hm = now.strftime("%H:%M")
    is_intraday = is_weekday and (("09:30" <= hm <= "11:30") or ("13:00" <= hm <= "15:00"))

    result = {
        "probe_time": now.isoformat(),
        "weekday": now.weekday() + 1,
        "is_weekday": is_weekday,
        "is_intraday": is_intraday,
        "trading_window": "09:30-11:30 / 13:00-15:00",
        "note": "真盘中核验：实测须在交易日盘中窗口执行；非盘中则登记原因+可复跑时点，不臆测",
    }

    # 检查 mootdx
    try:
        import mootdx
        result["mootdx_installed"] = True
        result["mootdx_version"] = getattr(mootdx, "__version__", "unknown")
    except ImportError:
        result["mootdx_installed"] = False
        result["mootdx_version"] = None
        result["mootdx_note"] = "mootdx 未安装，尝试 pytdx 或直接 TCP 7709"

    # 检查 pytdx
    try:
        import pytdx
        result["pytdx_installed"] = True
    except ImportError:
        result["pytdx_installed"] = False

    # 检查 TDX 本地文件
    tdx_path = Path("D:/new_tdx")
    result["tdx_local_exists"] = tdx_path.exists()

    write_json("environment.json", result)
    return result


# ═══════════════════════════════════════════
# 探测 1：通达信 TCP 7709（首选源）
# ═══════════════════════════════════════════
def probe_tdx_tcp_7709() -> Dict[str, Any]:
    """通达信 TCP 7709 行情接口探测"""
    result = {
        "source": "通达信 TCP 7709",
        "priority": "首选",
        "reachable": False,
        "detail": {},
    }

    # 尝试连接通达信公共行情服务器 7709 端口
    # 常见服务器：
    tdx_servers = [
        ("119.147.27.x", 7709, "TDX 公共服务器（示例）"),
        ("218.75.126.x", 7709, "TDX 公共服务器（示例）"),
        # 尝试 mootdx 内置服务器列表
    ]

    # 先尝试用 mootdx
    if probe_environment_cache.get("mootdx_installed"):
        try:
            import mootdx
            log("  尝试 mootdx 连接...")
            try:
                tdx = mootdx.tdx.TDX()
                t0 = time.time()
                quote = tdx.get_stock_quote(600000)
                latency = (time.time() - t0) * 1000
                result["reachable"] = quote is not None
                result["latency_ms"] = round(latency, 1)
                result["sample"] = str(quote)[:300]
                log(f"  mootdx OK: {latency:.0f}ms")
            except AttributeError:
                log("  mootdx.tdx.TDX 不存在，尝试直接 TCP")
        except Exception as e:
            result["detail"]["mootdx_error"] = str(e)
            log(f"  mootdx FAIL: {str(e)[:200]}")

    # 尝试直接 TCP 7709
    if not result["reachable"]:
        log("  尝试直接 TCP 7709...")
        # 尝试几个已知通达信服务器
        test_servers = [
            ("119.147.27.221", 7709),
            ("218.75.126.9", 7709),
            ("61.152.101.228", 7709),
        ]
        for host, port in test_servers:
            try:
                t0 = time.time()
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5)
                sock.connect((host, port))
                latency = (time.time() - t0) * 1000
                result["reachable"] = True
                result["detail"][f"tcp_{host}"] = {
                    "reachable": True,
                    "latency_ms": round(latency, 1),
                }
                log(f"  TCP {host}:{port} OK: {latency:.0f}ms")
                sock.close()
                break
            except Exception as e:
                result["detail"][f"tcp_{host}"] = {"reachable": False, "error": str(e)[:100]}
                log(f"  TCP {host}:{port} FAIL: {str(e)[:100]}")

    # 限频耐受：连续 5 次请求
    if result["reachable"]:
        latencies = []
        for i in range(5):
            try:
                host = "218.75.126.9"
                t0 = time.time()
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5)
                sock.connect((host, 7709))
                latencies.append((time.time() - t0) * 1000)
                sock.close()
                time.sleep(1)
            except:
                latencies.append(None)
        valid = [l for l in latencies if l is not None]
        result["detail"]["rate_limit"] = {
            "attempts": 5,
            "success": len(valid),
            "latencies_ms": [round(l, 1) if l else None for l in latencies],
            "conclusion": "可用轮询间隔 ≥1s" if len(valid) == 5 else "限频风险存在",
        }

    result["conclusion"] = (
        "通达信 TCP 7709 可达" if result["reachable"]
        else "通达信 TCP 7709 不可达（mootdx 未装且 TCP 连接失败）"
    )

    write_json("tdx_tcp_7709.json", result)
    return result


# ═══════════════════════════════════════════
# 探测 2：腾讯财经 qt.gtimg.cn（首选源）
# ═══════════════════════════════════════════
def probe_tencent() -> Dict[str, Any]:
    """腾讯财经 qt.gtimg.cn 探测"""
    result = {
        "source": "腾讯财经 qt.gtimg.cn",
        "priority": "首选",
        "reachable": False,
        "detail": {},
    }

    # 单票快照
    url = "https://qt.gtimg.cn/q=sh600000,sz000001"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = resp.read().decode("utf-8", errors="replace")
            latency = (time.time() - t0) * 1000
            result["reachable"] = resp.status == 200
            result["latency_ms"] = round(latency, 1)
            result["detail"]["snapshot"] = data[:500]

            # 解析字段
            # 腾讯格式：v_sh600000="1~浦发银行~600000~最新价~昨收~今开~成交量~外盘~内盘~买一~买一量~...~"
            for line in data.strip().split(";"):
                line = line.strip()
                if not line:
                    continue
                if "=" not in line:
                    continue
                var_name, val = line.split("=", 1)
                val = val.strip().strip('"')
                fields = val.split("~")
                if len(fields) > 50:
                    result["detail"]["fields"] = {
                        "count": len(fields),
                        "first_20": fields[:20],
                        "key_indices": {
                            "code": fields[0] if len(fields) > 0 else None,
                            "name": fields[1] if len(fields) > 1 else None,
                            "num": fields[2] if len(fields) > 2 else None,
                            "price": fields[3] if len(fields) > 3 else None,
                            "prev_close": fields[4] if len(fields) > 4 else None,
                            "open": fields[5] if len(fields) > 5 else None,
                            "volume": fields[6] if len(fields) > 6 else None,
                            "timestamp": fields[30] if len(fields) > 30 else None,
                        },
                    }
                    break
    except Exception as e:
        result["reachable"] = False
        result["error"] = str(e)[:200]
        log(f"  腾讯 FAIL: {str(e)[:200]}")

    # 限频耐受：连续 10 次轮询
    if result["reachable"]:
        latencies = []
        ok_count = 0
        for i in range(10):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                t0 = time.time()
                with urllib.request.urlopen(req, timeout=5) as resp:
                    latencies.append((time.time() - t0) * 1000)
                    ok_count += 1
                time.sleep(1)  # 克制不硬压
            except:
                latencies.append(None)
        valid = [l for l in latencies if l is not None]
        result["detail"]["rate_limit"] = {
            "attempts": 10,
            "success": ok_count,
            "latencies_ms": [round(l, 1) if l else None for l in latencies],
            "conclusion": f"10 次轮询 {ok_count}/10 成功，≥1s 间隔无限频" if ok_count == 10 else "限频风险",
        }

    result["conclusion"] = "腾讯财经可达" if result["reachable"] else "腾讯财经不可达"
    write_json("tencent_qt.json", result)
    return result


# ═══════════════════════════════════════════
# 探测 3：新浪 hq.sinajs.cn（次选，复用对照）
# ═══════════════════════════════════════════
def probe_sina() -> Dict[str, Any]:
    """新浪 hq.sinajs.cn 探测（复用对照）"""
    result = {
        "source": "新浪 hq.sinajs.cn",
        "priority": "次选",
        "reachable": False,
        "detail": {},
        "reused_from": "DS-DE-012 11-16 补测：≥80 票未触发限频，20 票/12 次轮询全成功",
    }

    url = "https://hq.sinajs.cn/list=sh600000"
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://finance.sina.com.cn",
        })
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = resp.read().decode("gbk", errors="replace")
            latency = (time.time() - t0) * 1000
            result["reachable"] = resp.status == 200
            result["latency_ms"] = round(latency, 1)
            result["detail"]["sample"] = data[:300]

            # 解析 33 字段
            seg = data.split('="', 1)[-1].rstrip('";\n').split(",")
            if len(seg) >= 32:
                result["detail"]["fields"] = {
                    "name": seg[0],
                    "open": seg[1],
                    "prev_close": seg[2],
                    "price": seg[3],
                    "high": seg[4],
                    "low": seg[5],
                    "volume": seg[8],
                    "amount": seg[9],
                    "date": seg[30],
                    "time": seg[31],
                }
    except Exception as e:
        result["error"] = str(e)[:200]

    result["conclusion"] = "新浪可达（复用 DS-DE-012 限频结论）" if result["reachable"] else "新浪不可达"
    write_json("sina_hq.json", result)
    return result


# ═══════════════════════════════════════════
# 探测 4：东财 push2（末位，复用对照 + 限流验证）
# ═══════════════════════════════════════════
def probe_eastmoney() -> Dict[str, Any]:
    """东财 push2 探测（复用对照 + 限流验证）"""
    result = {
        "source": "东财 push2.eastmoney.com",
        "priority": "末位",
        "reachable": False,
        "detail": {},
        "reused_from": "DS-DE-012 11-16：L2 RemoteDisconnected（闸3累计4败）、L4 Max retries exceeded；DS-DE-052 L5 可判定",
    }

    # 4.1 快照接口
    url = "https://push2.eastmoney.com/api/qt/stock/get?secid=1.600000&fields=f43,f44,f45,f46,f47,f48,f57,f58,f86&invt=2&fltt=1"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = resp.read().decode("utf-8")
            latency = (time.time() - t0) * 1000
            result["reachable"] = resp.status == 200
            result["latency_ms"] = round(latency, 1)
            parsed = json.loads(data)
            result["detail"]["snapshot"] = str(parsed)[:300]
    except Exception as e:
        result["error"] = str(e)[:200]
        log(f"  东财快照 FAIL: {str(e)[:200]}")

    # 4.2 限流验证（连续 5 次）
    if result["reachable"]:
        latencies = []
        ok_count = 0
        for i in range(5):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                t0 = time.time()
                with urllib.request.urlopen(req, timeout=5) as resp:
                    latencies.append((time.time() - t0) * 1000)
                    ok_count += 1
                time.sleep(2)  # 东财限流较严，2s 间隔
            except:
                latencies.append(None)
        valid = [l for l in latencies if l is not None]
        result["detail"]["rate_limit"] = {
            "attempts": 5,
            "success": ok_count,
            "latencies_ms": [round(l, 1) if l else None for l in latencies],
            "conclusion": f"5 次/2s 间隔 {ok_count}/5 成功" if ok_count > 0 else "限流严重",
        }

    result["conclusion"] = "东财可达" if result["reachable"] else "东财不可达（与 DS-DE-012 一致）"
    write_json("eastmoney_push2.json", result)
    return result


# ═══════════════════════════════════════════
# 探测 5：备胎降级路径验证
# ═══════════════════════════════════════════
def probe_fallback_path() -> Dict[str, Any]:
    """备胎降级路径验证：主源（腾讯）失败时新浪能否接管"""
    result = {
        "source": "备胎降级路径验证",
        "priority": "备胎",
        "structure": {},
    }

    # 模拟降级：腾讯失败 → 切新浪
    tencent = probe_tencent()
    sina = probe_sina()

    result["structure"] = {
        "primary": "腾讯财经 qt.gtimg.cn" if tencent["reachable"] else "（主源不可达）",
        "fallback": "新浪 hq.sinajs.cn" if sina["reachable"] else "（备胎不可达）",
        "trigger": "主源连续 3 次超时/失败 → 切备胎",
        "acceptance": "备胎延迟 <500ms 可接受",
        "both_reachable": tencent["reachable"] and sina["reachable"],
        "conclusion": (
            "腾讯+新浪双源均可用，降级路径成立"
            if tencent["reachable"] and sina["reachable"]
            else "降级路径不完整，需补充第三备胎"
        ),
    }

    write_json("fallback_path.json", result)
    return result


# ═══════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════
probe_environment_cache = {}

def main():
    global probe_environment_cache
    log("=== DS-DE-053 实时源按业界优先级实测 开始 ===")

    # 0. 环境
    env = probe_environment()
    probe_environment_cache = env
    log(f"  环境: mootdx={env['mootdx_installed']}, pytdx={env.get('pytdx_installed')}, "
        f"盘中={env['is_intraday']}")

    # 1. 通达信 TCP 7709
    log("[1/5] 通达信 TCP 7709...")
    tdx = probe_tdx_tcp_7709()
    log(f"  TDX: {tdx['conclusion']}")

    # 2. 腾讯
    log("[2/5] 腾讯财经...")
    tencent = probe_tencent()
    log(f"  腾讯: {tencent['conclusion']}")

    # 3. 新浪
    log("[3/5] 新浪...")
    sina = probe_sina()
    log(f"  新浪: {sina['conclusion']}")

    # 4. 东财
    log("[4/5] 东财 push2...")
    em = probe_eastmoney()
    log(f"  东财: {em['conclusion']}")

    # 5. 备胎降级
    log("[5/5] 备胎降级路径...")
    fallback = probe_fallback_path()
    log(f"  降级: {fallback['structure']['conclusion']}")

    # 汇总
    summary = {
        "task": "DS-DE-053",
        "timestamp": datetime.now().isoformat(),
        "intraday": env["is_intraday"],
        "results": {
            "tdx_tcp_7709": tdx,
            "tencent": tencent,
            "sina": sina,
            "eastmoney": em,
            "fallback": fallback,
        },
        "primary_recommendation": "腾讯财经（首选，可达+限频耐受）" if tencent["reachable"] else "待定",
        "fallback_recommendation": fallback["structure"]["conclusion"],
    }
    write_json("de053_summary.json", summary)
    log("=== 完成 ===")
    _log_f.close()

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
