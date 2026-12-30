import sys, os, io, json, sqlite3, hashlib, runpy, traceback, importlib.util, contextlib
from pathlib import Path

GK = Path("/tmp/sl065-r3-gk")
WORK = Path("/tmp/sl065-r3-work")
WORK.mkdir(parents=True, exist_ok=True)
os.chdir(GK)
sys.path.insert(0, str(GK))

# ---- 生产库写保护：任何指向主仓 data/ 下文件且非 mode=ro 的连接一律拒绝 ----
REAL_CONNECT = sqlite3.connect
DATA_DIR = Path("/home/super/workbuddy/fusion-trade/data").resolve()

def guarded_connect(database, *args, **kwargs):
    s = str(database)
    raw = s[5:] if s.startswith("file:") else s
    raw = raw.split("?")[0]
    p = Path(raw).resolve() if raw and raw != ":memory:" else None
    if p is not None and DATA_DIR in p.parents:
        uri_flag = kwargs.get("uri", False) or s.startswith("file:")
        if "mode=ro" not in s or not uri_flag:
            raise PermissionError(f"GK_GUARD 禁止非只读连接生产库: {s}")
        # 生产只读连接强制 query_only
        con = REAL_CONNECT(database, *args, **kwargs)
        con.execute("PRAGMA query_only=ON")
        return con
    return REAL_CONNECT(database, *args, **kwargs)

sqlite3.connect = guarded_connect

from src.selection import engine as e, scoring_policy as sp
from src.signals import generator as g
assert Path(e.__file__).resolve().is_relative_to(GK.resolve()), e.__file__
assert Path(g.__file__).resolve().is_relative_to(GK.resolve()), g.__file__

def section(name):
    print("\n" + "=" * 28 + f" {name} " + "=" * 28, flush=True)

def run_case(name, fn):
    section(name)
    try:
        fn()
    except SystemExit as ex:
        print(f"[SystemExit] code={ex.code}")
    except Exception:
        traceback.print_exc()

import collections
run_case("P0 环境与元数据核对", lambda: (
    print("python:", sys.version.split()[0]),
    print("engine 文件:", e.__file__),
    print("FACTOR_META 数量:", len(sp.FACTOR_META), "source 分布:", dict(collections.Counter(m["source"] for m in sp.FACTOR_META.values()))),
    print("disposition 分布:", dict(collections.Counter(m["disposition"] for m in sp.FACTOR_META.values()))),
    print("SCORING_FACTORS 数量:", len(sp.SCORING_FACTORS), "list:", list(sp.SCORING_FACTORS)),
    print("limit_streak disposition:", sp.FACTOR_META.get("limit_streak")),
))

def t1a():
    # 粗评 R2 §二 原样反例（不传 as_of）
    def fixture(_):
        c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
        c.executescript("CREATE TABLE factor_pool_scale(id INTEGER,caveat TEXT);CREATE TABLE custom_factor_registry(name TEXT);")
        c.execute("INSERT INTO factor_pool_scale VALUES(1,?)", ("calibrated",))
        c.execute("INSERT INTO custom_factor_registry VALUES(?)", (reg,))
        return c
    for reg in ("unrelated", "limit_streak"):
        e.get_conn = fixture
        df, label, weights = e.compute_scores({"A": {"limit_streak": 1}, "B": {"limit_streak": 3}, "C": {}}, ":memory:")
        print(f"[R2原反例 无as_of 仅登记 {reg}] label={label} weights={weights} rows={df.to_dict('records')}")
        print("  signals=", [(s["code"], s["signal_type"], s["position_suggestion"]) for s in g.generate_signals(df.to_dict("records"))])
run_case("T1a R2 §二 原反例原样复现（无 as_of）", t1a)

