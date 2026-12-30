import sys, os, sqlite3, io, contextlib, traceback, json, subprocess, datetime
from pathlib import Path
import pandas as pd

GK = Path("/tmp/sl065-r3-gk"); BASE = Path("/tmp/sl065-base"); WORK = Path("/tmp/sl065-r3-work")
WORK.mkdir(parents=True, exist_ok=True)
os.chdir(GK); sys.path.insert(0, str(GK))
REAL_CONNECT = sqlite3.connect
DATA_DIR = Path("/home/super/workbuddy/fusion-trade/data").resolve()
PROD = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"

def ro_prod_conn():
    c = REAL_CONNECT(f"file:{PROD}?mode=ro&immutable=1", uri=True)
    c.row_factory = sqlite3.Row; c.execute("PRAGMA query_only=ON"); return c

def guarded_connect(database, *args, **kwargs):
    s = str(database); raw = (s[5:] if s.startswith("file:") else s).split("?")[0]
    p = Path(raw).resolve() if raw and raw != ":memory:" else None
    if p is not None and DATA_DIR in p.parents:
        if "mode=ro" not in s or not (kwargs.get("uri", False) or s.startswith("file:")):
            raise PermissionError(f"GK_GUARD 禁止非只读连接生产库: {s}")
        con = REAL_CONNECT(database, *args, **kwargs); con.execute("PRAGMA query_only=ON"); return con
    return REAL_CONNECT(database, *args, **kwargs)
sqlite3.connect = guarded_connect

def insert_defaults(conn, table, data):
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    row = {}
    for cid, name, ctype, notnull, dflt, pk in info:
        if name in data: row[name] = data[name]
        elif pk: continue
        elif dflt is not None: row[name] = dflt
        elif notnull:
            ct = (ctype or "").upper()
            row[name] = 0 if ("INT" in ct or "REAL" in ct or "NUM" in ct) else ("2026-12-01T00:00:00" if "ts" in name else "x")
    cols = ",".join(row.keys()); qs = ",".join("?"*len(row))
    conn.execute(f"INSERT INTO {table}({cols}) VALUES({qs})", tuple(row.values()))

from src.selection import engine as e
from src.factors.pipeline import compute_factors
assert Path(e.__file__).resolve().is_relative_to(GK.resolve())

# ---- T5 修复版 ----
print("=== T5 CLI 主入口 pipeline.main() 临时库落库实测 ===", flush=True)
from src.data.storage import init_schema
tmp_db = str(WORK / "cli_final2.db")
if Path(tmp_db).exists(): Path(tmp_db).unlink()
init_schema(tmp_db)
for reg_name, val_rows, tag in [
    ("limit_streak", [], "仅登记名称(无任何验证行)"),
    ("limit_streak", [{"factor":"limit_streak","ic":0.0361,"rankic":-0.0011,"code":"CROSS_SECTION","evaluation_method":"CALIBRATED_CROSS_SECTIONAL","holding_period":"h5","level_tag":"advice","is_latest":1,"window_end":"2026-12-01"}], "异号证据已在库(ic=0.0361,rankic=-0.0011)"),
]:
    c = sqlite3.connect(tmp_db)
    for t in ("factor_pool_scale","custom_factor_registry","factor_validation_results","signals","selection_results"):
        try: c.execute(f"DELETE FROM {t}")
        except Exception: pass
    insert_defaults(c, "factor_pool_scale", {"caveat":"cross_section_calibrated_ok","ts":"2026-12-01"})
    insert_defaults(c, "custom_factor_registry", {"name":reg_name})
    for vr in val_rows: insert_defaults(c, "factor_validation_results", vr)
    c.commit(); c.close()

    def fake_load_hfq(code, db_path):
        assert db_path == tmp_db
        rows = []
        for i in range(35):
            chg = 0.10 if i >= 32 else 0.01 * (1 + (ord(code[-1]) - 48) * 0.2)
            close = 10.0 * (1 + chg) ** i
            rows.append({"trade_date": "2026-12-01", "open": close*0.99, "high": close*1.02, "low": close*0.98,
                         "close": close, "volume": 1000000 + i*50000 + (ord(code[-1])-48)*12345,
                         "amount": close*(1000000 + i*50000)})
        df = pd.DataFrame(rows)
        df["trade_date"] = pd.date_range("2026-11-01", periods=len(df), freq="D").strftime("%Y-%m-%d")
        return df
    orig_lhfq = e.load_hfq; e.load_hfq = fake_load_hfq
    try:
        from src.selection import pipeline as pl
        pl.selection_run = e.run
        buf = io.StringIO()
        sys.argv = ["pipeline.py", "--codes", "sh.600001", "sz.000002", "sh.600003", "--db", tmp_db]
        with contextlib.redirect_stdout(buf): pl.main()
        out = buf.getvalue()
        chk = sqlite3.connect(tmp_db)
        n_sig = chk.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
        n_sel = chk.execute("SELECT COUNT(*) FROM selection_results").fetchone()[0]
        sig_detail = chk.execute("SELECT code,signal_type,round(position_suggestion,4) FROM signals").fetchall()
        chk.close()
        print(f"\n--- CLI 场景[{tag}] ---")
        print(f"临时库落库: signals={n_sig} 行 {sig_detail} | selection_results={n_sel} 行")
        print("stdout 含「未校准，仅供研究」:", "未校准，仅供研究" in out)
        for ln in out.splitlines():
            if ln.startswith(("label:","weights:","  ")): print("  ", ln)
    finally:
        e.load_hfq = orig_lhfq

