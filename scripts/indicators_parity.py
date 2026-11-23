"""DS-DEV-005/006 数值零变化比对脚本（A1~A3 + custom 族回归）。

模式：
  baseline  迁移前运行：用现行 src.factors.pipeline.compute_factors 计算固定样本，逐值序列化落 data/indicators_baseline_before.json
  parity    迁移后运行：重算同一样本，与基线逐值精确比对（不设容差），落 data/indicators_parity_report.json
  negative  负向用例：故意丢一列 custom → 比对必须 FAIL（证明无假 PASS）

取数方式（A1）说明：
  契约 A1 原拟 pipeline.load_hfq（后复权）。但执行当日（2026-11-10 13:11）在途单 DE-008 重写生产库
  stock_daily、将 adj_factor 重置为 NULL（原始日线重灌、复权因子待回填中间态），load_hfq 按 R1 正确
  拒绝 NULL adj_factor。指标计算与复权无关（指标只作用于传入价格序列，复权是上游数据层变换），
  故改用生产库 stock_daily 原始 OHLCV（只读 SELECT）作为同一份输入直喂 compute_factors——
  把指标计算从数据层回归中完全隔离，零变化证明力度更强。全程只读、零写库、不调 pipeline.run()、
  不改 adjust.py、不回填 adj_factor（属 DE-008 职责）。详见交付文档 §五.1 归因。

DS-DEV-006 变更：
  pipeline.compute_factors 切为调用 indicators.compute_all；custom 族在统一入口合并；
  等价性比对补注册 custom 基线（SAMPLE_CUSTOM），并强制负向用例（丢列必须 FAIL）。
"""
import sys, os, json, sqlite3, datetime
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.factors.pipeline import compute_factors
from src.factors import custom as custom_module

PROD_DB = os.path.join(ROOT, "data", "fusiontrader.db")
# 固定样本（迁移前后须完全一致）：4 只正常全历史 + 1 只真实停牌断档（交易日断档，rolling/ewm NaN 传播路径）
SAMPLE = ["sh.600000", "sz.000001", "sh.600660", "sz.000915", "sh.600145"]
# custom 因子注册表达式（仅用于基线/比对，不入生产库）
SAMPLE_CUSTOM = {
    "custom_test_momentum": "df['close'] / df['close'].shift(20) - 1",
    "custom_test_vol_ratio": "df['volume'] / df['volume'].rolling(20).mean()",
}
FUNDAMENTAL_COLS = ["pe", "pb", "roe", "revenue_growth", "gross_margin"]


def register_sample_custom():
    """注册固定的 custom 因子（幂等）。"""
    for name, expr in SAMPLE_CUSTOM.items():
        try:
            custom_module.register(name, expr)
        except ValueError as e:
            if "already registered" not in str(e):
                raise


def unregister_sample_custom():
    for name in SAMPLE_CUSTOM:
        custom_module.unregister(name)


def sample_meta(code):
    c = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    row = c.execute(
        "SELECT COUNT(*), SUM(CASE WHEN filled=1 THEN 1 ELSE 0 END), "
        "MIN(trade_date), MAX(trade_date) FROM stock_daily WHERE code=?",
        (code,),
    ).fetchone()
    cols = [r[1] for r in c.execute("PRAGMA table_info(stock_daily)")]
    c.close()
    return {
        "n_rows": row[0],
        "filled_segments": int(row[1] or 0),
        "date_range": [row[2], row[3]],
        "fundamental_cols_present": [x for x in FUNDAMENTAL_COLS if x in cols],
    }


def _read_raw_ohlcv(code):
    c = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount FROM stock_daily "
        "WHERE code=? ORDER BY trade_date",
        c, params=(code,),
    )
    c.close()
    if df.empty:
        raise ValueError(f"no data for {code}")
    return df


def compute_sample():
    res = {}
    for code in SAMPLE:
        df = _read_raw_ohlcv(code)  # 原始 OHLCV（只读）；复权与指标计算无关，隔离数据层回归
        factors, status = compute_factors(df)
        res[code] = {"status": status, "n": len(df), "factors": factors}
    return res


def to_jsonable(res):
    out = {}
    for code, d in res.items():
        out[code] = {
            "status": d["status"],
            "n": d["n"],
            "factors": {
                k: [None if pd.isna(v) else float(v) for v in s.tolist()]
                for k, s in d["factors"].items()
            },
        }
    return out


def series_from_list(lst):
    return pd.Series([np.nan if v is None else v for v in lst])


