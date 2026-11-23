"""S2 因子准入 CLI (B-4)：截面 IC 为准入唯一依据，单票时序仅作诊断。

用法:
    python -m src.factors.admission --codes sh.600000 sz.000001 --csv data/factor_admission.csv
    python -m src.factors.admission --db data/fusiontrader.db --cs-max-codes 200

流程:
    1. 归档所有 is_latest=1 旧版本 → is_latest=0
    2. 单票时序 pipeline.run 保留落库 (passed=None, 不作为准入依据)
    3. 截面编排 cross_section.run_cross_sectional → gate1 唯一准入结论
    4. 导出准入清单 CSV (仅截面行，带 cross_section_periods / min_period_n)
"""
import os, sys, csv, json, sqlite3, argparse, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.factors import pipeline
from src.data import storage


def archive_all_latest(db_path):
    """归档所有 is_latest=1 旧版本 → 0 (gate1 重跑前必做)。"""
    conn = storage.get_conn(db_path)
    conn.execute("UPDATE factor_validation_results SET is_latest=0 WHERE is_latest=1")
    conn.commit()
    conn.close()


def write_csv(db_path, csv_path, admission_only=True):
    conn = storage.get_conn(db_path)
    where = "is_latest=1"
    params = ()
    if admission_only:
        # B-4: 准入清单只含截面结论，单票时序行不进入 gate1 判断
        where += " AND evaluation_method=?"
        params = ("CALIBRATED_CROSS_SECTIONAL",)
    rows = conn.execute(
        f"""SELECT code, factor, ic, rankic, t_value, icir, ic_win_rate, n_samples,
                   passed, evaluation_method, corr_ok, turnover_value, net, ic_decay, decay_note,
                   cross_section_periods, min_period_n
            FROM factor_validation_results WHERE {where} ORDER BY code, factor""",
        params,
    ).fetchall()
    conn.close()
    header = ["code", "factor", "ic", "rankic", "t_value", "icir", "ic_win_rate",
              "n_samples", "passed", "evaluation_method", "corr_ok", "turnover_value",
              "net", "ic_decay", "decay_note", "cross_section_periods", "min_period_n"]
    os.makedirs(os.path.dirname(os.path.abspath(csv_path)), exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([r[h] for h in header])
    return len(rows)


def run_admission(codes, db_path="data/fusiontrader.db", csv_path="data/factor_admission.csv",
                  cross_section=True, cs_max_codes=None, cs_reb_dates=None):
    """B-4: 准入主路径以截面 IC 结果为准；单票时序保留落库但不参与判断。"""
    storage.init_schema(db_path)
    db_path = os.path.abspath(db_path)
    archive_all_latest(db_path)

    # 1) 单票时序（诊断用，passed 恒 None）
    summary = []
    for code in codes:
        res = pipeline.run(code, db_path=db_path)
        summary.append({"code": code, "factors": res["factors"],
                        "passed": res["passed"], "sg002_status": res["sg002_status"]})

    # 2) 截面编排（gate1 唯一有效准入结论）
    cs = None
    if cross_section:
        from src.factors import cross_section
        cs_res = cross_section.run_cross_sectional(
            db_path, reb_dates=cs_reb_dates, max_codes=cs_max_codes, write=True)
        cs = {"factors": cs_res["factors"],
              "admitted": sum(1 for r in cs_res["results"] if r["passed"] is True),
              "unverified": sum(1 for r in cs_res["results"] if r["passed"] is None)}

    n_rows = write_csv(db_path, csv_path, admission_only=cross_section)
    return {"codes": codes, "summary": summary, "cross_section": cs,
            "csv_path": csv_path, "rows_written": n_rows,
            "ts": datetime.datetime.now().isoformat()}


def main():
    ap = argparse.ArgumentParser(description="gate1 因子准入：截面 IC 为主路径 + 单票诊断")
    ap.add_argument("--codes", nargs="*", default=None,
                    help="单票诊断用的代码列表；默认取 universe 最近一期前 2 只")
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--csv", default="data/factor_admission.csv")
    ap.add_argument("--cs-max-codes", type=int, default=None,
                    help="每期截面最多取多少只票 (None=全量，守门人重跑 gate1 时使用)")
    ap.add_argument("--no-cross-section", action="store_true",
                    help="仅跑单票诊断，禁用截面编排（CSV 退回全部 is_latest 行）")
    args = ap.parse_args()
    codes = args.codes
    if codes is None:
        try:
            from src.data import universe_store
            rds = universe_store.get_rebalance_dates(db_path=args.db)
            codes = (universe_store.load_universe(rds[-1], db_path=args.db) if rds
                     else ["sh.600000", "sz.000001"])[:2]
        except Exception:
            codes = ["sh.600000", "sz.000001"]
    res = run_admission(codes, db_path=args.db, csv_path=args.csv,
                        cross_section=not args.no_cross_section,
                        cs_max_codes=args.cs_max_codes)
    print("admission ts:", res["ts"])
    print("csv:", res["csv_path"], "rows:", res["rows_written"])
    for s in res["summary"]:
        print(f"  diag {s['code']}: factors={s['factors']} passed={s['passed']} sg002={s['sg002_status']}")
    print("cross_section:", res["cross_section"])


if __name__ == "__main__":
    main()
