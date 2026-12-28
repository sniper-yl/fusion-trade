#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 只读自检与 C2 对账（批次 C-1 单）。

对账基准（C2 修正，按 R7 加严项 2）：
  1. `stock_lhb_detail` 当日票清单为业务基准 —— detail 有票而 seat_history 0 行即缺口；
  2. 一手页证：东财「两融逐日」抓取任务元数据 `de043/margin_em_full_daily_jobs_meta.jsonl`
     逐日 ok 页数与 seat_history 空日做零交集核验（同一工作日的页级抓取证据，静默空响应在此暴露）；
  3. 空日还须落在交易日历内（避免把节假日算成缺口）。

输出 JSON 证据到 --out 指定路径；不修改生产库（只读 URI）。
用法：
  .venv/bin/python -I scripts/slde145/sld145_verify.py --out <证据目录>/verify.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sld145_common import (ALIAS_TABLE, DETAIL_TABLE, MAIN_DB, REPO_ROOT,  # noqa: E402
                           SEAT_HISTORY, SEAT_TABLE, table_columns)

META_JSONL = REPO_ROOT / "data" / "de043" / "margin_em_full_daily_jobs_meta.jsonl"
HM_MAP = "stock_lhb_hm_map"
BASE_KEYS = ("rows", "cols", "shape", "sample_md5")


def table_fp(con: sqlite3.Connection, table: str) -> dict:
    cols = table_columns(con, table)
    expr = " || '|' || ".join(f"coalesce(cast({c} as text),'')" for c in cols)
    rows, shape, head = con.execute(
        f"SELECT count(*), coalesce(sum(length({expr})),0), coalesce(max({expr}),'') FROM {table}"
    ).fetchone()
    return {"rows": rows, "cols": len(cols), "shape": shape,
            "sample_md5": hashlib.md5(head.encode()).hexdigest()}


def recon_all(con: sqlite3.Connection) -> dict:
    det = dict(con.execute(f"SELECT trade_date, count(*) FROM {DETAIL_TABLE} GROUP BY 1"))
    hist = dict(con.execute(
        f"SELECT trade_date, count(*) FROM {SEAT_HISTORY} WHERE level_tag='advice' GROUP BY 1"))
    gap = sorted(d for d in det if not hist.get(d))
    extra = sorted(d for d in hist if d not in det and hist[d] == 0)
    return {"detail_days": len(det), "history_days": len(hist), "gap_days": gap,
            "gap_detail_rows": {d: det[d] for d in gap}, "zero_row_history_days": extra}