# 通用内存库构造器（带 validation 全列）
def make_db(registry, validations, caveat="calibrated"):
    c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row
    c.executescript("""
      CREATE TABLE factor_pool_scale(id INTEGER, caveat TEXT);
      CREATE TABLE custom_factor_registry(name TEXT);
      CREATE TABLE factor_validation_results(id INTEGER PRIMARY KEY, factor TEXT, ic REAL, rankic REAL,
        code TEXT, evaluation_method TEXT, holding_period TEXT, level_tag TEXT, is_latest INT, window_end TEXT);
    """)
    c.execute("INSERT INTO factor_pool_scale VALUES(1,?)", (caveat,))
    for n in registry:
        c.execute("INSERT INTO custom_factor_registry VALUES(?)", (n,))
    for v in validations:
        v = dict(code="CROSS_SECTION", evaluation_method="CALIBRATED_CROSS_SECTIONAL", holding_period="h5",
                 level_tag="advice", is_latest=1, window_end="2026-01-02", **v)
        cols = ",".join(v.keys()); qs = ",".join("?" * len(v))
        c.execute(f"INSERT INTO factor_validation_results({cols}) VALUES({qs})", tuple(v.values()))
    c.commit()
    return c

def t1b():
    # 用 SCORING_FACTORS 中 keep 的因子只登记名称、无方向证据（不传 as_of）
    keep_f = "macd_hist" if "macd_hist" in sp.SCORING_FACTORS else sp.SCORING_FACTORS[0]
    print("测试 keep 因子:", keep_f)
    for label_case, as_of in [("仅名称登记-无as_of", None), ("仅名称登记-有as_of", "2026-01-03")]:
        conn = make_db([keep_f], [])
        e.get_conn = lambda _: conn
        panel = {"A": {keep_f: 1.0}, "B": {keep_f: 3.0}, "C": {}}
        kw = {} if as_of is None else {"as_of": as_of}
        df, label, weights = e.compute_scores(panel, ":memory:", **kw)
        print(f"[{label_case}] label={label} weights={weights} rows={df.to_dict('records')} signals_n={len(g.generate_signals(df.to_dict('records')))}")
run_case("T1b keep 因子仅名称登记（对比无 as_of 与有 as_of）", t1b)

def t2():
    cases = [
        ("limit_streak", {"ic": 0.0361, "rankic": -0.0011}, "异号 G1"),
        ("macd_hist", {"ic": 0.05, "rankic": 0.06}, "正对照 G1"),
        ("ma_bias_20", {"ic": 0.05, "rankic": 0.06, "holding_period": "h20"}, "仅 h20 口径（非 h5）"),
        ("macd_dif", {"ic": 0.05, "rankic": 0.06, "code": "SH600000"}, "仅个股 code 口径"),
        ("boll_width", {"ic": 0.05, "rankic": 0.06, "level_tag": "raw"}, "仅非 advice level_tag"),
        ("amount_ratio", {"ic": 0.05, "rankic": 0.06, "evaluation_method": "OTHER_METHOD"}, "仅其它 evaluation_method"),
        ("f_no_time_x", {"ic": 0.05, "rankic": 0.06, "window_end": None}, "缺 window_end 时点"),
        ("f_future_x", {"ic": 0.05, "rankic": 0.06, "window_end": "2026-01-10"}, "未来 window_end>as_of"),
    ]
    # 只保留 SCORING_FACTORS 里的测试项，另将非 SCORING 项换成 SCORING_FACTORS 内其它名分别单测
    conn = make_db([c[0] for c in cases], [dict(factor=c[0], **c[1]) for c in cases])
    e.get_conn = lambda _: conn
    for name, spec, desc in cases:
        one = make_db([name], [dict(factor=name, **spec)])
        e.get_conn = lambda _, _o=one: _o
        panel = {"A": {name: 1.0}, "B": {name: 2.0}, "C": {name: 4.0}}
        df, label, weights = e.compute_scores(panel, ":memory:", as_of="2026-01-03")
        in_scoring = name in sp.SCORING_FACTORS
        admitted = name in weights
        print(f"{desc:26s} ({name:15s}) in_SCORING_FACTORS={in_scoring} -> 入 weights={admitted} label={label} weights={weights} 返回列={list(df.columns)}")
    # 组合正对照 + 未来行借最新统计测试
    combo = make_db(["macd_hist", "limit_streak"], [
        {"factor": "macd_hist", "ic": 0.05, "rankic": 0.06},
        {"factor": "limit_streak", "ic": 0.0361, "rankic": -0.0011},
    ])
    e.get_conn = lambda _: combo
    df, label, weights = e.compute_scores({"A": {"macd_hist": 1, "limit_streak": 9}, "B": {"macd_hist": 2, "limit_streak": 5}, "C": {"macd_hist": 3, "limit_streak": 1}}, ":memory:", as_of="2026-01-03")
    print("正对照组合 weights=", weights, "label=", label, "rows=", df.to_dict("records"))
