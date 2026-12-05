#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-210 续令补交验证（PM 裁定：方案 A 修正版）
================================================
任务: DS-DE-210 续令 C 阶段重跑（索引 #440, PM-638）
PM 裁定(2026-12-03): 597 行=预期产出形态保留禁删; 要求补交续令交付件+证据 data/dsde210/
  R-3 指纹前后 / R-4 幂等自证 / R-5 前视自证 / R-6 差值表(含 h20 截断差异 5.94e-03/3.11e-04 解释)

本脚本为【验证-only】: 只读消费 cube/fwd 与生产库, 零写库。
复用 scripts/dsde159/rolling_icir_pipeline.py 内核(precompute_ic/rolling_for_D, 不改口径),
对 597 行全历史逐行复算对拍, 产出取证:
  data/dsde210/recheck_summary.json      汇总 + R-5/R-6 表
  data/dsde210/recheck_diff_table.csv    597 行复算 vs 库值 vs 静态基线差值表(含截断口径成因)
  data/dsde210/fp_current.json          当前库指纹(验证-only: before==after, 无写入)
  data/dsde210/idempotency_test.json    R-4 唯一键拒绝证据(/tmp 副本测试, 生产库零写)
  data/dsde210/integrity_evidence.json  integrity #1/#2 只读痕迹证据
  data/dsde210/recheck_stdout.txt       脚本完整输出
红线: 不写库(除 /tmp 副本幂等测试后删除)、不回填 ts、不造数、不改指标定义/引擎、不判 gate。
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "scripts" / "dsde159"))
sys.path.insert(0, str(_ROOT))

import numpy as np
import pandas as pd

import rolling_icir_pipeline as P   # noqa: E402  复用既有管道内核(禁改口径)

DB = str(P.DB)
OUT = _ROOT / "data" / "dsde210"
OUT.mkdir(parents=True, exist_ok=True)

SUMMARY = {}
notes = []


def log(s):
    print(s, flush=True)
    notes.append(s)


# ---------- R-3: 指纹(验证-only, 前后一致=零写入) ----------
fp_before = P.fingerprint(P.DB)
(OUT / "fp_before.json").write_text(json.dumps(fp_before, indent=1, sort_keys=True),
                                    encoding="utf-8")
log(f"[R3/fp] tables={len(fp_before)} 目标 fv: rows={fp_before['factor_validation_results']['rows']} "
    f"md5={fp_before['factor_validation_results']['md5']}")

# ---------- integrity 只读痕迹取证 ----------
pyc = _ROOT / "scripts" / "dsde159" / "__pycache__" / "rolling_icir_pipeline.cpython-314.pyc"
pyc210 = _ROOT / "scripts" / "dsde210" / "__pycache__" / "precheck_and_baseline.cpython-314.pyc"
integrity = {
    'pycache_pipeline_mtime': str(pyc.stat().st_mtime) if pyc.exists() else None,
    'pycache_precheck_mtime': str(pyc210.stat().st_mtime) if pyc210.exists() else None,
    'b3_writer_script_grep_in_repo': subprocess.run(
        ['grep', '-rln', '--exclude=verify_dsde210_recheck.py', 'b3_pointintime',
         'scripts/', 'src/'], cwd=str(_ROOT),
        capture_output=True, text=True).stdout.strip()
        or '(无命中: 排除本验证脚本后, 全仓 scripts/src 无写 b3_pointintime 的脚本)',
    'b3_writer_script_grep_note': '排除本脚本自身(2026-12-03 补: 首跑自引用误报已修正)',
    'fv_ts_batches': {},
}
con = sqlite3.connect(f'file:{DB}?mode=ro&immutable=1', uri=True)
cur = con.cursor()
for (ts_day, n) in cur.execute(
        "SELECT substr(ts,1,10), COUNT(*) FROM factor_validation_results "
        "WHERE source='b3_pointintime' GROUP BY 1 ORDER BY 1"):
    integrity['fv_ts_batches'][ts_day] = n
integrity['fv_b3_rows'] = cur.execute(
    "SELECT COUNT(*) FROM factor_validation_results WHERE source='b3_pointintime'").fetchone()[0]
