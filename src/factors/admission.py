"""S2 因子准入 CLI (B-4)：截面 IC 为准入唯一依据，单票时序仅作诊断。

用法:
    python -m src.factors.admission --codes sh.600000 sz.000001 --csv data/factor_admission.csv
    python -m src.factors.admission --db data/fusiontrader.db --cs-max-codes 200
    # SL-DEV-054 opt-in：准入后附加 DSCR 多试验过拟合诊断（只读，不改判定）
    python -m src.factors.admission --db data/fusiontrader.db --dscr --dscr-ledger <试验次数台账.json>

流程:
    1. 归档所有 is_latest=1 旧版本 → is_latest=0
    2. 单票时序 pipeline.run 保留落库 (passed=None, 不作为准入依据)
    3. 截面编排 cross_section.run_cross_sectional → gate1 唯一准入结论
    4. 导出准入清单 CSV (仅截面行，带 cross_section_periods / min_period_n)
    5. （opt-in --dscr）annotate_admission_dscr 附加 DSCR 诊断：与六门槛并存、
       不替代 IC/ICIR 主路径；N 只从试验次数台账（R6），缺 N 显式报错「试验次数未登记」
"""
import os, sys, csv, json, sqlite3, argparse, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.factors import pipeline
from src.data import storage


def archive_all_latest(db_path):
    """归档 is_latest=1 旧版本 → 0 (gate1 重跑前必做)。

    DS-DEV-353 (A4) · 写侧归档口径说明（三处归档写之一，口径显式化）：
      - **本函数（bound=gate1 静态行）**：只归档**静态 gate1 行**
        （`source='post_close'` 且 `decision_date IS NULL`），即 `admission.run_admission`
        重跑前要替换的「上一轮 gate1 结论」；**不触碰滚动行**（`decision_date IS NOT NULL`
        或 `source != 'post_close'`），滚动行（`rolling_icir` / `rolling_cross_sectional` /
        `b3_pointintime`，AR-068 §二 Q2 合法共存）保持 `is_latest=1` 不被连带归档。
      - 其余两处写侧归档各自只归档自己的作用域，互不越界：
        ① `pipeline.run(code)`：`WHERE code=?`（单票时间序列行，按 code 归档）；
        ② `cross_section._persist`：`WHERE evaluation_method='CALIBRATED_CROSS_SECTIONAL'`
           （截面 gate1 行，按 evaluation_method 归档）。
      - 口径依据：AR-068 §二 Q2「多行共存（静态 gate1 + N 条滚动）均合法，不应强制每因子仅一行」
        —— 归档写若全局扫 `is_latest=1`，会把滚动行一并归档，破坏「共存」前提
        （滚动行被静默下线）；本函数改为只归档静态 gate1 行，消掉该误伤。
    """
    conn = storage.get_conn(db_path)
    conn.execute(
        "UPDATE factor_validation_results SET is_latest=0 "
        "WHERE is_latest=1 AND source='post_close' AND decision_date IS NULL"
    )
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


