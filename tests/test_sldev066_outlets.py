"""SL-DEV-066 · C2/C3/C4：三入口实跑 + 写库门禁 + Web 三态只读 + 适配器 as_of。

全部用隔离临时库（storage.init_schema + 合成 stock_daily），不碰生产库。
"""
import datetime
import inspect
import os
import sqlite3
import subprocess
import sys
import textwrap

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data import storage
from src.selection import pipeline
from src.signals import generator

AS_OF = "2026-11-26"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _make_db(tmp_path, *, caveat="calibrated_ok", registry=("rsi_14",),
             valid=True, with_universe=False):
    db = str(tmp_path / "t.db")
    storage.init_schema(db)
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO factor_pool_scale (ts, caveat) VALUES (?, ?)",
        ("2026-01-01T00:00:00", caveat),
    )
    for name in registry:
        conn.execute(
            "INSERT INTO custom_factor_registry (name, expr, ts, holding_period) "
            "VALUES (?,?,?,?)",
            (name, "1", "2026-01-01T00:00:00", "h5"),
        )
    if valid:
        for name in registry:
            conn.execute(
                """INSERT INTO factor_validation_results
                   (ts, code, factor, ic, rankic, is_latest, evaluation_method,
                    holding_period, level_tag, window_end)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                ("2026-01-01T00:00:00", "CROSS_SECTION", name, 0.05, 0.06, 1,
                 "CALIBRATED_CROSS_SECTIONAL", "h5", "advice", AS_OF),
            )
    start = datetime.date(2026, 9, 1)
    for code, base_px in (("sh.600000", 10.0), ("sz.000001", 20.0)):
        rows = []
        for i in range(60):
            d = start + datetime.timedelta(days=i)
            # 振荡价格：RSI 等指标对严格单调序列会出 NaN（无下跌日）
            px = base_px + ((i * 7) % 11 - 5) * 0.1
            rows.append((code, d.isoformat(), px, px + 0.5, px - 0.5, px + 0.2,
                         1_000_000 + i * 1000, 10_000_000.0, "1.0", "tdx", "post_close"))
        conn.executemany(
            "INSERT INTO stock_daily (code,trade_date,open,high,low,close,volume,"
            "amount,adj_factor,vendor,source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
    if with_universe:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS universe_snapshot ("
            "rebalance_date TEXT, code TEXT, included INTEGER)"
        )
        conn.execute(
            "INSERT INTO universe_snapshot (rebalance_date, code, included) "
            "VALUES (?,?,1)", (AS_OF, "sh.600000"),
        )
    conn.commit()
    conn.close()
    return db


def _counts(db):
    conn = sqlite3.connect(db)
    try:
        return (conn.execute("SELECT COUNT(*) FROM selection_results").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0])
    finally:
        conn.close()


def _run_pipeline(db, as_of_arg):
    argv = ["pipeline", "--codes", "sh.600000", "sz.000001", "--db", db]
    if as_of_arg is not None:
        argv += ["--as-of", as_of_arg]
    old = sys.argv
    sys.argv = argv
    try:
        pipeline.main()
    finally:
        sys.argv = old


# ---------------------------------------------------------------- C3 pipeline

def test_pipeline_pending_writes_zero_rows(tmp_path, capsys):
    # 不传 as_of 且无 universe_snapshot → fail-closed，0 行 signals/selection_results
    db = _make_db(tmp_path, caveat="not calibrated", valid=True)
    _run_pipeline(db, None)
    out = capsys.readouterr().out
    assert "as_of: 缺失" in out
    assert "未校准，仅供研究" in out
    assert _counts(db) == (0, 0)


def test_pipeline_admitted_positive_control(tmp_path, capsys):
    db = _make_db(tmp_path, caveat="calibrated_ok", valid=True)
    _run_pipeline(db, "20261126")
    out = capsys.readouterr().out
    assert "label: admitted" in out
    assert "verification_status: 未校准，仅供研究" in out
    sel, sig = _counts(db)
    assert sel > 0 and sig > 0


def test_pipeline_pending_twice_zero_rows(tmp_path, capsys):
    # N5-1：pending 夹具连续两次 → 行数不增
    db = _make_db(tmp_path, caveat="not calibrated", valid=True)
    _run_pipeline(db, "20261126")
    _run_pipeline(db, "20261126")
    capsys.readouterr()
    assert _counts(db) == (0, 0)


def test_derive_as_of_from_universe(tmp_path):
    db = _make_db(tmp_path, valid=False, with_universe=True)
    assert pipeline._derive_as_of(db) == AS_OF
    db2 = str(tmp_path / "t2.db")
    storage.init_schema(db2)
    assert pipeline._derive_as_of(db2) is None


# ------------------------------------------------------- generator 门禁（N5-3）

def test_gate_and_generate_ignores_label_less_rows():
    # 调用方丢弃 label / 行无 factor_status → []（N5-3）
    assert generator.gate_and_generate({"label": "pending", "selected": [
        {"code": "A", "rank": 1, "score": 1.0, "factor_status": "pending"},
    ]}) == []
    assert generator.gate_and_generate({"label": "admitted", "selected": [
        {"code": "A", "rank": 1, "score": 1.0},
    ]}) == []
    assert generator.gate_and_generate({"label": "admitted", "selected": []}) == []


def test_gate_and_generate_admitted_positive_control():
    sigs = generator.gate_and_generate({"label": "admitted", "selected": [
        {"code": "A", "rank": 1, "score": 1.0, "factor_status": "admitted"},
    ]})
    assert len(sigs) == 1


def test_persist_dedupe_same_day_same_signal(tmp_path):
    db = str(tmp_path / "s.db")
    sigs = [{"code": "A", "signal_type": "buy", "confidence": 1.0,
             "trigger_factor": "score_threshold", "position_suggestion": 1.0}]
    generator.persist(sigs, db_path=db)
    generator.persist(sigs, db_path=db)
    conn = sqlite3.connect(db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0] == 1
    finally:
        conn.close()


# ---------------------------------------------------------------- 入口源码契约

def test_generator_no_level_tag_runtime_key():
    src = inspect.getsource(generator)
    assert 'res.get("level_tag")' not in src
    assert "res['level_tag']" not in src
    assert "factor_status" in inspect.getsource(generator.generate_signals)


def test_engine_main_outputs_uncalibrated(tmp_path):
    db = _make_db(tmp_path, caveat="not calibrated", valid=True)
    proc = subprocess.run(
        [sys.executable, "-m", "src.selection.engine",
         "--codes", "sh.600000", "--db", db, "--as-of", "20261126"],
        cwd=REPO, capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    assert "未校准，仅供研究" in proc.stdout
    assert "label:" in proc.stdout


def test_s14_and_backtest_pass_explicit_as_of():
    s14 = open(os.path.join(REPO, "src/scheduler/s14.py"), encoding="utf-8").read()
    bt = open(os.path.join(REPO, "src/backtest/engine.py"), encoding="utf-8").read()
    assert "as_of=reb" in s14
    assert "_discarded_label" not in s14
    assert "as_of=date" in bt
    assert 'sel["factor_status"] == "admitted"' in bt


# ---------------------------------------------------------------- C4 Web 三态

def test_selection_results_api_three_states_readonly(tmp_path, monkeypatch):
    import web.server as server

    db = str(tmp_path / "web.db")
    storage.init_schema(db)
    conn = sqlite3.connect(db)
    start = datetime.date(2026, 9, 1)
    conn.executemany(
        "INSERT INTO stock_daily (code,trade_date,open,high,low,close,volume,amount,"
        "adj_factor,vendor,source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [("sh.600000", (start + datetime.timedelta(days=i)).isoformat(),
          10.0, 10.5, 9.5, 10.2, 1_000_000.0, 10_000_000.0, "1.0", "tdx", "post_close")
         for i in range(60)],
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(server, "PROD_DB", db)

    # 态 1：无有效项（空表）→ 仍返回指定文案
    r = server.selection_results()
    assert r["verification_status"] == "未校准，仅供研究"
    assert r["items"] == []

    # 态 2：有结果批次 + 态 3：存量历史批次（旧记录只读）
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO selection_results (ts,batch,code,rank,score,factor_contributions,"
        "factor_library_status,source) VALUES (?,?,?,?,?,?,?,?)",
        ("2026-11-26T20:00:00", "S3-OLD", "sh.600000", 1, 0.5, "{}", "admitted", "post_close"),
    )
    conn.commit()
    conn.close()
    before = open(db, "rb").read()
    r = server.selection_results()
    assert r["verification_status"] == "未校准，仅供研究"
    assert len(r["items"]) == 1
    assert open(db, "rb").read() == before, "旧批次读取不得回写"

    # 前端常量与组件引用
    api_ts = open(os.path.join(REPO, "web/src/api.ts"), encoding="utf-8").read()
    copy_ts = open(os.path.join(REPO, "web/src/copy.ts"), encoding="utf-8").read()
    watch = open(os.path.join(REPO, "web/src/components/WatchView.tsx"), encoding="utf-8").read()
    assert "未校准，仅供研究" in api_ts
    assert "未校准，仅供研究" in copy_ts
    assert "from '../copy'" in watch and "UNVERIFIED" in watch
