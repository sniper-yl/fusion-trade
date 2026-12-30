import sys, os, io, sqlite3, contextlib, traceback, runpy, ast, json
from pathlib import Path
GK = Path("/tmp/sl065-r3-gk")
WORK = Path("/tmp/sl065-r3-work")
WORK.mkdir(parents=True, exist_ok=True)
os.chdir(GK)
sys.path.insert(0, str(GK))

REAL_CONNECT = sqlite3.connect
DATA_DIR = Path("/home/super/workbuddy/fusion-trade/data").resolve()
def guarded_connect(database, *args, **kwargs):
    s = str(database); raw = (s[5:] if s.startswith("file:") else s).split("?")[0]
    p = Path(raw).resolve() if raw and raw != ":memory:" else None
    if p is not None and DATA_DIR in p.parents:
        if "mode=ro" not in s or not (kwargs.get("uri", False) or s.startswith("file:")):
            raise PermissionError(f"GK_GUARD 禁止非只读连接生产库: {s}")
        con = REAL_CONNECT(database, *args, **kwargs); con.execute("PRAGMA query_only=ON"); return con
    return REAL_CONNECT(database, *args, **kwargs)
sqlite3.connect = guarded_connect

from src.selection import engine as e, scoring_policy as sp
from src.signals import generator as g
assert Path(e.__file__).resolve().is_relative_to(GK.resolve())

def section(n): print("\n" + "=" * 22 + " " + n + " " + "=" * 22, flush=True)
def run_case(n, f):
    section(n)
    try: f()
    except SystemExit as ex: print(f"[SystemExit] code={ex.code}")
    except Exception: traceback.print_exc()

# 每次 get_conn 返回一个全新内存连接（数据独立填充），避免 _admitted 关闭共享连接
def set_fixture(registry, validations, caveat="calibrated"):
    def factory(_):
        c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
        c.executescript("""
          CREATE TABLE factor_pool_scale(id INTEGER, caveat TEXT);
          CREATE TABLE custom_factor_registry(name TEXT);
          CREATE TABLE factor_validation_results(id INTEGER PRIMARY KEY, factor TEXT, ic REAL, rankic REAL,
            code TEXT, evaluation_method TEXT, holding_period TEXT, level_tag TEXT, is_latest INT, window_end TEXT);
        """)
        c.execute("INSERT INTO factor_pool_scale VALUES(1,?)", (caveat,))
        for n in registry: c.execute("INSERT INTO custom_factor_registry VALUES(?)", (n,))
        for v in validations:
            d = {"code":"CROSS_SECTION","evaluation_method":"CALIBRATED_CROSS_SECTIONAL","holding_period":"h5",
                 "level_tag":"advice","is_latest":1,"window_end":"2026-01-02"}
            d.update(v)
            cols = ",".join(d.keys()); qs = ",".join("?"*len(d))
            c.execute(f"INSERT INTO factor_validation_results({cols}) VALUES({qs})", tuple(d.values()))
        c.commit(); return c
    e.get_conn = factory