def annotate_admission_dscr(db_path="data/fusiontrader.db", ledger_path=None,
                            sr_std=None, output_path=None):
    """SL-DEV-054 E-2：准入结果的 DSCR 附加诊断（**opt-in，不改 gate1 判定**）。

    - **只读**：读最新截面验证结果（`is_latest=1` 且 `CALIBRATED_CROSS_SECTIONAL`），
      以截面 ICIR 作夏普代理（**显式标注 `sharpe_proxy="icir"`，不冒充真实回测夏普**），
      经 `src.factors.deflated_sharpe` 算子逐因子算 DSCR / PSR / 显著判定。
    - **N 只从试验次数台账**（`resolve_n_trials`，R6 死线）；缺 N → 原样传播
      `TrialCountNotRegistered`（错误消息含「试验次数未登记」），绝不默认、不自造。
    - **不写库、不改 `passed`、不判 gate/admission**：显著判定仅诊断，准入归守门人；
      `output_path` 给定才落 JSON（默认仅返回内存结果），不落 `factor_validation_results`。
    - 既有主路径（`run_admission` 不带本函数）零改动：六门槛 IC/ICIR 结论不受影响。
    """
    from src.factors import deflated_sharpe as dscr  # 惰性导入：主路径不依赖 scipy

    n_trials = dscr.resolve_n_trials(ledger_path)  # R6：缺 N 直接 raise，不默认
    sr_std = sr_std if sr_std is not None else dscr.LOCKED_DSCR_CONFIG["default_sr_std_fallback"]

    conn = sqlite3.connect(f"file:{os.path.abspath(db_path)}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(
            """SELECT factor, ic, rankic, icir, passed, n_samples,
                      cross_section_periods, window_end
               FROM factor_validation_results
               WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'
               ORDER BY factor, window_end DESC""")]
    finally:
        conn.close()

    # 逐因子去重：每 factor 取 window_end 最新快照（与取证脚本同口径）
    best = {}
    for r in rows:
        best.setdefault(r["factor"], r)

    results = []
    for factor in sorted(best):
        r = best[factor]
        if r["icir"] is None:
            results.append({"factor": factor, "status": "no_sharpe",
                            "note": "icir 为 None，缺输入不冒充判定",
                            "is_admission_basis": False})
            continue
        n_periods = r["cross_section_periods"] or r["n_samples"]
        out = dscr.deflated_sharpe_ratio(
            sr=float(r["icir"]), n_trials=n_trials, sr_std=float(sr_std),
            n_periods=int(n_periods) if n_periods is not None else None)
        out.update({"factor": factor, "ic": r["ic"], "icir": r["icir"],
                    "passed_untouched": r["passed"],  # 六门槛结论原样带出，不改
                    "sharpe_proxy": "icir",  # 显式标注代理口径
                    "is_admission_basis": False})
        results.append(out)

    payload = {
        "task_id": "SL-DEV-054",
        "generated_at": datetime.datetime.now().isoformat(),
        "db": os.path.abspath(db_path),
        "n_trials_from_ledger": n_trials,
        "sr_std": float(sr_std),
        "sharpe_proxy": "icir",
        "config_fingerprint": dscr.LOCKED_DSCR_FINGERPRINT,
        "n_factors": len(results),
        "results": results,
        "note": ("DSCR 仅多试验过拟合校正诊断，与六门槛并存、不替代 IC/ICIR 主路径；"
                 "显著判定不构成 gate/admission 放行（归守门人）。"),
    }
    if output_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload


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
    # SL-DEV-054：DSCR 附加诊断（opt-in，默认关；不改 gate1 主路径与判定）
    ap.add_argument("--dscr", action="store_true",
                    help="准入后附加 DSCR 多试验过拟合诊断（只读，显著判定仅诊断，归守门人）")
    ap.add_argument("--dscr-ledger", default=None,
                    help="试验次数台账路径（缺 N 时报错「试验次数未登记」，不默认、不自造）")
    ap.add_argument("--dscr-sr-std", type=float, default=None, help="试验夏普标准差 σ")
    ap.add_argument("--dscr-output", default="data/sldev054/admission_dscr_annotation.json",
                    help="DSCR 诊断落盘路径（不入 git）")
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

    # SL-DEV-054 E-2：opt-in DSCR 附加诊断（不改 gate1 判定；缺台账 N 时显式报错）
    if args.dscr:
        try:
            ann = annotate_admission_dscr(
                db_path=args.db, ledger_path=args.dscr_ledger,
                sr_std=args.dscr_sr_std, output_path=args.dscr_output)
            print(f"dscr: {ann['n_factors']} 因子附加诊断，N={ann['n_trials_from_ledger']}（台账），"
                  f"落盘 {args.dscr_output}；仅诊断，不构成准入放行（归守门人）")
        except Exception as e:  # 缺 N 等错误显式报出，不静默降级
            print(f"dscr 诊断失败：{type(e).__name__}: {e}", file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
