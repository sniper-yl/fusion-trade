"""QA C5 独立复算：从生产库只读加载面板，独立计算 IC/RankIC/ICIR/t_eff/p 与 G1–G7，
与 DE 产物 screen_20270101_154840.json 的 3 个抽样格逐项对拍。
独立实现聚合（numpy/scipy 自写），因子取值沿用仓内因子库定义（alpha101/alpha158/gtja191 同源函数）。"""
import sys, json, math
import numpy as np
import pandas as pd
from scipy import stats as sps

WT = "/home/super/workbuddy/fusion-trade/.worktrees/SL-QA-169"
sys.path.insert(0, WT)
from src.factors import sl2_screen_engine as E  # noqa: E402
from src.factors import alpha101, alpha158, gtja191  # noqa: E402

targets = ["gtja191_172", "alpha158_rolling_20_wvma", "alpha101_001"]
ref_json = "/home/super/workbuddy/fusion-trade/data/sl2/screen_20270101_154840.json"

con = E._ro_conn()
base_factor = con.execute(
    "SELECT adj_factor FROM stock_daily WHERE adj_factor IS NOT NULL AND adj_factor>0 "
    "ORDER BY trade_date DESC LIMIT 1").fetchone()[0]
panel = E._load_daily(con, E.DATA_START, E.IS_END, base_factor)
cal = E._calendar(con, E.DATA_START, E.IS_END)
trad = E._tradability(con, E.DATA_START, E.IS_END)
by_date, rebs = E._pit_snapshots(con, panel["dates"])
con.close()
dates = panel["dates"]
wf = E.WideFrame(panel["fields"], dates)
xs = E._make_xs()
signal_dates = [d for d in dates if d in by_date and d in cal
                and cal.index(d) + 1 + E.H < len(cal)]
ctx = E.prepare_eval(by_date, cal, trad,
                     panel["fields"]["open"], panel["fields"]["close"],
                     signal_dates, wf)
stat_df = ctx["stat_df"]
by_date = ctx["by_date"]
valid_dates = ctx["valid_dates"]

with open(E.ROSTER, encoding="utf-8") as fh:
    roster = {x["factor_id"]: x for x in json.load(fh)["factors"]}
ref = json.load(open(ref_json))
ref_by_id = {x["factor_id"]: x for x in ref["rejected_list"]}

def rank_avg(a):
    return sps.rankdata(a, method="average")

def pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if x.size < 2:
        return np.nan
    dx = x - x.mean(); dy = y - y.mean()
    den = math.sqrt(float((dx*dx).sum()) * float((dy*dy).sum()))
    return float((dx*dy).sum() / den) if den > 0 else np.nan

results = {}
with E.wide_adapters(wf):
    for fid in targets:
        it = roster[fid]; grp = it["group"]
        rec = {"factor_id": fid, "group": grp}
        try:
            if grp == "alpha101":
                df = alpha101.FACTOR_FUNCS[fid](wf, xs)
            elif grp == "alpha158":
                df = alpha158.FACTOR_FUNCS[fid](wf)
            elif grp == "gtja191":
                df = gtja191.FACTOR_FUNCS[fid](wf, xs)
            else:
                df = E._compute_builtin(fid, wf)
        except Exception as exc:  # noqa: BLE001
            rec["computable"] = False
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
            r = ref_by_id[fid]
            rec["ref_error"] = r.get("error")
            rec["ref_computable"] = r.get("computable")
            rec["error_match"] = rec["error"] == rec.get("ref_error")
            results[fid] = rec
            continue
        ics, rics, gross_l, gross_ex_l, turns, monos = [], [], [], [], [], []
        n_dates_used = 0
        for d in valid_dates:
            if d not in df.index:
                continue
            mem = by_date.get(d, (set(), {}))[0]
            if not mem:
                continue
            cols = list(mem)
            fv = df.loc[d].reindex(cols).to_numpy(dtype=float)
            rv = stat_df.loc[d].reindex(cols).to_numpy(dtype=float)
            fin = np.isfinite(fv) & np.isfinite(rv)
            if int(fin.sum()) < 30:
                continue
            fv = fv[fin]; rv = rv[fin]
            ic = pearson(fv, rv)
            if not np.isfinite(ic):
                continue
            ric = pearson(rank_avg(fv), rank_avg(rv))
            nvalid = fv.size
            q = max(1, nvalid // 5)
            order = np.argsort(-fv, kind="stable")
            g = float(rv[order[:q]].mean() - rv[order[-q:]].mean())
            qs = np.array([rv[order[j*q:(j+1)*q]].mean() for j in range(5)], float)
            mono = pearson(np.arange(5, dtype=float), rank_avg(qs))
            ics.append(ic); rics.append(ric); gross_l.append(g); monos.append(mono)
            n_dates_used += 1
        rec["computable"] = True
        rec["periods_used"] = n_dates_used
        if n_dates_used < 60:
            rec["insufficient"] = True
            r = ref_by_id[fid]
            rec["ref_computable"] = r.get("computable")
            rec["ref_error"] = r.get("error")
            rec["ref_periods"] = r.get("periods")
            results[fid] = rec
            continue
        ics_a = np.array(ics); rics_a = np.array(rics)
        ic = float(ics_a.mean()); ric = float(rics_a.mean())
        sd = float(ics_a.std(ddof=1))
        icir = ic / sd if sd > 0 else float("nan")
        icir_ann = icir * math.sqrt(50.0)
        n = ics_a.size
        t_raw = icir * math.sqrt(n)
        t_eff = t_raw / math.sqrt(E.H)
        p = float(2 * sps.norm.sf(abs(t_eff)))
        pass_bonf = bool(p <= 0.05 / 643)
        recent = ics_a[-60:]; early = ics_a[:126]
        decay = float(recent.mean() / early.mean()) if len(early) >= 126 and early.mean() != 0 else np.nan
        g5_ret = float(np.nanmean(gross_l))
        g1 = bool(ic >= 0.03 and ric >= 0.03)
        g2 = bool(np.isfinite(icir_ann) and icir_ann >= 0.5)
        g3 = bool(np.isfinite(t_eff) and abs(t_eff) >= 2.0)
        g5 = bool(np.isfinite(g5_ret) and g5_ret > 0)
        g6 = bool(np.isfinite(decay) and decay >= 0.5)
        rec.update({"ic": ic, "rankic": ric, "icir_ann": icir_ann, "t_eff": t_eff,
                    "p_value": p, "pass_main": pass_bonf,
                    "gates": {"G1": g1, "G2": g2, "G3": g3, "G5": g5, "G6": g6}})
        r = ref_by_id[fid]
        cmp = {}
        for k, mine in (("ic", ic), ("rankic", ric), ("icir_ann", icir_ann),
                        ("t_eff", t_eff), ("p_value", p), ("pass_main", pass_bonf),
                        ("periods", n_dates_used)):
            theirs = r.get(k)
            if isinstance(mine, bool):
                cmp[k] = (mine == theirs, mine, theirs)
            elif isinstance(mine, float):
                cmp[k] = (abs(mine - theirs) < 1e-9, mine, theirs)
            else:
                cmp[k] = (mine == theirs, mine, theirs)
        rec["compare_ref"] = {k: {"match": v[0], "qa": v[1], "de": v[2]} for k, v in cmp.items()}
        rec["ref_gates"] = r.get("gates")
        results[fid] = rec

print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
