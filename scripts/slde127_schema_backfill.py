"""SL-DE-127 · 双口径落库基建：holding_period 标注 + C2 补录。

用途（数据工程 SL-DE-127）：
  任务① 两表加 holding_period 列（R7 只增不改，ALTER TABLE ADD COLUMN）。
  任务② C2 补录 gate1 已过因子验证记录（171@h5 / 040@h20 / 144@h20），每条带
        holding_period 标注，ts = gate1 实测完成时刻（禁回填到调仓日 2026-10-30 前）。

六步留痕：
  1. 备份（本脚本 --backup 用 SQLite 在线备份 API，一致性安全）
  2. 改前指纹（--fp-before，全库逐表）
  3. 主库 ALTER + 补录（--apply，写前先备份+指纹）
  4. 改后指纹（--fp-after）
  5. fp_diff（--diff，仅目标表变化、unexpected=[]）
  6. 自证（--verify，只读复跑查列/行/值）

红线：不造数（只落 gate1 实测记录）、ts 禁回填、不判 gate/admission、不升 active、
      不触 OOS、不改 src/factors 因子逻辑（schema 变更属 storage.py 迁移层）。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "slde127"

# gate1 实测完成时刻（取自 data/sldev034 产物 generated_at，禁回填）
TS_H5 = "2026-11-24T11:21:38"
TS_H20 = "2026-11-24T11:49:28"
AS_OF_REBALANCE = "2026-10-30"  # 前视死线参考：补录 ts 必须 > 此值

# C2 补录：仅 gate1 已过因子（数值取自 data/sldev034 gate1 产物，逐位核对）
# gtja191_171 h5 六门全过；alpha101_040 / gtja191_144 h20 六门全过
BACKFILL = [
    {  # 171@h5
        "ts": TS_H5, "code": "CROSS_SECTION", "factor": "gtja191_171",
        "ic": 0.030660275925312463, "rankic": 0.041915133479090816,
        "icir": 0.6462949203789338, "t_value": 9.139990416927278,
        "ic_win_rate": 0.8, "passed": 1, "holding_period": "h5",
        "cross_section_periods": 200, "min_period_n": 1376, "n_samples": 588717,
        "gates": {"G1_IC_RankIC": True, "G2_ICIR": True, "G3_t": True,
                  "G6_valid_periods": True, "G5_turnover": True,
                  "G6_IC_decay": True, "G7_corr_neutral": True},
        "monotonicity": {"note": "non-monotonic (diagnostic only)"},
        "decay_note": "gate1 h5 六门全过 + Bonferroni m=454 显著 (SL-DEV-032/034, AR-009 裁决③绑 h5)",
    },
    {  # 040@h20
        "ts": TS_H20, "code": "CROSS_SECTION", "factor": "alpha101_040",
        "ic": 0.036175909405138824, "rankic": 0.04408432412979017,
        "icir": 0.5281070502831613, "t_value": 7.468561528952968,
        "ic_win_rate": 0.69, "passed": 1, "holding_period": "h20",
        "cross_section_periods": 200, "min_period_n": 1378, "n_samples": 609998,
        "gates": {"G1_IC_RankIC": True, "G2_ICIR": True, "G3_t": True,
                  "G6_valid_periods": True, "G5_turnover": True,
                  "G6_IC_decay": True, "G7_corr_neutral": True},
        "monotonicity": {"note": "ideal"},
        "decay_note": "gate1 h20 六门全过 + Bonferroni 显著 (SL-DEV-034, AR-009 裁决②h20通道)",
    },
    {  # 144@h20
        "ts": TS_H20, "code": "CROSS_SECTION", "factor": "gtja191_144",
        "ic": 0.047305487684330474, "rankic": 0.09388137486637659,
        "icir": 0.5279961379007797, "t_value": 7.466992990998976,
        "ic_win_rate": 0.69, "passed": 1, "holding_period": "h20",
        "cross_section_periods": 200, "min_period_n": 1378, "n_samples": 609259,
        "gates": {"G1_IC_RankIC": True, "G2_ICIR": True, "G3_t": True,
                  "G6_valid_periods": True, "G5_turnover": True,
                  "G6_IC_decay": True, "G7_corr_neutral": True},
        "monotonicity": {"note": "ideal"},
        "decay_note": "gate1 h20 六门全过 + Bonferroni 显著 (SL-DEV-034, AR-009 裁决②h20通道)",
    },
]


def backup(dst: Path) -> None:
    """SQLite 在线备份 API（一致性安全，可并发）。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[backup] {dst} ({dst.stat().st_size} bytes)")