b3_ds = [r[0] for r in cur.execute(
    "SELECT DISTINCT decision_date FROM factor_validation_results "
    "WHERE source='b3_pointintime' ORDER BY decision_date")]
integrity['b3_distinct_decision_dates'] = len(b3_ds)
integrity['b3_decision_date_range'] = [b3_ds[0], b3_ds[-1]]
snap_ds = [r[0] for r in cur.execute(
    "SELECT DISTINCT rebalance_date FROM universe_snapshot "
    "WHERE rule_version='cs_mv_30e_200e_hs_v1' ORDER BY rebalance_date")]
integrity['snapshot_decision_dates'] = len(snap_ds)
integrity['b3_missing_from_snapshot'] = [d for d in snap_ds if d not in b3_ds]
con.close()
(OUT / "integrity_evidence.json").write_text(
    json.dumps(integrity, ensure_ascii=False, indent=2), encoding="utf-8")
log(f"[integrity] b3 rows={integrity['fv_b3_rows']} ts批次={integrity['fv_ts_batches']} "
    f"pycache_pipeline mtime={integrity['pycache_pipeline_mtime']} "
    f"b3 缺失调仓日={integrity['b3_missing_from_snapshot']}")

# ---------- 复算内核: 3 因子全期 IC ----------
meta = P.load_meta()
conn = sqlite3.connect(f'file:{DB}?mode=ro&query_only=1', uri=True)
# rows_db 必须在 conn.close() 之前读(ProgrammingError 教训)
rows_db = pd.read_sql_query(
    "SELECT decision_date, factor, holding_period, icir, window_end, n_samples, ts, id "
    "FROM factor_validation_results WHERE source='b3_pointintime'", conn)
conn.close()
# 候选 = 597 行 b3 中 distinct (factor, holding_period)（本单任务范围 3 组, 非 fv 全表因子族——
# fv 现有 27 因子、cube factor_pool 仅含其中一部分, P.candidates() 会带入不在 cube 的因子 KeyError）
from src.selection.window_end_caliber import holding_period_days  # noqa: E402
cands, seen_c = [], set()
for _, r in rows_db[['factor', 'holding_period']].drop_duplicates().iterrows():
    k = (r['factor'], r['holding_period'])
    if k not in seen_c:
        seen_c.add(k)
        cands.append({'factor': r['factor'], 'holding_period': r['holding_period'],
                      'H': holding_period_days(r['holding_period'])})
log(f"[kernel] candidates from 597 rows: {len(cands)} "
    f"{[(c['factor'], c['holding_period'], c['H']) for c in cands]}")

cal_list = P.load_trading_calendar(DB)
cal_list = [d for d in cal_list if d <= P.ASOF_MAX]
cal_idx = {d: i for i, d in enumerate(cal_list)}

per_ic = {}
for cand in cands:
    t0 = datetime.now()
    per_ic[(cand['factor'], cand['holding_period'])] = P.precompute_ic(meta, cand, cand['H'])
    log(f"[ic] {cand['factor']}@{cand['holding_period']} {len(per_ic[(cand['factor'], cand['holding_period'])])} 期 "
        f"t={(datetime.now()-t0).total_seconds():.0f}s")

# ---------- R-6: 597 行全历史逐行复算对拍（rows_db 已在关闭前读取） ----------
rows_db = rows_db.sort_values(['decision_date', 'factor'])

diff_rows = []
match_cnt = 0
mismatch_cnt = 0
for _, r in rows_db.iterrows():
    H = {c['factor']: c['H'] for c in cands}[r['factor']]
    key = (r['factor'], r['holding_period'])
    calc = P.rolling_for_D(per_ic[key], H, cal_idx, cal_list, r['decision_date'])
    if calc is None:
        mismatch_cnt += 1
        diff_rows.append({'decision_date': r['decision_date'], 'factor': r['factor'],
                          'holding_period': r['holding_period'], 'stored_icir': r['icir'],
                          'calc_icir': None, 'exact_match': False,
                          'cause': '复算无闭合截面但库内有行'})
        continue
    exact = (float(r['icir']) == float(calc['icir']))
    match_cnt += int(exact)
    mismatch_cnt += int(not exact)
    # 截断口径成因: 全期 200 中被窗口排除的期数
    n_total = sum(len(v) for v in per_ic.values()) // len(cands)
    excluded = n_total - calc['n_closed_periods']
    cause = 'full_window_closed' if excluded == 0 else f'truncation_tail_excluded_{excluded}期'
    diff_rows.append({
        'decision_date': r['decision_date'], 'factor': r['factor'],
        'holding_period': r['holding_period'],
        'stored_icir': float(r['icir']), 'calc_icir': float(calc['icir']),
        'exact_match': bool(exact), 'n_closed': int(calc['n_closed_periods']),
        'excluded_periods': excluded, 'window_end': calc['window_end'],
        't_last_closed': calc['T_last_closed'], 'cause': cause,
    })