def compare(base, res, *, allow_missing_keys=False):
    """比对基线与结果。

    allow_missing_keys=False 时：keys_only_in_before/after 均不为空即判 FAIL（标准模式）。
    allow_missing_keys=True 时：允许 missing keys（用于负向用例校验 FAIL 行为）。
    """
    report = {
        "exact_equal": True,
        "generated_at": datetime.datetime.now().isoformat(),
        "sample": SAMPLE,
        "codes": {},
    }
    for code in SAMPLE:
        bd = base["data"][code]
        rd = res[code]
        code_rep = {"status_match": bd["status"] == rd["status"], "n_match": bd["n"] == rd["n"]}
        bk = set(bd["factors"].keys())
        rk = set(rd["factors"].keys())
        code_rep["keys_only_in_before"] = sorted(bk - rk)
        code_rep["keys_only_in_after"] = sorted(rk - bk)
        mism = []
        for k in sorted(bk & rk):
            a = series_from_list(bd["factors"][k]).astype(float)
            b = rd["factors"][k].astype(float)
            if not a.equals(b):
                mism.append(k)
        code_rep["mismatched_keys"] = mism
        # 标准模式：keys_only_in_before/after 均为空才算 ok
        # 负向用例模式：若 allow_missing_keys=True，则跳过 keys 检查，仅看数值
        keys_ok = (not code_rep["keys_only_in_before"] and not code_rep["keys_only_in_after"]) \
            if not allow_missing_keys else True
        code_rep["code_ok"] = (
            code_rep["status_match"]
            and code_rep["n_match"]
            and keys_ok
            and not mism
        )
        report["codes"][code] = code_rep
        if not code_rep["code_ok"]:
            report["exact_equal"] = False
    return report


def _as_res(res_jsonable):
    """把 jsonable 结果转成 compare() 需要的 res 结构（factors 为 Series）。"""
    return {
        c: {
            "status": d["status"],
            "n": d["n"],
            "factors": {k: series_from_list(v) for k, v in d["factors"].items()},
        }
        for c, d in res_jsonable.items()
    }


def _drop_keys(res_jsonable, names):
    """丢弃指定列（模拟"从未注册 custom"的旧基线）。"""
    return {
        c: {
            "status": d["status"],
            "n": d["n"],
            "factors": {k: v for k, v in d["factors"].items() if k not in names},
        }
        for c, d in res_jsonable.items()
    }