def t2():
    cases = [
        ("limit_streak", {"ic":0.0361,"rankic":-0.0011}, "异号 G1"),
        ("macd_hist", {"ic":0.05,"rankic":0.06}, "正对照 G1"),
        ("ma_bias_20", {"ic":0.05,"rankic":0.06,"holding_period":"h20"}, "仅 h20 周期口径"),
        ("macd_dif", {"ic":0.05,"rankic":0.06,"code":"SH600000"}, "仅个股 code 口径"),
        ("boll_width", {"ic":0.05,"rankic":0.06,"level_tag":"raw"}, "仅非 advice level_tag"),
        ("amount_ratio", {"ic":0.05,"rankic":0.06,"evaluation_method":"OTHER_METHOD"}, "仅其它 evaluation_method"),
        ("f_no_time", {"ic":0.05,"rankic":0.06,"window_end":None}, "缺 window_end 时点"),
        ("f_future", {"ic":0.05,"rankic":0.06,"window_end":"2026-01-10"}, "未来 window_end>as_of"),
        ("limit_up_flag", {"ic":-0.05,"rankic":-0.06}, "双负（禁翻转且无正证）"),
    ]
    for name, spec, desc in cases:
        set_fixture([name], [dict(factor=name, **spec)])
        panel = {"A":{name:1.0}, "B":{name:2.0}, "C":{name:4.0}}
        df, label, weights = e.compute_scores(panel, ":memory:", as_of="2026-01-03")
        print(f"{desc:22s} ({name:15s}) keep={name in sp.SCORING_FACTORS} -> 入weights={name in weights} label={label[:20]} 返回列={list(df.columns)}")
    # N1 借最新统计补历史测试：存在一条 is_latest=1 的未来行 + 一条 is_latest=0 的过去合格行
    set_fixture(["macd_hist"], [
        {"factor":"macd_hist","ic":0.04,"rankic":0.05,"is_latest":0,"window_end":"2025-12-20"},
        {"factor":"macd_hist","ic":0.09,"rankic":0.09,"is_latest":1,"window_end":"2026-01-10"},
    ])
    df, label, weights = e.compute_scores({"A":{"macd_hist":1},"B":{"macd_hist":2}}, ":memory:", as_of="2026-01-03")
    print(f"N1 未来行+非latest历史行 @as_of=2026-01-03 -> 入weights={bool(weights)} label={label}")
run_case("T2 方向/时点门与口径混杂（修复连接独立性）", t2)

def t4():
    set_fixture(["macd_hist", "vol_ratio"], [
        {"factor":"macd_hist","ic":0.05,"rankic":0.06},
        {"factor":"vol_ratio","ic":0.05,"rankic":0.06},
    ])
    base = {"A":{"macd_hist":0.1,"vol_ratio":1.2},"B":{"macd_hist":0.3,"vol_ratio":2.5},"C":{"macd_hist":0.2,"vol_ratio":1.8},"D":{}}
    df0, l0, w0 = e.compute_scores(base, ":memory:", top_n=10, as_of="2026-01-03")
    mix = {k: dict(v, turnover_anomaly=(1e12 if k=="A" else v.get("vol_ratio",0)), ma_20=100+i, boll_mid=100+i, ma_5=100+i, rsi_14=(1e15-i*1e14)) for i,(k,v) in enumerate(base.items())}
    df1, l1, w1 = e.compute_scores(mix, ":memory:", top_n=10, as_of="2026-01-03")
    m0 = df0.set_index("code")["score"]; m1 = df1.set_index("code")["score"]
    diff = float((m0 - m1.reindex(m0.index)).abs().max())
    print("基准 weights=", w0, "混入后 weights=", w1, "weights相等=", w0==w1, "逐股score最大差=", diff)
    print("空行 D 记录=", [r for r in df1.to_dict("records") if r["code"]=="D"])
    print("D 行直接信号测试:", g.generate_signals([r for r in df1.to_dict("records") if r["code"]=="D"]))
    print("整批 generate_signals 条数:", len(g.generate_signals(df1.to_dict("records"))))
    # 状态 6 种组合含 ±inf、NaN、rank 异常探针
    for st in ["pending", None, "", "unknown", "no_valid_data", "admitted"]:
        rows = [dict(code=f"T{i}", rank=i+1, score=x, **({} if st=="pending" else {"factor_status":st})) for i,x in enumerate([1.0,0.0,-1.0])]
        if st == "pending":
            rows = [{"code":"T1","rank":1,"score":1.0}, {"code":"T2","rank":2,"score":1.0,"factor_status":None}]
        r = g.generate_signals(rows)
        print(f"generate_signals 状态={st!r:16s} -> {len(r)} 条, 带仓位数={sum('position_suggestion' in x for x in r)}")
    inf_r = g.generate_signals([{"code":"I","rank":1,"score":float("inf"),"factor_status":"admitted"}, {"code":"N","rank":2,"score":float("-inf"),"factor_status":"admitted"}])
    print("generate_signals ±inf admitted -> 条数:", len(inf_r))