run_case("T2 as_of 下方向/时点门与口径混杂测试", t2)

def t3():
    # 生产库只读：执行代码内完全相同的 SQL 对 registry 全名测试 as_of=2026-12-28
    con = REAL_CONNECT("file:/home/super/workbuddy/fusion-trade/data/fusiontrader.db?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    caveat_row = con.execute("SELECT caveat FROM factor_pool_scale ORDER BY id DESC LIMIT 1").fetchone()
    print("生产 factor_pool_scale 最新 caveat:", caveat_row["caveat"] if caveat_row else None)
    names = [r[0] for r in con.execute("SELECT name FROM custom_factor_registry").fetchall()]
    print("生产 registry 名称数:", len(names))
    hit_g1, hit_any_sql = [], []
    for n in names:
        r = con.execute("SELECT ic, rankic FROM factor_validation_results WHERE factor=? AND is_latest=1 AND window_end<=? ORDER BY window_end DESC LIMIT 1", (n, "2026-12-28")).fetchone()
        if r is not None:
            hit_any_sql.append(n)
            if r["ic"] is not None and r["rankic"] is not None and r["ic"] >= 0.03 and r["rankic"] >= 0.03:
                hit_g1.append(n)
    print(f"生产按代码 SQL 命中行数: {len(hit_any_sql)}，过 G1 准入数: {len(hit_g1)} -> {hit_g1}")
    # 若不带 window_end<= 过滤（仅说明差异原因）
    print("生产 23 项中 window_end 非空数:", con.execute("SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND window_end IS NOT NULL AND code='CROSS_SECTION' AND holding_period='h5' AND level_tag='advice'").fetchone()[0])
    con.close()
run_case("T3 生产真实库只读下代码准入 SQL 命中核查", t3)

def t4():
    # N2 / N4 混入剔除与整行空值（传 as_of，正对照 admitted）
    db = make_db(["macd_hist", "vol_ratio"], [
        {"factor": "macd_hist", "ic": 0.05, "rankic": 0.06},
        {"factor": "vol_ratio", "ic": 0.05, "rankic": 0.06},
    ])
    e.get_conn = lambda _: db
    base_panel = {
        "A": {"macd_hist": 0.1, "vol_ratio": 1.2},
        "B": {"macd_hist": 0.3, "vol_ratio": 2.5},
        "C": {"macd_hist": 0.2, "vol_ratio": 1.8},
        "D": {},  # 整行无有效值
    }
    df0, l0, w0 = e.compute_scores(base_panel, ":memory:", top_n=10, as_of="2026-01-03")
    sig0 = g.generate_signals(df0.to_dict("records"))
    print("基准 weights=", w0, "label=", l0)
    print("基准 rows=", df0.to_dict("records"))
    print("基准 signals=", [(s["code"], s["signal_type"], s["position_suggestion"]) for s in sig0])
    # N2/N4 混入：重复等价列（同值/非准入 turnover_anomaly）、水平量 ma_20/boll_mid、未准入极端列 rsi_14
    mix_panel = {
        k: dict(v, turnover_anomaly=(1e12 if k == "A" else v.get("vol_ratio", 0)),
                ma_20=100 + i, boll_mid=100 + i, ma_5=100 + i, rsi_14=(1e15 - i * 1e14))
        for i, (k, v) in enumerate(base_panel.items())
    }
    df1, l1, w1 = e.compute_scores(mix_panel, ":memory:", top_n=10, as_of="2026-01-03")
    sig1 = g.generate_signals(df1.to_dict("records"))
    print("混入后 weights=", w1, "label=", l1)
    same_w = w0 == w1
    import pandas as pd
    common_codes = [c for c in df0["code"]]
    m0 = df0.set_index("code")["score"]; m1 = df1.set_index("code")["score"]
    diff = float((m0 - m1.reindex(m0.index)).abs().max())
    print(f"weights 完全一致={same_w}，逐股 score 最大绝对差={diff:.3e}")
    print("混入后 signals 数=", len(sig1), "整行空 D 行在输出中的记录=", [r for r in df1.to_dict("records") if r["code"] == "D"])
run_case("T4 N2/N4 逐值与掩码混入探针 + 空行阻断", t4)

def t5():
    # CLI 主入口 pipeline.main() 在临时 sqlite 库实跑（仅名称登记 limit_streak，无 validation 行）
    tmp_db = str(WORK / "cli_test.db")
    if Path(tmp_db).exists():
        Path(tmp_db).unlink()
    import pandas as pd
    from src.data.storage import init_schema
    init_schema(tmp_db)
    c = sqlite3.connect(tmp_db)
    c.executescript("CREATE TABLE IF NOT EXISTS factor_pool_scale(id INTEGER, caveat TEXT); CREATE TABLE IF NOT EXISTS custom_factor_registry(name TEXT);")
    c.execute("DELETE FROM factor_pool_scale"); c.execute("DELETE FROM custom_factor_registry")
    c.execute("INSERT INTO factor_pool_scale VALUES(1,?)", ("calibrated",))
    c.execute("INSERT INTO custom_factor_registry VALUES(?)", ("limit_streak",))
    c.commit(); c.close()

    # 构造真实 compute_factors 可吃的 35 天合成 OHLCV 序列，令 limit_streak 有明确非 NaN 末值
    def fake_load_hfq(code, db_path):
        assert db_path == tmp_db, f"意外 db_path={db_path}"
        rows = []
        for i in range(35):
            chg = 0.10 if i >= 32 else 0.01  # 末 3 天涨幅>=9.5%，limit_streak 末值非零
            close = 10.0 * (1 + chg) ** i
            rows.append({"trade_date": f"2026-12-{i+1:02d}" if i < 30 else f"2026-12-30", "open": close * 0.99,
                         "high": close * 1.02, "low": close * 0.98, "close": close,
                         "volume": 1000000 + i * 50000 + (hash(code) % 1000), "amount": close * (1000000 + i * 50000)})
        df = pd.DataFrame(rows)
        df.loc[len(df)-1, "trade_date"] = f"2026-12-{len(rows)}"
        # 保证 trade_date 单调唯一
        df["trade_date"] = pd.date_range("2026-11-01", periods=len(df), freq="D").strftime("%Y-%m-%d")
        return df
    e.load_hfq = fake_load_hfq
    from src.selection import pipeline as pl
    pl.selection_run = e.run  # 确认 pipeline 绑定真实 engine.run
    buf = io.StringIO()
    sys.argv = ["pipeline.py", "--codes", "sh.600001", "sz.000002", "sh.600003", "--db", tmp_db]
    with contextlib.redirect_stdout(buf):
        pl.main()
    out = buf.getvalue()
    print("--- CLI stdout 原文 ---")
    print(out)
    chk = sqlite3.connect(tmp_db)
    n_sig = chk.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
    n_sel = chk.execute("SELECT COUNT(*) FROM selection_results").fetchone()[0]
    print(f"临时库落库计数: signals 表 {n_sig} 行，selection_results 表 {n_sel} 行")
    chk.close()
run_case("T5 CLI 主入口 pipeline.main() 临时库实跑（仅名称登记无方向证据）", t5)

def t6():
    # generator.py 作为脚本 __main__ 入口在「正对照」下的实测（run() 真实返回键 label，非 level_tag）
    fake_res = {
        "batch": "TEST-POS-001",
        "label": "admitted",
        "selected": [
            {"code": "A", "rank": 1, "score": 0.8, "factor_status": "admitted"},
            {"code": "B", "rank": 2, "score": 0.0, "factor_status": "admitted"},
            {"code": "C", "rank": 3, "score": -0.8, "factor_status": "admitted"},
        ],
        "weights": {"macd_hist": 1.0},
    }
    e.run = lambda *a, **kw: fake_res
    sys.argv = ["generator.py", "A", "B", "C"]
    os.chdir(WORK)
    try:
        runpy.run_path(str(GK / "src/signals/generator.py"), run_name="__main__")
    finally:
        os.chdir(GK)
    # engine.py 自身 __main__ 块在 admitted 正对照下的 stdout（直接 exec AST 提取避免重导模块写库）
    import ast
    src_txt = (GK / "src/selection/engine.py").read_text(encoding="utf-8")
    tree = ast.parse(src_txt)
    blk = [n for n in tree.body if isinstance(n, ast.If) and getattr(n.test, "left", None) and getattr(n.test.left, "id", "") == "__name__"][0]
    mod = ast.Module(body=blk.body, type_ignores=[]); ast.fix_missing_locations(mod)
    sys.argv = ["engine.py", "A", "B", "C"]
    with contextlib.redirect_stdout(sys.stdout):
        exec(compile(mod, "engine_main", "exec"), {"run": lambda *a, **kw: fake_res, "sys": sys})
run_case("T6 generator.py 脚本入口与 engine.py 脚本入口（admitted 正对照）", t6)

def t7():
    # Web /api/selection/results 三态响应实测 + N5 不改旧记录验证
    spec = importlib.util.spec_from_file_location("gk_web_server", str(GK / "web/server.py"))
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    wdb = str(WORK / "web_test.db")
    if Path(wdb).exists():
        Path(wdb).unlink()
    c = sqlite3.connect(wdb)
    c.executescript("""
      CREATE TABLE selection_results(id INTEGER PRIMARY KEY, ts TEXT, batch TEXT, code TEXT, rank INT, score REAL, source TEXT, factor_library_status TEXT);
      CREATE TABLE stock_daily(trade_date TEXT);
      CREATE TABLE stock_l4_fund_flow_eastmoney(trade_date TEXT, code TEXT, main_net_inflow_pct REAL);
      CREATE TABLE trade_calendar(trade_date TEXT, is_open INT);
    """)
    c.executemany("INSERT INTO stock_daily VALUES(?)", [("2026-12-27",), ("2026-12-28",), ("2026-12-29",)])
    # 有结果批次 + 存量历史批次（含旧文案字段/旧 label）
    c.executemany("INSERT INTO selection_results VALUES(?,?,?,?,?,?,?,?)", [
        (1, "2026-12-29T15:30:00", "B-NEW", "sh.600001", 1, 0.9, "post_close", "admitted"),
        (2, "2026-12-28T15:30:00", "B-OLD", "sh.600002", 1, 0.4, "post_close", "未验证 · 仅供研究参考"),
    ])
    c.commit()
    def snap():
        return hashlib.md5(repr(c.execute("SELECT * FROM selection_results ORDER BY id").fetchall()).encode()).hexdigest()
    before = snap()
    c.close()
    srv.PROD_DB = wdb
    for label_t, d in [("有结果批次(2026-12-29)", "2026-12-29"), ("存量历史批次(2026-12-28)", "2026-12-28"), ("无有效项(2026-12-20)", "2026-12-20")]:
        r = srv.selection_results(date=d)
        print(f"[{label_t}] count={r['count']} verification_status={r['verification_status']!r} items前1={r['items'][:1]}")
    c = sqlite3.connect(wdb)
    after = snap()
    c.close()
    print("查询前后 selection_results 旧记录哈希不变（N5）:", before == after)
run_case("T7 Web /api/selection/results 三态响应与旧记录不变", t7)

print("\n=== ALL PROBES DONE ===")
