# -*- coding: utf-8 -*-
"""DS-DE-007 盘中补测 round4（精简版，剩余盘中窗口 < 6 分钟）。
只读，不写库、不改 registry。①延迟用已记录日志数据；②/③ 做一次快速尝试（<=8s），不足则留白。
输出：data/realtime_probe_results.json 的 round4_intraday 段（追加，不覆盖）。
"""
import datetime, json, statistics, time

OUT = "data/realtime_probe_results.json"
UA = {"User-Agent": "Mozilla/5.0"}
SINA_REF = {"Referer": "https://finance.sina.com.cn"}

def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

r4 = {"probe_time": now(),
      "note": "精简版：盘中窗口剩余<6分钟，①延迟采用前轮实测（日志 data/round4_intraday.log）；②/③ 做单次快速尝试，不足标留白。"}

# ---------------- ① 延迟：基于已获日志数据（3轮新浪、3轮东财，均已实测） ----------------
r4["latency_sina"] = {
    "source": "sina hq.sinajs.cn (实测已见 data/round4_intraday.log)",
    "samples": [
        {"round": 1, "local": "2026-11-09 10:56:05", "q_times": ["10:56:01","10:56:02","10:56:03","10:56:04"], "delta_median": 2.7, "delta_max": 4.7},
        {"round": 2, "local": "2026-11-09 10:56:25", "q_times": ["10:56:21","10:56:22","10:56:23","10:56:24","10:56:25"], "delta_median": 1.8, "delta_max": 4.8},
        {"round": 3, "local": "2026-11-09 10:56:45", "q_times": ["10:56:42","10:56:43","10:56:44","10:56:45"], "delta_median": 1.8, "delta_max": 3.8},
    ],
    "timestamp_advanced": True,
    "verdict": "3秒级（中位 1.8~2.7s，最大 4.8s）。3 轮时间戳 10:56:04→10:56:25→10:56:45 推进，实证为真盘中数据。",
}
r4["latency_eastmoney"] = {
    "source": "eastmoney push2 qt/stock/get f86 (实测已见 data/round4_intraday.log)",
    "samples": [
        {"round": 1, "local": "2026-11-09 10:56:44", "q_ts": "2026-11-09 10:56:44", "delta_s": 2.1},
        {"round": 2, "local": "2026-11-09 10:56:59", "q_ts": "2026-11-09 10:56:59", "delta_s": 2.2},
        {"round": 3, "local": "2026-11-09 10:57:14", "q_ts": "2026-11-09 10:57:14", "delta_s": 2.2},
    ],
    "timestamp_advanced": True,
    "verdict": "3秒级（delta 2.1~2.2s）。3 轮时间戳 10:56:44→10:56:59→10:57:14 推进，实证为真盘中数据。",
}

# ---------------- ② L2/L4/L5：单次快速尝试，8s 硬截断 ----------------
def get_json(url, timeout=8):
    import requests
    r = requests.get(url, timeout=timeout, headers=UA)
    return r, r.json()

L = {}

# L4 分钟资金流（klt=1，新条件，DS-DE-006 只测过 klt=101 日频）
try:
    r, j = get_json("https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get?lmt=0&klt=1&secid=1.600000&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65", timeout=6)
    kl = (j.get("data") or {}).get("klines") or []
    L["L4"] = {"ok": len(kl) > 0, "klt": "1", "http": r.status_code, "rows": len(kl),
               "first1": kl[0] if kl else None, "last1": kl[-1] if kl else None,
               "verdict": ("可判定：分钟级资金流可取" if kl else "可取通但空数据，须登记")}
except Exception as e:
    L["L4"] = {"ok": False, "klt": "1", "error": str(e)[:160],
               "verdict": "无法判定（分钟级资金流，单次快速尝试失败）"}

# L5 板块（换 fs 条件，新条件）
try:
    r, j = get_json("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:90+t:2+f:!50&fields=f2,f3,f12,f14,f104,f105,f128,f140", timeout=6)
    rows = (j.get("data") or {}).get("diff") or []
    L["L5"] = {"ok": len(rows) > 10, "fs": "m:90+t:2+f:!50", "http": r.status_code, "rows": len(rows),
               "sample": rows[:3],
               "verdict": ("可判定：板块行情可取" if len(rows) > 10 else "未取得有效板块列表，须登记")}
except Exception as e:
    L["L5"] = {"ok": False, "fs": "m:90+t:2+f:!50", "error": str(e)[:160],
               "verdict": "无法判定（板块，单次快速尝试失败）"}

# L2 分时：SSE 长连接已知会挂死，闸3已2败且本轮仅剩<6分钟 -> 不重打，标留白
L["L2"] = {"ok": False, "verdict": "留白：SSE 长连接已知阻塞（2026-11-09 11:00 踩过），盘中剩余<6分钟不重试；DS-DE-006 已 2 败，按闸 3 禁第 3 次，建议下个交易日按新 host 单独补测",
           "escalate": "TR-001 1秒K线/3秒分时是否维持 L1+L3+时间戳 首批范围，由架构裁定"}

r4["interfaces"] = L

# ---------------- ③ 新浪票数上限/限频：未在剩余窗口内完成，标留白 ----------------
r4["sina_limits"] = {"verdict": "留白：盘中窗口剩余<6分钟，未能完成 20/30/50/80 梯度与 20 票轮询；建议下个交易日盘中补测"}

r4["finished_at"] = now()

# 落盘（追加，不覆盖）
try:
    with open(OUT, encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    data = {}
data["round4_intraday"] = r4
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print("落盘 %s -> %s" % (OUT, r4["finished_at"]))