run_case("T4 N2/N4 逐值对照与状态白名单全谱", t4)

def t5():
    import pandas as pd
    from src.data.storage import init_schema
    tmp_db = str(WORK / "cli_065_test.db")
    if Path(tmp_db).exists(): Path(tmp_db).unlink()
    init_schema(tmp_db)
    c = sqlite3.connect(tmp_db)
    cols = [r[1] for r in c.execute("PRAGMA table_info(factor_pool_scale)").fetchall()]
    print("临时库 factor_pool_scale 列:", cols)
    for reg_name, val_rows, tag in [
        ("limit_streak", [], "仅登记名称(无任何验证行)"),
        ("limit_streak", [("limit_streak", 0.0361, -0.0011, "CROSS_SECTION", "CALIBRATED_CROSS_SECTIONAL", "h5", "advice", 1, "2026-12-01")], "异号证据已在库(0.0361/-0.0011)"),
    ]:
        c.execute("DELETE FROM factor_pool_scale"); c.execute("DELETE FROM custom_factor_registry")
        c.execute("DELETE FROM factor_validation_results"); c.execute("DELETE FROM signals"); c.execute("DELETE FROM selection_results")
        c.execute("INSERT INTO factor_pool_scale(caveat) VALUES(?)", ("cross_section_calibrated_ok",))
        c.execute("INSERT INTO custom_factor_registry(name) VALUES(?)", (reg_name,))
        for vr in val_rows:
            c.execute("INSERT INTO factor_validation_results(factor,ic,rankic,code,evaluation_method,holding_period,level_tag,is_latest,window_end) VALUES(?,?,?,?,?,?,?,?,?)", vr)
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
        orig_lhfq = e.load_hfq
        e.load_hfq = fake_load_hfq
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
            sig_detail = chk.execute("SELECT code,signal_type,position_suggestion FROM signals").fetchall()
            chk.close()
            print(f"\n--- CLI 场景[{tag}] ---")
            print(f"临时库落库: signals={n_sig} 行 {sig_detail} | selection_results={n_sel} 行")
            print("stdout 含「未校准，仅供研究」:", "未校准，仅供研究" in out)
            print(out)
        finally:
            e.load_hfq = orig_lhfq
            c = sqlite3.connect(tmp_db)
run_case("T5 CLI pipeline.main() 临时库实跑（含异号在库证据场景）", t5)

def t6b():
    fake_res = {"batch":"B1","label":"admitted","selected":[
        {"code":"A","rank":1,"score":0.8,"factor_status":"admitted"},
        {"code":"B","rank":2,"score":0.0,"factor_status":"admitted"},
        {"code":"C","rank":3,"score":-0.8,"factor_status":"admitted"}],"weights":{"macd_hist":1.0}}
    src_txt = (GK / "src/selection/engine.py").read_text(encoding="utf-8")
    tree = ast.parse(src_txt)
    for n in tree.body:
        if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and getattr(n.test.left, "id", "") == "__name__":
            mod = ast.Module(body=n.body, type_ignores=[]); ast.fix_missing_locations(mod)
            sys.argv = ["engine.py", "A", "B", "C"]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(compile(mod, "engine_main", "exec"), {"run": lambda *a, **kw: fake_res, "sys": sys})
            out = buf.getvalue()
            print("--- engine.py __main__ 正对照 stdout ---")
            print(out)
            print("engine.py CLI 含「未校准，仅供研究」:", "未校准，仅供研究" in out)
run_case("T6b engine.py 脚本 __main__ 正对照出口原文", t6b)
print("\n=== PROBE2 DONE ===")
