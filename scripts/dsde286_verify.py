#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-286 独立验证（写库后，快照为写前参照）— 数据工程
写库运行在 EXCEPT 绑定 bug 后中断（UPDATE 已提交、evidence_profile 未落盘）；
本脚本用修正后 SQL EXCEPT 完成验证并重建 evidence_profile.json（实测算出，非编造）。
"""
import hashlib
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
SNAP = ROOT / "data" / "dsde286" / "backup_dsde286_20261206_231935.db"
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "dsde286"
CODES = ["sh.600082", "sh.600094", "sh.600513", "sh.600596", "sh.600758", "sh.601975",
         "sz.000001", "sz.000488", "sz.000921", "sz.002181",
         "sz.300150", "sz.300477", "sz.301192", "sz.301321"]
ALLC = "code,trade_date,open,high,low,close,volume,amount,vendor,source,filled,filled_span,adj_factor,level_tag"


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


spec = importlib.util.spec_from_file_location(
    "routeA", ROOT / "scripts" / "dsde200_backfill_adjfactor_routeA.py")
ra = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ra)

# 1) 从快照（写前污染态）探测 610 键 + 期望 routeA
sc = sqlite3.connect(f"file:{SNAP.as_posix()}?mode=ro&immutable=1", uri=True)
events = ra.load_gbbq_events()
keys, routeA_map, old_map = [], {}, {}
for code in CODES:
    rows = sc.execute(
        "SELECT trade_date,adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL",
        (code,)).fetchall()
    dcl = ra.load_day_closes(code)
    dates, closes = dcl
    fs = ra.compute_factor_series(code, dates, closes, events.get(code, []))
    for td, db in rows:
        d = int(td.replace("-", ""))
        if d in fs and fs[d] > 1e-9 and abs(db / fs[d] - 1.0) > 1e-6:
            keys.append((code, td))
            routeA_map[(code, td)] = fs[d]
            old_map[(code, td)] = db
print(f"[1] 快照探测 610 键: {len(keys)}", flush=True)

# 2) 现库（read-only）+ ATTACH 快照
cc = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
cc.execute(f"ATTACH DATABASE 'file:{SNAP.as_posix()}?mode=ro&immutable=1' AS snap")
params = [x for kv in keys for x in kv] * 2  # 两个 NOT IN，各 610 对

# 3) 范围锁：全表 EXCEPT（无 NOT IN，sort 式集合差，返回仅差异行）→ 校验全部 ∈ 610 集
diff_cur = cc.execute(
    f"SELECT {ALLC} FROM stock_daily EXCEPT SELECT {ALLC} FROM snap.stock_daily").fetchall()
diff_snap = cc.execute(
    f"SELECT {ALLC} FROM snap.stock_daily EXCEPT SELECT {ALLC} FROM stock_daily").fetchall()
keys610 = set(keys)
outside_cur = [r for r in diff_cur if (r[0], r[1]) not in keys610]
outside_snap = [r for r in diff_snap if (r[0], r[1]) not in keys610]
print(f"[3] 差异行: 现库侧={len(diff_cur)} 快照侧={len(diff_snap)}; "
      f"行外（范围锁）: {len(outside_cur)}/{len(outside_snap)}（0=锁死）", flush=True)

# 4) 610 行现库值 = routeA + level_tag=advice + 旧值对照
bad, before_after = [], []
for k in keys:
    cur = cc.execute("SELECT adj_factor,level_tag FROM stock_daily WHERE code=? AND trade_date=?", k).fetchone()
    if cur is None or abs(cur[0] - routeA_map[k]) > 1e-6 or cur[1] != "advice":
        bad.append((k, cur))
    before_after.append({"code": k[0], "trade_date": k[1], "old": old_map[k], "new_routeA": routeA_map[k]})
print(f"[4] 610 行=routeA 核对: bad={len(bad)}（0=PASS）", flush=True)

# 5) md5 前后（快照=写前，现库=写后）
m_before, m_after = md5(SNAP), md5(DB)
print(f"[5] md5 {m_before[:16]} → {m_after[:16]} DIFF={m_before != m_after}", flush=True)

# 6) 重建 evidence_profile.json + pollution_before_after.json
prof = {
    "task": "DS-DE-286", "script": "dsde286_rewrite_c1_pollution.py", "codes": CODES,
    "mode": "write", "recovered": True,
    "recover_note": "写库运行在 EXCEPT 绑定 bug 后中断（UPDATE 610 已提交）；本文件按快照/现库实态重建，md5/对账/范围锁均实测算出",
    "snapshot": str(SNAP), "md5": {"before": m_before, "after": m_after, "changed": m_before != m_after},
    "detection": {"total": len(keys), "codes_9rows": len(set(c for c, _ in keys) - {"sz.000001"}),
                  "sz000001_rows": sum(1 for c, _ in keys if c == "sz.000001")},
    "after_write": {"updated": len(keys), "range_lock": {"diff_cur": len(diff_cur),
                                                         "diff_snap": len(diff_snap),
                                                         "changed_outside": len(outside_cur) + len(outside_snap)},
                    "bad_610_verify": len(bad)},
}
(OUT / "evidence_profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
(OUT / "pollution_before_after.json").write_text(
    json.dumps({"total": len(before_after), "rows": before_after}, ensure_ascii=False,
               indent=2, default=str), encoding="utf-8")
print(f"[6] 重建 evidence_profile.json + pollution_before_after.json（610 行前后对照）")
assert len(outside_cur) == 0 and len(outside_snap) == 0 and len(bad) == 0, "验证未全过"
print("[PASS] DS-DE-286 验证全部通过")
cc.close()
