# -*- coding: utf-8 -*-
"""DS-DE-052 · L5 板块接口正式判定（数据工程）
东财 push2 clist `fs=m:90+t:2+f:!50`（行业板块，TR-004 板块热力图需求源）。
只读探测：零写库、零改 src/、零改 registry。产物落 data/de052/l5_formal_probe.json（追加写，不覆盖）。
代理策略：依 AR-001 生产代理裁定，首选 trust_env=False 直连；失败回退系统代理并记录成功模式。
注意：执行日 2026-11-14（周六·非交易日）——可达性/字段/限频可正式判定；
「盘中 5s 推进」须真盘中复测，本脚本如实登记快照数据性质，不冒充盘中。
"""
import datetime
import json
import statistics
import time
from pathlib import Path

import requests

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT_DIR = ROOT / "data" / "de052"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT = OUT_DIR / "l5_formal_probe.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

BASE = ("https://push2.eastmoney.com/api/qt/clist/get"
        "?pn=1&po=1&np=1&fltt=2&invt=2&fid=f3"
        "&fs=m:90+t:2+f:!50")
FIELDS_CORE = "f2,f3,f4,f6,f12,f14,f104,f105,f128,f136,f140"
FIELDS_WIDE = ("f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,"
               "f18,f20,f21,f104,f105,f128,f136,f140,f207,f222")


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def make_session(trust_env):
    s = requests.Session()
    s.trust_env = trust_env  # False = 忽略系统代理直连（AR-001）
    return s


def get_json(url, timeout=8):
    """先直连（trust_env=False），失败回退系统代理；返回 (data, mode, http, elapsed_ms)。"""
    err = []
    for mode, trust in (("direct", False), ("system_proxy", True)):
        try:
            t0 = time.perf_counter()
            r = make_session(trust).get(url, timeout=timeout, headers=UA)
            ms = round((time.perf_counter() - t0) * 1000)
            if r.status_code == 200:
                return r.json(), mode, r.status_code, ms
            err.append(f"{mode}: http {r.status_code}")
        except Exception as e:
            err.append(f"{mode}: {str(e)[:120]}")
    return None, "FAILED", None, None, err


out = {
    "task": "DS-DE-052 任务1 · L5 板块接口正式判定",
    "probe_date": datetime.date.today().isoformat(),
    "trading_day": False,  # 2026-11-14 周六，非交易日（判据：周末；库内 trade_calendar 2010-01-04~2026-12-31 周六不开市）
    "note_snapshot": "非交易日返回为上一交易日（2026-11-13 周五）收盘快照；"
                     "可达性/字段/限频判定不受影响；「盘中 5s 推进」须真盘中复测，不冒充。",
    "started_at": now(),
}

# ---- 1) 可达性 + 全量板块行数 ----
d, mode, http, ms = get_json(f"{BASE}&pz=500&fields={FIELDS_WIDE}")[:4] if True else (None,)*4
rows = ((d or {}).get("data") or {}).get("diff") or []
total = ((d or {}).get("data") or {}).get("total")
out["reachability"] = {
    "url_fs": "m:90+t:2+f:!50", "http": http, "mode": mode,
    "rows": len(rows), "server_total": total, "elapsed_ms": ms,
    "verdict": ("可达" if len(rows) > 10 else "未取得有效板块列表"),
}

# ---- 2) 字段口径：逐列非空率（对照 TR-004 板块热力图需求）----
def col_stat(key):
    vals = [r.get(key) for r in rows]
    non_null = [v for v in vals if v not in (None, "-", "", 0)]
    return {"present": key in (rows[0] if rows else {}),
            "non_null": len(non_null), "of": len(vals),
            "samples": [r.get(key) for r in rows[:3]]}

MEANING = {
    "f12": "板块代码", "f14": "板块名称", "f2": "板块最新价(指数)",
    "f3": "涨跌幅%", "f4": "涨跌额", "f6": "总市值(元)",
    "f5": "成交量", "f8": "换手率", "f10": "市盈率(动)",
    "f104": "上涨家数", "f105": "下跌家数",
    "f128": "领涨股名称", "f136": "领涨股涨跌幅%", "f140": "领涨股代码",
    "f20": "流通市值", "f21": "?", "f207": "领涨股2名称?", "f222": "?",
}
fields = {k: {**col_stat(k), "meaning": MEANING.get(k, "未标注")} for k in MEANING}
out["fields"] = fields
out["field_gap_notes"] = [
    "板块「成分股清单」不在 clist 返回内——热力图主体（板块名+涨跌幅着色）可支撑；"
    "点击板块看成分需另调 push2 clist fs=b:BKxxxx 成分接口（本单不展开，登记为已知边界）。",
    "f20/f21/f207/f222 语义未在既有文档定版，按「未标注」登记，不得臆断入库口径。",
]

# ---- 3) 限频耐受：TR-004 设计节奏 5s×12 轮；再压 1s×6 轮（克制，触发即停）----
def poll_series(interval, n, tag):
    lat = []
    fails = []
    for i in range(n):
        d2, m2, h2, ms2 = get_json(f"{BASE}&pz=100&fields={FIELDS_CORE}")[:4] if True else (None,)*4
        rws = ((d2 or {}).get("data") or {}).get("diff") or []
        if h2 == 200 and len(rws) > 10:
            lat.append(ms2)
        else:
            fails.append({"i": i, "http": h2, "mode": m2})
            if len(fails) >= 2:
                break
        time.sleep(interval)
    return {"tag": tag, "interval_s": interval, "planned": n, "done": len(lat) + len(fails),
            "ok": len(lat), "fails": fails,
            "lat_ms_median": (round(statistics.median(lat)) if lat else None),
            "lat_ms_max": (max(lat) if lat else None)}

out["rate_limit"] = {
    "series_5s": poll_series(5, 12, "TR-004 设计节奏 5s/轮 × 12"),
    "series_1s": poll_series(1, 6, "耐受试探 1s/轮 × 6（触发限频即停）"),
}

# ---- 4) 延迟（链路级；盘中数据延迟须真盘中复测）----
out["latency_link"] = {
    "note": "本轮为响应耗时（HTTP 端到端），非盘中数据新鲜度延迟；后者=行情时间戳 vs 本地时间，须交易日盘中按 DS-DE-006 口径复测。",
    "samples_ms": [out["reachability"]["elapsed_ms"],
                   out["rate_limit"]["series_5s"]["lat_ms_median"],
                   out["rate_limit"]["series_1s"]["lat_ms_median"]],
}
out["finished_at"] = now()

# 落盘（追加段，不覆盖历史）
try:
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
except Exception:
    prev = {}
key = f"de052_l5_formal_{out['probe_date']}_{int(time.time())}"
prev[key] = out
OUT.write_text(json.dumps(prev, ensure_ascii=False, indent=1), encoding="utf-8")

print("saved:", OUT, "segment:", key)
print(json.dumps({
    "reachability": out["reachability"],
    "series_5s": {k: out["rate_limit"]["series_5s"][k] for k in ("ok", "fails", "lat_ms_median", "lat_ms_max")},
    "series_1s": {k: out["rate_limit"]["series_1s"][k] for k in ("ok", "fails", "lat_ms_median", "lat_ms_max")},
    "non_null_fields": [k for k, v in fields.items() if v["non_null"] > 0],
}, ensure_ascii=False, indent=1))