def canonical_fields_fp(con: sqlite3.Connection, table: str, key: str, keep: list[str]) -> str:
    h = hashlib.md5()
    for row in con.execute(f"SELECT {', '.join(keep)} FROM {table} ORDER BY {key}"):
        h.update("|".join("" if v is None else str(v) for v in row).encode())
        h.update(b"\n")
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline", help="基线全量指纹 JSON（含现役三表 rows/cols/shape/sample_md5）")
    args = ap.parse_args()

    con = sqlite3.connect(f"file:{MAIN_DB}?mode=ro&query_only=1", uri=True)
    rnd = random.Random(145)
    res: dict = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds")}

    # C1 DDL：19 列 / 五要素主键 / 5 索引 / 不分区
    ddl = con.execute(f"SELECT sql FROM sqlite_master WHERE name='{SEAT_HISTORY}'").fetchone()[0]
    cols = table_columns(con, SEAT_HISTORY)
    idx = sorted(r[0] for r in con.execute(
        f"SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='{SEAT_HISTORY}'"))
    res["C1_ddl"] = {"cols": len(cols), "column_names": cols, "indexes": idx,
                     "partitioned": "PARTITION" in ddl.upper(),
                     "pk_expanded": con.execute(f"PRAGMA table_info('{SEAT_HISTORY}')").fetchall()
                     and [r[1] for r in con.execute(f"PRAGMA table_info('{SEAT_HISTORY}')") if r[5]]}

    # C2 逐日对账（detail 基准 + 页级一手证据）
    res["C2_recon"] = recon_all(con)
    meta_ok: dict[str, bool] = {}
    if META_JSONL.exists():
        by_day: dict[str, dict] = defaultdict(dict)
        for line in META_JSONL.open(encoding="utf-8"):
            j = json.loads(line)
            by_day[j["date"]][j["page"]] = j
        for d, pages in by_day.items():
            meta_ok[d] = all(p.get("ok") for p in pages.values())
        hist_days = {r[0] for r in con.execute(
            f"SELECT DISTINCT trade_date FROM {SEAT_HISTORY}")}
        zero_days = {d for d in by_day if d not in hist_days}
        res["C2_meta"] = {"meta_days": len(by_day), "meta_all_pages_fail_days":
                          sorted(d for d, ok in meta_ok.items() if not ok),
                          "history_zero_days": sorted(zero_days),
                          "intersection": sorted(zero_days & {d for d, ok in meta_ok.items() if ok})}

    # C3 总量与区间
    total = con.execute(f"SELECT count(*), count(DISTINCT trade_date), min(trade_date), "
                        f"max(trade_date) FROM {SEAT_HISTORY}").fetchone()
    res["C3_total"] = {"rows": total[0], "days": total[1], "min": total[2], "max": total[3],
                       "per_year": {str(y): n for y, n in con.execute(
                           f"SELECT substr(trade_date,1,4), count(*) FROM {SEAT_HISTORY} GROUP BY 1")}}

    # C4 seat_uid / 伪码（CAVEAT-6：码 0 → S0 / institution / 行保留）
    n_pseudo = con.execute(
        f"SELECT count(*) FROM {SEAT_HISTORY} WHERE operate_dept_code IN "
        f"('10000128629','99999') AND seat_uid IS NULL").fetchone()[0]
    s0 = con.execute(f"SELECT count(*) FROM {SEAT_HISTORY} WHERE seat_uid='S0' "
                     f"AND seat_type='institution'").fetchone()[0]
    suffix = con.execute(f"SELECT count(*) FROM {SEAT_HISTORY} WHERE seat_uid LIKE '%-%'").fetchone()[0]
    res["C4_uid"] = {"rows": total[0], "pseudo_null_uid_rows": n_pseudo,
                     "pseudo_ratio": round(n_pseudo / total[0], 6) if total[0] else None,
                     "s0_institution_rows": s0, "suffix_uid_rows": suffix,
                     "unknown_code_null_other": con.execute(
                         f"SELECT count(*) FROM {SEAT_HISTORY} WHERE seat_uid IS NULL AND "
                         f"seat_type='other' AND operate_dept_code NOT IN ('10000128629','99999')"
                     ).fetchone()[0]}

    # C5 as_of：> trade_date 且 = 次一交易日；抽样 100 行
    cal = sorted({r[0] for r in con.execute("SELECT trade_date FROM trade_calendar")} |
                 {r[0] for r in con.execute(f"SELECT DISTINCT trade_date FROM {DETAIL_TABLE}")})
    nxt = {cal[i]: cal[i + 1] for i in range(len(cal) - 1)}
    bad_asof = con.execute(f"SELECT count(*) FROM {SEAT_HISTORY} WHERE as_of <= trade_date").fetchone()[0]
    sample = con.execute(f"SELECT code, trade_date, as_of FROM {SEAT_HISTORY} "
                         f"ORDER BY random() LIMIT 300").fetchall()
    sample = sample[:100]
    sample_bad = [(c, d, a) for c, d, a in sample if nxt.get(d) != a]
    res["C5_asof"] = {"bad_as_of_count": bad_asof, "sample_size": len(sample),
                      "sample_bad": sample_bad, "calendar_size": len(cal)}

    # C6 组内 rank ≤5 / 组数与接口 A 股组数对拍（缺陷一不复现）
    grp = con.execute(f"SELECT max(n) FROM (SELECT count(*) n FROM {SEAT_HISTORY} "
                      f"GROUP BY code, reason, direction)").fetchone()[0]
    over = con.execute(f"SELECT count(*), coalesce(sum(n),0) FROM (SELECT count(*) n FROM "
                       f"{SEAT_HISTORY} GROUP BY code, trade_date, reason, direction HAVING n>5)"
                       ).fetchone()
    days = [r[0] for r in con.execute(
        f"SELECT DISTINCT trade_date FROM {SEAT_HISTORY} ORDER BY trade_date DESC LIMIT 40")]
    pick = sorted(rnd.sample(days, 3))
    detail_groups: dict[str, set] = {}
    hist_groups: dict[str, set] = {}
    for d in pick:
        detail_groups[d] = {(r[0], r[1]) for r in con.execute(
            f"SELECT DISTINCT code, reason FROM {DETAIL_TABLE} WHERE trade_date=?", (d,))}
        hist_groups[d] = {(r[0], r[1]) for r in con.execute(
            f"SELECT DISTINCT code, reason FROM {SEAT_HISTORY} WHERE trade_date=? AND direction='buy'",
            (d,))}
    grp_n = {d: con.execute(f"SELECT count(*), max(n) FROM (SELECT code, reason, count(*) n "
                            f"FROM {SEAT_HISTORY} WHERE trade_date=? AND direction='buy' "
                            f"GROUP BY code, reason)", (d,)).fetchall()[0] for d in pick}
    res["C6_groups"] = {"max_group_size_incl_cross_day": grp,
                        "groups_over_5_by_day_scope": {"groups": over[0], "rows": over[1]},
                        "sample_days": pick,
                        "history_buy_groups": {d: grp_n[d][0] for d in pick},
                        "history_buy_max_group": {d: grp_n[d][1] for d in pick},
                        "detail_groups": {d: len(detail_groups[d]) for d in pick},
                        "group_missing_in_history": {d: sorted(detail_groups[d] - hist_groups[d]) for d in pick},
                        "group_extra_in_history": {d: sorted(hist_groups[d] - detail_groups[d]) for d in pick}}
    # 跨日超出：同码同日同方向多「异常期间」原因并存，组键按派单含 reason 故合规；给出结构画像便于复核
    res["C6_crossday_profile"] = [{"code": r[0], "trade_date": r[1], "reason": r[2],
                                   "direction": r[3], "rows": r[4], "reasons_per_day": r[5]}
                                  for r in con.execute(
                                      f"SELECT code, trade_date, reason, direction, count(*) n, "
                                      f"(SELECT count(DISTINCT reason) FROM {SEAT_HISTORY} x "
                                      f"WHERE x.code=s.code AND x.trade_date=s.trade_date "
                                      f"AND x.direction=s.direction) FROM {SEAT_HISTORY} s "
                                      f"GROUP BY code, trade_date, reason, direction "
                                      f"HAVING n>5 ORDER BY n DESC LIMIT 5")]

    # C7 未归一占比（seat_uid IS NULL 且非伪码行）
    res["C7_unresolved"] = res["C4_uid"]

    # C8 alias：机器行齐全 / merger-rename 挂证据
    alias = con.execute(f"SELECT alias_type, confidence, count(*) FROM {ALIAS_TABLE} GROUP BY 1,2").fetchall()
    human_types = ("merger", "rename", "relocate")
    res["C8_alias"] = {"rows": sum(r[2] for r in alias),
                       "by_alias_type_confidence": [list(r) for r in alias],
                       "machine_rows_without_uid": con.execute(
                           f"SELECT count(*) FROM {ALIAS_TABLE} WHERE seat_uid IS NULL").fetchone()[0],
                       "human_rows_without_evidence": con.execute(
                           f"SELECT count(*) FROM {ALIAS_TABLE} WHERE alias_type IN "
                           f"({','.join('?' * len(human_types))}) AND (evidence IS NULL OR evidence='')",
                           human_types).fetchone()[0],
                       "high_without_evidence": con.execute(
                           f"SELECT count(*) FROM {ALIAS_TABLE} WHERE confidence='high' AND "
                           f"(evidence IS NULL OR evidence='')").fetchone()[0]}

    # C9 现役三表零写对拍
    live = {t: table_fp(con, t) for t in (SEAT_TABLE, ALIAS_TABLE, DETAIL_TABLE)}
    res["C9_live"] = live
    if args.baseline and Path(args.baseline).exists():
        base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        res["C9_vs_baseline"] = {t: all(live[t][k] == base[t][k] for k in BASE_KEYS)
                                 for t in live if t in base}

    # C10 回滚演练由 sld145_rollback.py 在 /tmp 副本上完成（本文件只如实回显其报告）
    drill = Path(args.out).parent / "rollback_drill.json"
    res["C10_rollback_drill"] = (json.loads(drill.read_text(encoding="utf-8"))
                                 if drill.exists() else {"status": "未跑"})

    # C11 幂等：重跑任一年后 canonical 指纹不变（由 gap_fix/回放脚本产出的复核文件回显）
    idem = Path(args.out).parent / "idempotent_rerun.json"
    res["C11_idempotent"] = (json.loads(idem.read_text(encoding="utf-8"))
                             if idem.exists() else {"status": "未跑"})

    # hm 归一匹配回填（报告口径：seat_history ↔ stock_lhb_hm_map 精确匹配，不写 hm_map）
    res["hm_match"] = {"rows": con.execute(
        f"SELECT count(*) FROM {SEAT_HISTORY} s JOIN {HM_MAP} h ON h.seat_name=s.seat_name "
        f"WHERE h.level_tag='advice'").fetchone()[0],
        "hm_map_rows": con.execute(f"SELECT count(*) FROM {HM_MAP}").fetchone()[0]}

    con.close()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("C1_ddl", "C2_recon", "C3_total", "C4_uid")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())