# -*- coding: utf-8 -*-
"""DS-DE-043 前置探针：①两融接口可达性 ②trade_calendar 全交易日 ③与现有 597 日关系（只读）。"""
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, "data/sl-dev005")
import fetch_margin_em as fm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASOF_MAX = "2026-11-06"
START = "2010-04-20"

# ② trade_calendar 全交易日（只读生产库）
con = sqlite3.connect(f"file:{ROOT / 'data/fusiontrader.db'}?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
all_open = [r[0] for r in con.execute(
    "SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date>=? AND trade_date<=? "
    "ORDER BY trade_date", (START, ASOF_MAX))]
print(f"[cal] is_open=1 交易日 {START}~{ASOF_MAX}: {len(all_open)} 天 "
      f"({all_open[0]}~{all_open[-1]})")

# 现有 hist 表 597 日
mcon = sqlite3.connect(f"file:{ROOT / 'data/store_sys_margin.db'}?mode=ro", uri=True)
mcon.execute("PRAGMA query_only=1")
hist_dates = [r[0] for r in mcon.execute(
    "SELECT DISTINCT trade_date FROM sys_margin_stock_daily_hist ORDER BY trade_date")]
hist_rows = mcon.execute("SELECT COUNT(*) FROM sys_margin_stock_daily_hist").fetchone()[0]
mcon.close()
hist_set = set(hist_dates)
print(f"[hist] 现有 {len(hist_dates)} 日 / {hist_rows} 行 ({hist_dates[0]}~{hist_dates[-1]})")

target = [d for d in all_open if d not in hist_set]
have = [d for d in all_open if d in hist_set]
print(f"[gap] 目标集合内需补 {len(target)} 天；已在现有 597 内 {len(have)} 天；"
      f"现有 597 中不在目标范围(应=0) {len(hist_set - set(all_open))} 天")

# 每年分布
from collections import Counter
yc = Counter(d[:4] for d in all_open)
print("[cal] 每年交易日:", dict(sorted(yc.items())))

# ① 接口可达性：抽 3 个不在现有 597 内的日期 + 1 个已有日期
probes = ["2011-05-11", "2016-09-21", "2021-03-17", "2026-10-29"]
print("\n[probe] 两融接口 RPTA_WEB_RZRQ_GGMX 可达性：")
out = {"as_of": time.strftime("%Y-%m-%d %H:%M:%S"), "all_open_days": len(all_open),
       "hist_days": len(hist_dates), "hist_rows": hist_rows,
       "gap_days": len(target), "probes": []}
ok = 0
for d in probes:
    t = time.time()
    try:
        data, pages, count = fm._em_get(d, 1)
        ok += 1
        print(f"  {d}: ok count={count} pages={pages} rows_p1={len(data)} "
              f"({round(time.time()-t,1)}s)")
        out["probes"].append({"date": d, "ok": True, "count": count,
                              "pages": pages, "rows_p1": len(data)})
    except Exception as e:
        print(f"  {d}: ERR {type(e).__name__}: {str(e)[:120]}")
        out["probes"].append({"date": d, "ok": False,
                              "error": f"{type(e).__name__}: {str(e)[:200]}"})
print(f"\n[probe] 可达 {ok}/{len(probes)}")
out["probe_ok"] = ok
Path(ROOT / "data/de043").mkdir(parents=True, exist_ok=True)
(ROOT / "data/de043/probe_de043.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("-> data/de043/probe_de043.json")