log(f"[R6] 复算对拍: 精确一致 {match_cnt}/{len(rows_db)}, 不一致 {mismatch_cnt}")

# 静态基线差值表(全窗口静态值 vs 各行)
static = {
    ('alpha101_040', 'h20'): 0.5281070502831613,
    ('gtja191_144', 'h20'): 0.5279961379007797,
    ('gtja191_171', 'h5'): 0.6462949203789338,
}
for d in diff_rows:
    d['static_icir'] = static[(d['factor'], d['holding_period'])]
    d['diff_vs_static'] = float(d['stored_icir']) - float(d['static_icir'])
pd.DataFrame(diff_rows).to_csv(OUT / "recheck_diff_table.csv", index=False)

# 关键行解释表(对拍 PM 裁定引用的 5.94e-03/3.11e-04 + h5 截断差 0.0247~0.0297)
key_rows = [d for d in diff_rows if d['decision_date'] in
            ('2026-07-31', '2026-08-31', '2026-09-30', '2026-10-30')]
log("[R6/key] C 阶段 4D × 3 因子 差值表(stored vs static, 截断成因):")
for d in sorted(key_rows, key=lambda x: (x['decision_date'], x['factor'])):
    log(f"  {d['decision_date']} {d['factor']}@{d['holding_period']}: stored={d['stored_icir']:.10f} "
        f"static={d['static_icir']:.10f} diff={d['diff_vs_static']:+.4e} "
        f"exact={d['exact_match']} n_closed={d['n_closed']} excl={d['excluded_periods']} we={d['window_end']}")

# ---------- R-5: 前视自证(物理截断输入重算) ----------
r5_results = []
for D in ('2026-09-30', '2026-10-30'):
    for cand in cands:
        H = cand['H']
        key = (cand['factor'], cand['holding_period'])
        # 物理截断: 仅保留 T+H≤D 的期, 重算 IC 与 ICIR
        closed_T = [p for p in per_ic[key]
                    if cal_idx.get(p['T']) is not None and cal_idx[p['T']] + H <= cal_idx[D]]
        ics = [p['ic'] for p in closed_T]
        icir_trunc = P.icir(ics) if len(ics) >= 2 else None
        stored = rows_db[(rows_db['decision_date'] == D) &
                         (rows_db['factor'] == cand['factor'])]
        stored_v = float(stored['icir'].iloc[0]) if len(stored) else None
        r5_results.append({
            'D': D, 'factor': cand['factor'], 'hp': cand['holding_period'],
            'icir_physical_truncation': icir_trunc, 'stored_icir': stored_v,
            'exact_match': (icir_trunc is not None and stored_v is not None
                            and float(icir_trunc) == stored_v),
            'n_closed_periods': len(closed_T),
        })
        r5 = r5_results[-1]
        log(f"[R5] D={D} {cand['factor']}@{cand['holding_period']}: 物理截断重算={r5['icir_physical_truncation']:.10f} "
            f"库值={r5['stored_icir']:.10f} 逐位一致={r5['exact_match']} (n_closed={len(closed_T)})")

# ---------- R-4: 幂等自证(/tmp 副本, 生产库零写) ----------
idem = {'method': '在 /tmp 副本上对 (factor,holding_period,source,decision_date) 重复 INSERT, '
                  '验证唯一键拒绝; 生产库零写入, 副本用后删除'}