def fingerprint(db_path: Path) -> dict:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = __import__("hashlib").md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def apply_changes() -> None:
    """ALTER 两表加 holding_period + C2 补录三行。R7 只增不改。"""
    EV.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB))
    conn.execute("PRAGMA foreign_keys=ON")
    cur = conn.cursor()
    # --- 任务① schema 变更（幂等：列已存在则跳过）---
    changed = []
    for t in ["custom_factor_registry", "factor_validation_results"]:
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})").fetchall()]
        if "holding_period" not in cols:
            cur.execute(f"ALTER TABLE {t} ADD COLUMN holding_period TEXT")
            changed.append(f"{t}: +holding_period TEXT")
        else:
            changed.append(f"{t}: holding_period 已存在,跳过")
    # --- 任务② C2 补录（幂等：factor+holding_period+ts 已存在则跳过）---
    inserted = []
    for r in BACKFILL:
        assert r["ts"] > AS_OF_REBALANCE, f"前视死线: ts {r['ts']} 必须 > {AS_OF_REBALANCE}"
        exists = cur.execute(
            "SELECT id FROM factor_validation_results "
            "WHERE factor=? AND holding_period=? AND ts=? AND code=?",
            (r["factor"], r["holding_period"], r["ts"], r["code"])).fetchone()
        if exists:
            inserted.append(f"{r['factor']}@{r['holding_period']}: 已存在 id={exists[0]},跳过")
            continue
        cur.execute(
            """INSERT INTO factor_validation_results
               (ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
                corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
                ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n,
                holding_period)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["ts"], r["code"], r["factor"], r["ic"], r["rankic"], r["icir"],
             r["t_value"], r["ic_win_rate"],
             json.dumps(r["monotonicity"], ensure_ascii=False), None,
             None, r["passed"],
             json.dumps({**r["gates"], "note": r["decay_note"]}, ensure_ascii=False),
             "post_close", 1, "CALIBRATED_CROSS_SECTIONAL", None, None,
             None, None, r["decay_note"], r["n_samples"],
             r["cross_section_periods"], r["min_period_n"], r["holding_period"]),
        )
        inserted.append(f"{r['factor']}@{r['holding_period']}: INSERT id={cur.lastrowid}")
    conn.commit()
    conn.close()
    print("[apply] schema:", changed)
    print("[apply] backfill:", inserted)


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only
                  if t not in ("custom_factor_registry", "factor_validation_results")]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {"custom_factor_registry",
                                                  "factor_validation_results"})}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    print("[verify] custom_factor_registry 列:",
          [r[1] for r in cur.execute("PRAGMA table_info(custom_factor_registry)")])
    print("[verify] factor_validation_results 列数:",
          len(cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()))
    print("[verify] registry 行数:", cur.execute("SELECT COUNT(*) FROM custom_factor_registry").fetchone()[0])
    print("[verify] fv 总行数:", cur.execute("SELECT COUNT(*) FROM factor_validation_results").fetchone()[0])
    for r in cur.execute(
            "SELECT id,ts,factor,icir,passed,holding_period,evaluation_method "
            "FROM factor_validation_results WHERE holding_period IS NOT NULL ORDER BY id"):
        print("  ", r)
    print("[verify] 按口径计数(holding_period 非空):",
          cur.execute("SELECT holding_period,COUNT(*) FROM factor_validation_results "
                      "WHERE holding_period IS NOT NULL GROUP BY holding_period").fetchall())
    conn.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "--backup":
        import time
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup(EV / f"backup_slde127_{ts}.db")
    elif cmd == "--fp-before":
        fp = fingerprint(DB)
        (EV / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:",
              {t: fp.get(t) for t in ("custom_factor_registry", "factor_validation_results")})
    elif cmd == "--apply":
        apply_changes()
    elif cmd == "--fp-after":
        fp = fingerprint(DB)
        (EV / "fp_after.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-after] tables:", len(fp), "| target:",
              {t: fp.get(t) for t in ("custom_factor_registry", "factor_validation_results")})
    elif cmd == "--diff":
        b = json.loads((EV / "fp_before.json").read_text())
        a = json.loads((EV / "fp_after.json").read_text())
        d = diff(b, a)
        (EV / "fp_diff.json").write_text(json.dumps(d, indent=1))
        print(json.dumps(d, indent=1))
    elif cmd == "--verify":
        verify()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