# ---- C2 原公式与同截面逐值 ----
print("\n=== C2 原公式与同截面逐值/掩码对照（守门人补测） ===", flush=True)
codes10 = ["sh.600004","sh.600006","sh.600017","sh.600020","sh.600022","sh.600032","sh.600033","sh.600037","sh.600038","sh.600054"]
real_panel, asof_dates = {}, {}
first_series = None
c = ro_prod_conn()
for code in codes10:
    df = pd.read_sql_query("SELECT trade_date,open,high,low,close,volume,amount,adj_factor FROM stock_daily WHERE code=? AND trade_date<=? AND adj_factor IS NOT NULL ORDER BY trade_date", c, params=(code, "2026-12-28"))
    bf = c.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date DESC LIMIT 1", (code,)).fetchone()[0]
    fac = df["adj_factor"] / bf
    for col in ("open","high","low","close"): df[col] = df[col] * fac
    factors, _ = compute_factors(df)
    if first_series is None: first_series = (code, factors)
    asof_dates[code] = str(df.iloc[-1]["trade_date"])
    real_panel[code] = {k: float(s.dropna().iloc[-1]) for k, s in factors.items() if len(s.dropna())}
c.close()
for a, b, fml in [("ma_20", "boll_mid", "close.rolling(20).mean()"), ("vol_ratio", "turnover_anomaly", "volume / volume.rolling(20).mean()")]:
    _, facs = first_series
    sa, sb = facs[a], facs[b]
    both = sa.dropna().index.intersection(sb.dropna().index)
    max_diff = float((sa.loc[both] - sb.loc[both]).abs().max())
    mask_same = bool(sa.isna().equals(sb.isna()))
    cross_vals = [(cd, round(real_panel[cd].get(a, float("nan")), 6), round(real_panel[cd].get(b, float("nan")), 6)) for cd in codes10[:4]]
    print(f"{a} vs {b}：原式均为 {fml}；{first_series[0]} 序列最大绝对差={max_diff:.3e}，NaN掩码完全一致={mask_same}")
    print(f"   截面末值前4只 (code, {a}, {b}) = {cross_vals}")

infile = Path("/tmp/sl065-c5-panel.json")
infile.write_text(json.dumps({"panel": real_panel, "asof_dates": asof_dates, "as_of": max(asof_dates.values())}, ensure_ascii=False), encoding="utf-8")

c5_runner = r'''
import sys, json, sqlite3
from pathlib import Path
mode = sys.argv[1]; root = sys.argv[2]
sys.path.insert(0, root)
import os; os.chdir(root)
from src.selection import engine as e
from src.signals.generator import generate_signals
assert Path(e.__file__).resolve().is_relative_to(Path(root).resolve()), e.__file__
PROD = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
def ro_get_conn(_):
    c = sqlite3.connect(f"file:{PROD}?mode=ro&immutable=1", uri=True)
    c.row_factory = sqlite3.Row; c.execute("PRAGMA query_only=ON"); return c
e.get_conn = ro_get_conn
d = json.loads(Path("/tmp/sl065-c5-panel.json").read_text())
panel = d["panel"]
if mode == "baseline":
    df, label, weights = e.compute_scores(panel, PROD, top_n=10)
else:
    kw = {"as_of": d["as_of"]} if mode == "patch_asof" else {}
    df, label, weights = e.compute_scores(panel, PROD, top_n=10, **kw)
rows = [] if df is None or len(df)==0 else df.to_dict("records")
print("JSON_OUT=" + json.dumps({"mode": mode, "label": label, "weights": weights, "n_rows": len(rows),
    "sig_n": len(generate_signals(rows)), "rows": rows}, ensure_ascii=False, default=str))
'''
Path("/tmp/sl065_c5_run.py").write_text(c5_runner, encoding="utf-8")
res = {}
for mode, root in [("baseline", str(BASE)), ("patch_no_asof", str(GK)), ("patch_asof", str(GK))]:
    p = subprocess.run(["/home/super/workbuddy/fusion-trade/.venv/bin/python", "-B", "/tmp/sl065_c5_run.py", mode, root], capture_output=True, text=True)
    for ln in p.stdout.splitlines():
        if ln.startswith("JSON_OUT="): res[mode] = json.loads(ln[len("JSON_OUT="):])
    if mode not in res: print(f"{mode} 失败 stderr={p.stderr[-400:]}")

print("\n=== C5 真实 10 股截面改前/改后对照（生产只读，top_n=10） ===")
summary_map = {m: {r["code"]: r for r in res[m]["rows"]} for m in res}
for m in ("baseline","patch_no_asof","patch_asof"):
    if m in res:
        r = res[m]
        print(f"[{m}] label={r['label']!r} weights键数={len(r['weights'])} 返回行数={r['n_rows']} 生成信号数={r['sig_n']}")
print("逐股对照（code | 非NaN因子数 | 基线 score/rank | 补丁无as_of | 补丁传as_of 状态）:")
for cd in sorted(real_panel.keys()):
    b = summary_map.get("baseline", {}).get(cd); p0 = summary_map.get("patch_no_asof", {}).get(cd); pa = summary_map.get("patch_asof", {}).get(cd)
    fmt = lambda r: f"{r['score']:.4f}/r{r['rank']}" if r and r.get("score") is not None else ("nan/r0" if r else "未返回行")
    print(f"{cd} | {len(real_panel[cd])} | {fmt(b)} | {fmt(p0)} | {(pa['factor_status'] if pa else '未返回行')}")
Path("/home/super/workbuddy/fusion-trade/虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/c5_real_cross_section.json").write_text(json.dumps({"input_meta": {"codes": sorted(real_panel.keys()), "asof_dates": asof_dates, "non_na_counts": {k: len(v) for k,v in real_panel.items()}, "as_of": max(asof_dates.values())}, "results": res}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print("=== PROBE4 DONE ===")