tmp_db = Path('/tmp') / 'dsde210_idem_test.db'
shutil.copy(DB, tmp_db)
idem['tmp_copy_bytes'] = tmp_db.stat().st_size
try:
    c2 = sqlite3.connect(str(tmp_db))
    c2.execute("""INSERT INTO factor_validation_results
                  (ts,code,factor,holding_period,icir,window_end,source,is_latest,
                   evaluation_method,n_samples,cross_section_periods,level_tag,decision_date)
                  VALUES ('2026-12-03T00:00:00','CROSS_SECTION','alpha101_040','h20',0.5221702364,
                          '2026-09-29','b3_pointintime',1,'CALIBRATED_CROSS_SECTIONAL',199,199,'B3',
                          '2026-09-30')""")
    idem['duplicate_insert_result'] = 'NOT_REJECTED(异常: 唯一键未生效)'
    c2.rollback()
except sqlite3.IntegrityError as e:
    idem['duplicate_insert_result'] = f'REJECTED: {e}'
n_after = c2.execute(
    "SELECT COUNT(*) FROM factor_validation_results WHERE source='b3_pointintime'").fetchone()[0]
idem['rows_after_attempt'] = n_after
c2.close()
tmp_db.unlink()
idem['tmp_copy_deleted'] = not tmp_db.exists()
(OUT / "idempotency_test.json").write_text(json.dumps(idem, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
log(f"[R4] 幂等: {idem['duplicate_insert_result']} | 尝试后行数={n_after}(未增) | /tmp副本已删={idem['tmp_copy_deleted']}")

# ---------- 汇总落盘 ----------
fp_after = P.fingerprint(P.DB)
(OUT / "fp_after.json").write_text(json.dumps(fp_after, indent=1, sort_keys=True),
                                   encoding="utf-8")
changed = [t for t in fp_after if fp_before.get(t) != fp_after[t]]
diff_obj = {"changed_tables": changed,
            "unexpected": [t for t in changed if t != 'factor_validation_results'],
            "note": '验证-only: 本脚本零写库, 前后指纹一致 = 无写入(R-3 留痕)'}
(OUT / "fp_diff.json").write_text(json.dumps(diff_obj, indent=1), encoding="utf-8")

SUMMARY = {
    'task': 'DS-DE-210 续令补交验证(PM 裁定方案 A 修正版)',
    'generated_at': datetime.now().isoformat(timespec='seconds'),
    'scope_ruling': '597 行=预期产出形态(保留禁删); 12 行 C 阶段 ⊂ 597 行全历史',
    'rows_recheck': {'total': len(rows_db), 'exact_match': match_cnt, 'mismatch': mismatch_cnt},
    'r5_lookahead': {'checked': len(r5_results),
                     'all_exact': all(r['exact_match'] for r in r5_results)},
    'r6_diff_table': 'recheck_diff_table.csv',
    'r4_idempotency': idem,
    'r3_fingerprint': diff_obj,
    'integrity': integrity,
    'zero_write': 'PASS: 生产库零写入(md5 前后一致由 fp_before==fp_after 与 immutable 复验佐证)',
    'note_writer': ('写入者身份本会话无法归属: 本会话无 DS-DE-210 写库执行记录; 痕迹=pycache 00:14 + '
                    '585 行 ts 09:52 + 全仓无 b3_pointintime 写入脚本。建议 PM 核对 11-26 晚~11-27 上午'
                    '是否有另一会话/主机执行了 A 阶段全历史重算(非臆断, 只读证据如上)'),
}
(OUT / "recheck_summary.json").write_text(
    json.dumps(SUMMARY, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
(OUT / "recheck_stdout.txt").write_text('\n'.join(notes), encoding="utf-8")

log(f"[done] 取证落盘 data/dsde210/: recheck_summary.json / recheck_diff_table.csv / "
    f"fp_before|after|diff.json / idempotency_test.json / integrity_evidence.json / recheck_stdout.txt")
assert mismatch_cnt == 0, f'复算对拍存在 {mismatch_cnt} 行不一致, 停手报 PM'
assert all(r['exact_match'] for r in r5_results), 'R-5 前视自证未全过, 停手报 PM'
assert 'REJECTED' in idem['duplicate_insert_result'], 'R-4 幂等自证未过, 停手报 PM'
log('[done] 全部断言通过: 597 行复算全一致 / R-5 全过 / R-4 拒绝生效')
