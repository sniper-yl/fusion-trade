#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-206 任务B · dsde116 数据源直连候选实测探针（只评估不实施）。

四个候选通道，每轮各打一次，间隔 ~60s，共 ROUNDS 轮：
  A akshare.stock_zh_a_spot_em   —— akshare 1.20.45 实测名/字段/体积/延迟
  B eastmoney_push2              —— 裸接口：stock/get×3 + ulist.np 批量（先例 probe_realtime_source.py）
  C pytdx_hq_net                 —— TdxHq_API.get_security_quotes（本项目网络用法 0 先例，7709 可达性实测）
  D sina_rt_channel              —— rt_realtime_poll 真实通道（hq.sinajs.cn HTTP，含服务端时间戳）

只读探测：不写任何库、不改生产数据，产物仅 data/dsde206/probe_raw.jsonl。
目标 3 标的沿用 dsde116 SYMBOLS：600519.SH / 000933.SZ / 603235.SH。
"""
import json
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "dsde206"
OUT.mkdir(parents=True, exist_ok=True)
RAW = OUT / "probe_raw.jsonl"

ROUNDS = 4
SLEEP_S = 60
SYMBOLS = [("600519.SH", 1, "sh600519", "1.600519"),
           ("000933.SZ", 0, "sz000933", "0.000933"),
           ("603235.SH", 1, "sh603235", "1.603235")]  # code, tdx_market, sina, em_secid


def now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def rec(candidate, rnd, ok, latency_ms=None, rows=None, detail=None, err=None):
    line = {"candidate": candidate, "round": rnd, "wallclock": now_iso(),
            "ok": ok, "latency_ms": latency_ms, "rows": rows,
            "detail": detail, "err": err}
    with open(RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps({k: line[k] for k in
                      ("candidate", "round", "ok", "latency_ms", "rows", "err")},
                     ensure_ascii=False), flush=True)
    return line


def probe_akshare(rnd):
    t0 = time.perf_counter()
    try:
        import akshare as ak
        fn = getattr(ak, "stock_zh_a_spot_em", None)
        if fn is None:
            rec("A_akshare_spot_em", rnd, False, err="akshare 1.20.45 无 stock_zh_a_spot_em 属性")
            return
        df = fn()
        lat = (time.perf_counter() - t0) * 1000
        cols = list(df.columns)
        df["代码"] = df["代码"].astype(str)
        sub = df[df["代码"].isin([s[0].split(".")[0] for s in SYMBOLS])]
        sample = sub.to_dict("records") if len(sub) else None
        rec("A_akshare_spot_em", rnd, True, round(lat),
            len(df), {"func": "stock_zh_a_spot_em", "akshare_version": ak.__version__,
                      "n_cols": len(cols), "columns": cols, "sample_rows": sample})
    except Exception as e:  # noqa: BLE001
        rec("A_akshare_spot_em", rnd, False,
            err=f"{type(e).__name__}: {str(e)[:300]}")


def probe_push2(rnd):
    import requests
    sess = requests.Session()
    sess.trust_env = False  # 与 dsde116/探针先例一致：直连不经系统代理
    hdr = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}
    # B1 单票 stock/get × 3
    t0 = time.perf_counter()
    try:
        got = []
        for code, _, _, secid in SYMBOLS:
            u = ("https://push2.eastmoney.com/api/qt/stock/get?secid=" + secid +
                 "&fields=f43,f44,f45,f46,f47,f48,f57,f58,f60,f86,f107,f152,f168,f170")
            j = sess.get(u, headers=hdr, timeout=10).json()
            got.append(j.get("data"))
        lat = (time.perf_counter() - t0) * 1000
        assert all(g for g in got), "部分票 data 为空"
        rec("B_push2_stock_get", rnd, True, round(lat), 3,
            {"sample_603235": got[2],
             "field_meaning": "f43最新价 f44高 f45低 f46开 f47量 f48额 f57码 f58名 f60昨收 "
                              "f86数据时间戳(unix,东财侧打点) f107市场 f168换手 f170涨跌"})
    except Exception as e:  # noqa: BLE001
        rec("B_push2_stock_get", rnd, False, err=f"{type(e).__name__}: {str(e)[:300]}")
    # B2 批量 ulist.np 一次 3 票
    t0 = time.perf_counter()
    try:
        secids = ",".join(s[3] for s in SYMBOLS)
        u = ("https://push2.eastmoney.com/api/qt/ulist.np/get?secids=" + secids +
             "&fields=f2,f3,f4,f5,f6,f12,f13,f14,f124")
        j = sess.get(u, headers=hdr, timeout=10).json()
        lat = (time.perf_counter() - t0) * 1000
        data = (j.get("data") or {}).get("diff") or []
        rec("B_push2_ulist_np", rnd, len(data) == 3, round(lat), len(data),
            {"fields": "f2价 f3涨跌% f4变动 f5量 f6额 f12码 f13市场 f14名 f124时间戳(unix)",
             "sample": data})
    except Exception as e:  # noqa: BLE001
        rec("B_push2_ulist_np", rnd, False, err=f"{type(e).__name__}: {str(e)[:300]}")


# pytdx 自带行情服务器列表偏旧，首轮全挂时回退到此手工列表（119.147/202.100 系深圳电信经典节点）
TDX_SERVERS_FALLBACK = [("119.147.212.81", 7709), ("124.71.187.72", 7709),
                        ("122.51.120.51", 7709), ("110.41.147.114", 7709)]


def probe_pytdx(rnd):
    from pytdx.hq import TdxHq_API
    stocks = [(m, c.split(".")[0]) for c, m, _, _ in SYMBOLS]
    servers = []
    try:
        from pytdx.config.hosts import hq_hosts
        servers = [(h.ip, h.port) for h in hq_hosts[:6]]
    except Exception:  # noqa: BLE001
        try:
            from pytdx.config.hosts import hq_servers
            servers = [(s[1], s[2]) for s in hq_servers[:6]]
        except Exception:  # noqa: BLE001
            servers = []
    servers = servers + TDX_SERVERS_FALLBACK
    tried, errs = 0, []
    for ip, port in servers[:8]:
        # 先 TCP 握手探测（pytdx connect 超时行为不可靠，socket 预筛更快定位）
        try:
            s = socket.create_connection((ip, port), timeout=4)
            s.close()
        except Exception as e:  # noqa: BLE001
            errs.append(f"{ip}:{port} tcp_fail {type(e).__name__}")
            continue
        tried += 1
        api = TdxHq_API()
        t0 = time.perf_counter()
        try:
            with api.connect(ip, port, time_out=6):
                data = api.get_security_quotes(stocks)
            lat = (time.perf_counter() - t0) * 1000
            if data:
                rec("C_pytdx_hq", rnd, True, round(lat), len(data),
                    {"server": f"{ip}:{port}", "tcp_prefiltered": tried,
                     "sample_603235": data[-1],
                     "has_server_ts": any("utime" in d or "time" in d for d in data)})
                return
            errs.append(f"{ip}:{port} empty_response")
        except Exception as e:  # noqa: BLE001
            errs.append(f"{ip}:{port} api_fail {type(e).__name__}: {str(e)[:120]}")
        finally:
            try:
                api.disconnect()
            except Exception:  # noqa: BLE001
                pass
    rec("C_pytdx_hq", rnd, False, rows=tried,
        err=f"全部服务器失败 tried_tcp_ok={tried}; errs={errs[:6]}")


def probe_sina(rnd):
    import requests
    codes = ",".join(s[2] for s in SYMBOLS)
    t0 = time.perf_counter()
    try:
        r = requests.get(f"http://hq.sinajs.cn/list={codes}",
                         headers={"Referer": "https://finance.sina.com.cn",
                                  "User-Agent": "Mozilla/5.0"},
                         timeout=10)
        r.encoding = "gbk"
        lat = (time.perf_counter() - t0) * 1000
        lines = [ln for ln in r.text.strip().split("\n") if '="' in ln]
        parsed = {}
        for ln in lines:
            name, payload = ln.split('="', 1)
            parts = payload.rstrip('";').split(",")
            parsed[name.split("_")[-1]] = {
                "name": parts[0], "open": parts[1], "prev_close": parts[2],
                "price": parts[3], "high": parts[4], "low": parts[5],
                "volume_hand": parts[8], "amount": parts[9],
                "quote_date": parts[30] if len(parts) > 30 else None,
                "quote_time": parts[31] if len(parts) > 31 else None}
        ok = len(parsed) == 3 and all(v["price"] not in ("", "0.000") for v in parsed.values())
        rec("D_sina_rt", rnd, ok, round(lat), len(parsed),
            {"note": "rt_realtime_poll 实际 L1 通道（PM-588 误称 pytdx，此为修正实测）",
             "parsed": parsed})
    except Exception as e:  # noqa: BLE001
        rec("D_sina_rt", rnd, False, err=f"{type(e).__name__}: {str(e)[:300]}")


def main():
    print(f"DS-DE-206 探针启动 {now_iso()} rounds={ROUNDS}", flush=True)
    for rnd in range(1, ROUNDS + 1):
        # 顺序：先轻量（sina/push2/pytdx），后重量（akshare 全市场）
        probe_sina(rnd)
        probe_push2(rnd)
        probe_pytdx(rnd)
        probe_akshare(rnd)
        if rnd < ROUNDS:
            time.sleep(SLEEP_S)
    print(f"DS-DE-206 探针完成 {now_iso()} -> {RAW}", flush=True)


if __name__ == "__main__":
    main()
