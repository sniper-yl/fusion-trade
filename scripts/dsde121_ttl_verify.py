#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-121 · 任务块 C 验证：sina 因子缓存 TTL 新鲜度判定

验证两点：
  1. 陈旧缓存（mtime 距今 > TTL）→ 触发刷新（重新拉取并覆盖，hit=False/refreshed=True）
  2. 新鲜缓存（mtime 距今 <= TTL）→ 命中不重复拉取（hit=True/refreshed=False）

隔离：把模块 CACHE 重定向到临时目录 data/dsde121/ttl_cache/，不污染真实 data/dsde119/cache/。
TTL 取值依据见脚本 SINA_CACHE_TTL_SEC 注释（7 天）。
"""
import os
import sys
import json
import time
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
sys.path.insert(0, str(ROOT / "scripts"))
os.chdir(ROOT)

import dsde119_monthly_spotcheck as M

TTLDIR = ROOT / "data" / "dsde121" / "ttl_cache"
if TTLDIR.exists():
    shutil.rmtree(TTLDIR)
TTLDIR.mkdir(parents=True, exist_ok=True)
M.CACHE = TTLDIR                      # 重定向缓存目录（隔离验证）
SYM = "sh603035"
ck = TTLDIR / f"{SYM}_sina_hfqfactor.json"

result = {"task": "DS-DE-121 任务块C sina缓存TTL验证", "ttl_sec": M.SINA_CACHE_TTL_SEC,
          "ttl_days": M.SINA_CACHE_TTL_SEC / 86400, "sym": SYM, "cache_dir": str(TTLDIR)}

# ---- 场景1：陈旧缓存（把 mtime 回拨 TTL+1天）→ 应刷新 ----
# 先让 sina_factors 正常生成一份缓存（真实拉取一次）
data = M.sina_factors(SYM)
first_info = dict(M._LAST_SINA_CACHE_INFO)
result["场景1_首次生成"] = first_info
# 回拨 mtime 到 TTL+1 天前，模拟陈旧
old_ts = time.time() - (M.SINA_CACHE_TTL_SEC + 86400)
os.utime(ck, (old_ts, old_ts))
stale_mtime_before = datetime.fromtimestamp(ck.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
result["场景1_回拨后mtime"] = stale_mtime_before
# 再次调用：应判定陈旧→刷新（重新拉取覆盖，mtime 变新）
data2 = M.sina_factors(SYM)
info2 = dict(M._LAST_SINA_CACHE_INFO)
stale_mtime_after = datetime.fromtimestamp(ck.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
result["场景1_刷新后info"] = info2
result["场景1_刷新后mtime"] = stale_mtime_after
result["场景1_判定"] = {
    "陈旧缓存触发刷新(hit=False)": info2.get("hit") is False,
    "refreshed=True": info2.get("refreshed") is True,
    "was_stale=True": info2.get("was_stale") is True,
    "mtime由旧变新": stale_mtime_after != stale_mtime_before and info2["cache_mtime"] == stale_mtime_after,
}

# ---- 场景2：新鲜缓存 → 应命中不重复拉取 ----
mtime_before = ck.stat().st_mtime
mtime_str_before = datetime.fromtimestamp(mtime_before).strftime("%Y-%m-%d %H:%M:%S")
time.sleep(1.2)  # 确保若误刷新，mtime 会变化
data3 = M.sina_factors(SYM)
info3 = dict(M._LAST_SINA_CACHE_INFO)
mtime_str_after = datetime.fromtimestamp(ck.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
result["场景2_命中info"] = info3
result["场景2_判定"] = {
    "新鲜缓存命中(hit=True)": info3.get("hit") is True,
    "refreshed=False(未重拉)": info3.get("refreshed") is False,
    "mtime未变(未重写文件)": mtime_str_before == mtime_str_after == info3["cache_mtime"],
    "数据非空": len(data3) > 0,
}

# ---- 只读边界确认：脚本内零写生产库 SQL ----
src = (ROOT / "scripts" / "dsde119_monthly_spotcheck.py").read_text(encoding="utf-8")
import re
write_sql = [s for s in re.findall(r'"\s*(INSERT|UPDATE|DELETE|DROP|CREATE)\b', src, re.I)]
ro_mode = "mode=ro" in src
result["只读边界"] = {"零写SQL(INSERT/UPDATE/DELETE/DROP/CREATE)": len(write_sql) == 0,
                  "write_sql命中": write_sql, "mode=ro在位": ro_mode}
result["抽查源未改"] = {"复权主源": M.SRC_ADJ_MAIN, "复权抽查源": M.SRC_ADJ_EXT,
                  "流通主源": M.SRC_MV_MAIN, "流通抽查源": M.SRC_MV_EXT,
                  "REL_THRESHOLD": M.REL_THRESHOLD}

result["overall"] = all([
    *result["场景1_判定"].values(), *result["场景2_判定"].values(),
    result["只读边界"]["零写SQL(INSERT/UPDATE/DELETE/DROP/CREATE)"],
    result["只读边界"]["mode=ro在位"],
])
result["checked_at"] = datetime.now().isoformat(timespec="seconds")

out = ROOT / "data" / "dsde121" / "ttl_verify.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

print("=== DS-DE-121 任务块C TTL 验证 ===")
print(f"TTL = {result['ttl_days']:.0f} 天 ({M.SINA_CACHE_TTL_SEC}s)")
print(f"[场景1 陈旧缓存→刷新] {result['场景1_判定']}")
print(f"  回拨mtime={stale_mtime_before} → 刷新后={stale_mtime_after}")
print(f"[场景2 新鲜缓存→命中] {result['场景2_判定']}")
print(f"  mtime 前={mtime_str_before} 后={mtime_str_after}（未变=未重拉）")
print(f"[只读边界] {result['只读边界']}")
print(f"[抽查源/阈值未改] {result['抽查源未改']}")
print(f"\noverall: {'✅ ALL PASS' if result['overall'] else '❌ 存在 FAIL'}")
print(f"留证: {out}")
sys.exit(0 if result["overall"] else 1)