def run_negative_case():
    """负向用例：故意丢一列 custom，验证比对 FAIL，并做「旧比对 vs 新比对」A/B 对照。

    步骤：
    1. 先用完整 custom 族跑 baseline（已注册 SAMPLE_CUSTOM）
    2. 反注册其中一列 → 重跑，得到少一列的结果
    3. **新比对**（基线注册 custom、keys 强校验）→ 必须 FAIL（keys_only_in_before 含被丢列）
    4. **旧比对复现**（基线/结果都剥掉 custom 列，等同「旧脚本从不注册 custom」）→ 会 PASS
       ——这一步证明「假 PASS」真实存在，而第 3 步证明它已被消除
    5. 恢复注册，落证据 JSON
    """
    print("\n=== NEGATIVE CASE: drop one custom factor ===")
    # 1. 完整 custom 跑一次作为临时基线
    full_res = compute_sample()
    full_json = to_jsonable(full_res)

    # 2. 反注册一个 custom
    dropped = list(SAMPLE_CUSTOM.keys())[0]
    custom_module.unregister(dropped)
    print(f"  unregistered: {dropped}")
    try:
        # 3. 重跑（此时少一列 custom）
        partial_res = compute_sample()
    finally:
        # 5a. 无论成败都恢复注册，避免污染后续运行
        custom_module.register(dropped, SAMPLE_CUSTOM[dropped])
        print(f"  reregistered: {dropped}")
    partial_json = to_jsonable(partial_res)

    # 4a. 新比对：基线含该列、当前结果不含 → keys_only_in_before 非空 → 必须 FAIL
    new_report = compare({"data": full_json}, partial_res, allow_missing_keys=False)

    # 4b. 旧比对复现：两侧都剥掉全部 custom 列（等价于旧脚本从不注册 custom 的语义）
    legacy_base = {"data": _drop_keys(full_json, list(SAMPLE_CUSTOM.keys()))}
    legacy_report = compare(legacy_base, _as_res(_drop_keys(partial_json, list(SAMPLE_CUSTOM.keys()))))

    # 6. 判定：新比对必须 FAIL 且点名被丢列；旧比对必须 PASS（证明假 PASS 存在）
    new_fail = not new_report["exact_equal"]
    named = all(dropped in cr["keys_only_in_before"] for cr in new_report["codes"].values())
    legacy_pass = legacy_report["exact_equal"]
    ok = new_fail and named and legacy_pass

    n_cols_full = {c: len(d["factors"]) for c, d in full_json.items()}
    n_cols_partial = {c: len(d["factors"]) for c, d in partial_json.items()}
    print(f"  columns full    : {n_cols_full}")
    print(f"  columns dropped : {n_cols_partial}")
    print(f"  new comparison  : exact_equal={new_report['exact_equal']} "
          f"(expected False) keys_only_in_before={new_report['codes'][SAMPLE[0]]['keys_only_in_before']}")
    print(f"  legacy comparison (custom 未注册语义): exact_equal={legacy_report['exact_equal']} "
          f"(false PASS reproduced, expected True)")
    print(f"  negative case PASS (new=FAIL & legacy=PASS): {ok}")

    evidence = {
        "generated_at": datetime.datetime.now().isoformat(),
        "mode": "negative",
        "dropped_factor": dropped,
        "sample": SAMPLE,
        "columns_full": n_cols_full,
        "columns_after_drop": n_cols_partial,
        "new_comparison": {
            "exact_equal": new_report["exact_equal"],
            "expected": False,
            "keys_only_in_before": {c: cr["keys_only_in_before"] for c, cr in new_report["codes"].items()},
        },
        "legacy_comparison_simulated": {
            "exact_equal": legacy_report["exact_equal"],
            "expected": True,
            "note": "两侧均剥掉 custom 列，等价于旧脚本从不注册 custom 的语义——此时丢列被静默放过，即假 PASS",
        },
        "verdict": {
            "new_comparison_fails_on_drop": new_fail,
            "dropped_key_named_in_every_code": named,
            "legacy_false_pass_reproduced": legacy_pass,
            "pass": ok,
        },
        "pipeline": "src.factors.pipeline.compute_factors -> src.indicators.compute_all",
    }
    outp = os.path.join(ROOT, "data", "indicators_negative_report.json")
    with open(outp, "w") as f:
        json.dump(evidence, f, indent=2)
    print(f"  NEGATIVE evidence -> {outp}")

    if not ok:
        print("  FAIL DETAILS:", json.dumps({"new": new_report, "legacy": legacy_report}, indent=2))
        sys.exit(1)
    return ok


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "baseline"

    if mode == "baseline":
        # 注册 sample custom
        register_sample_custom()
        try:
            res = compute_sample()
            meta = {code: sample_meta(code) for code in SAMPLE}
            payload = {
                "sample": SAMPLE,
                "meta": meta,
                "script": "scripts/indicators_parity.py",
                "generated_at": datetime.datetime.now().isoformat(),
                "custom_registered": list(SAMPLE_CUSTOM.keys()),
                "data": to_jsonable(res),
            }
            outp = os.path.join(ROOT, "data", "indicators_baseline_before.json")
            with open(outp, "w") as f:
                json.dump(payload, f, indent=2)
            print(f"BASELINE written -> {outp}")
            print("sample meta:", json.dumps(meta, indent=2))
        finally:
            unregister_sample_custom()

    elif mode == "parity":
        register_sample_custom()
        try:
            with open(os.path.join(ROOT, "data", "indicators_baseline_before.json")) as f:
                base = json.load(f)
            res = compute_sample()
            report = compare(base, res)
            outp = os.path.join(ROOT, "data", "indicators_parity_report.json")
            with open(outp, "w") as f:
                json.dump(report, f, indent=2)
            print(f"PARITY written -> {outp}")
            print("exact_equal =", report["exact_equal"])
            for code, cr in report["codes"].items():
                print(f"  {code}: ok={cr['code_ok']} status={cr['status_match']} n={cr['n_match']} "
                      f"only_before={cr['keys_only_in_before']} only_after={cr['keys_only_in_after']} "
                      f"mismatch={cr['mismatched_keys']}")
        finally:
            unregister_sample_custom()

    elif mode == "negative":
        register_sample_custom()
        try:
            ok = run_negative_case()
            print("NEGATIVE CASE: PASS (as expected, comparison FAILed when custom dropped)")
        finally:
            unregister_sample_custom()

    else:
        print("usage: indicators_parity.py [baseline|parity|negative]")
        sys.exit(2)


if __name__ == "__main__":
    main()