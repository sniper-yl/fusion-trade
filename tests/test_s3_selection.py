"""S3 选股评分/信号既有回归（SL-DEV-066 适配）。

原测试复制生产库副本（违反派单 §五「禁复制生产库」），且期望旧契约「pending 时
仍返回全因子分数」。SL-AR-043 口径契约改为：
  * 评分只对「有效评分集合 ∩ 已准入因子」（价格/规模水平量退出、重复不叠权）；
  * as_of=None / caveat 未精确放行 / 无有效已准入因子 → 空集 + PENDING，0 信号；
  * signals 只由 factor_status=="admitted" 条目产出。
故本文件用最小隔离库（storage.init_schema + 注入 caveat/registry/校验行 +
合成 stock_daily），不复制生产库。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data import storage
from src.selection.engine import (
    PENDING_LABEL,
    _factor_weights,
    compute_scores,
    run as selection_run,
)
from src.signals.generator import generate_signals

AS_OF = "2026-11-26"


def _make_db(tmp_path, *, caveat="calibrated_ok", registry=("rsi_14", "macd_hist"),
             val_rows=None, stock=True, with_universe=False):
    """最小隔离库：caveat / registry / 校验行 / 60 日合成 stock_daily。"""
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
    base = dict(
        code="CROSS_SECTION", is_latest=1,
        evaluation_method="CALIBRATED_CROSS_SECTIONAL",
        holding_period="h5", level_tag="advice", window_end=AS_OF,
        ic=0.05, rankic=0.06,
    )
    for raw in (val_rows if val_rows is not None else []):
        row = dict(base)
        row.update(raw)
        conn.execute(
            """INSERT INTO factor_validation_results
               (ts, code, factor, ic, rankic, is_latest, evaluation_method,
                holding_period, level_tag, window_end)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            ("2026-01-01T00:00:00", row["code"], row["factor"], row["ic"],
             row["rankic"], row["is_latest"], row["evaluation_method"],
             row["holding_period"], row["level_tag"], row["window_end"]),
        )
    if stock:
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


def _panel():
    # 合成两标的因子面板（仅测试评分/排序逻辑）
    return {
        "sh.600000": {"ma_5": 1.0, "rsi_14": 2.0, "macd_hist": 2.0, "boll_mid": 4.0},
        "sz.000001": {"ma_5": 2.0, "rsi_14": 4.0, "macd_hist": 4.0, "boll_mid": 8.0},
    }


def test_pending_when_as_of_missing(tmp_path):
    # 不传 as_of：fail-closed，空集 + PENDING，绝不按 registry 名称直通
    db = _make_db(tmp_path, val_rows=[{"factor": "rsi_14"}])
    out, label, weights = compute_scores(_panel(), db, top_n=10)
    assert label == PENDING_LABEL
    assert len(out) == 0
    assert weights == {}


def test_caveat_blocked_all_pending(tmp_path):
    # caveat 长句（含 not calibrated）→ 全局阻断，全 pending
    db = _make_db(
        tmp_path,
        caveat="pool not calibrated: not a valid admission basis",
        val_rows=[{"factor": "rsi_14"}],
    )
    out, label, weights = compute_scores(_panel(), db, top_n=10, as_of=AS_OF)
    assert label == PENDING_LABEL
    assert len(out) == 0
    assert weights == {}


def test_admitted_fixture_scores_and_rank(tmp_path):
    # 合规 admitted 夹具：正对照正常评分并排序
    db = _make_db(
        tmp_path,
        val_rows=[{"factor": "rsi_14"}, {"factor": "macd_hist"}],
    )
    out, label, weights = compute_scores(_panel(), db, top_n=10, as_of=AS_OF)
    assert label == "admitted"
    assert len(out) == 2
    assert set(out["factor_status"]) == {"admitted"}
    assert out["rank"].tolist() == [1, 2]
    assert out["code"].tolist() == ["sz.000001", "sh.600000"]
    # 水平量（ma_5/boll_mid）不参与权重
    assert set(weights) == {"rsi_14", "macd_hist"}
    assert sum(weights.values()) == pytest.approx(1.0)


def test_no_valid_data_row_not_selected(tmp_path):
    # 行级无有效值：score 置 NaN、factor_status=no_valid_data、不进 selected
    db = _make_db(
        tmp_path,
        val_rows=[{"factor": "rsi_14"}, {"factor": "macd_hist"}],
    )
    panel = {
        "sh.600000": {"rsi_14": 2.0, "macd_hist": 1.0},
        "sz.000001": {},
    }
    out, label, weights = compute_scores(panel, db, top_n=10, as_of=AS_OF)
    assert label == "admitted"
    assert set(out["factor_status"]) == {"admitted", "no_valid_data"}
    empty = out[out["factor_status"] == "no_valid_data"]
    assert len(empty) == 1
    assert empty["score"].isna().all()
    res = selection_run(["sh.600000", "sz.000001"], db_path=db, top_n=10, as_of=AS_OF)
    assert res["label"] == "admitted"
    assert all(r["factor_status"] == "admitted" for r in res["selected"])


def test_caveatA_factor_weights_equal_weight():
    ws = _factor_weights(["a", "b", "c"])
    assert len(ws) == 3
    assert all(abs(w - 1.0 / 3) < 1e-12 for w in ws.values())
    assert _factor_weights([]) == {}


def test_run_persists_selection_results_only_admitted(tmp_path):
    db = _make_db(
        tmp_path,
        val_rows=[{"factor": "rsi_14"}, {"factor": "macd_hist"}],
    )
    res = selection_run(["sh.600000", "sz.000001"], db_path=db, top_n=10, as_of=AS_OF)
    assert res["label"] == "admitted"
    assert res["rows_written"] > 0
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(
            "SELECT code, score, factor_contributions, factor_library_status "
            "FROM selection_results WHERE batch=?",
            (res["batch"],),
        ).fetchall()
        n_signals = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
    finally:
        conn.close()
    assert len(rows) == res["rows_written"]
    assert all(r[3] == "admitted" for r in rows)
    assert n_signals == 0, "run() 永不写 signals"
    # 权重契约：返回的 weights 全等（等权 1/N）；贡献 = 实算因子值 × 权重
    from src.selection.engine import _load_latest_factor_values
    panel, _ = _load_latest_factor_values(["sh.600000", "sz.000001"], db)
    wvals = list(res["weights"].values())
    assert max(wvals) - min(wvals) < 1e-9
    for code, score, contrib, _ in rows:
        parsed = json.loads(contrib)
        assert set(parsed) == set(res["weights"])
        for f, c in parsed.items():
            assert c == pytest.approx(panel[code][f] * res["weights"][f], abs=1e-6)


def test_run_pending_writes_zero_rows(tmp_path):
    db = _make_db(tmp_path, registry=("rsi_14",), stock=True)  # 无校验行 → no_valid_data
    res = selection_run(["sh.600000", "sz.000001"], db_path=db, top_n=10, as_of=AS_OF)
    assert res["label"] == PENDING_LABEL
    assert res["selected"] == []
    assert res["rows_written"] == 0
    conn = sqlite3.connect(db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM selection_results").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0] == 0
    finally:
        conn.close()


def test_n5_old_rows_unchanged_on_reentry(tmp_path):
    # admitted 夹具重入：旧 batch 行内容不变，新 batch 只 INSERT
    db = _make_db(
        tmp_path,
        val_rows=[{"factor": "rsi_14"}, {"factor": "macd_hist"}],
    )
    res1 = selection_run(["sh.600000", "sz.000001"], db_path=db, top_n=10, as_of=AS_OF)
    conn = sqlite3.connect(db)
    try:
        before = conn.execute(
            "SELECT id, batch, code, rank, score, factor_contributions "
            "FROM selection_results ORDER BY id"
        ).fetchall()
    finally:
        conn.close()
    res2 = selection_run(["sh.600000", "sz.000001"], db_path=db, top_n=10, as_of=AS_OF)
    conn = sqlite3.connect(db)
    try:
        after = conn.execute(
            "SELECT id, batch, code, rank, score, factor_contributions "
            "FROM selection_results ORDER BY id"
        ).fetchall()
        n_signals = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
    finally:
        conn.close()
    assert res2["batch"] and res2["batch"] != res1["batch"]
    assert after[:len(before)] == before
    assert n_signals == 0


def test_signals_whitelist_only_admitted():
    # B 负向：pending / no_valid_data / 缺键 / None / 空串 / unknown / NaN 全不产信号
    items = [
        {"code": "A", "rank": 1, "score": 1.2, "factor_status": "pending"},
        {"code": "B", "rank": 2, "score": 1.2, "factor_status": "no_valid_data"},
        {"code": "C", "rank": 3, "score": 1.2},
        {"code": "D", "rank": 4, "score": 1.2, "factor_status": None},
        {"code": "E", "rank": 5, "score": 1.2, "factor_status": ""},
        {"code": "F", "rank": 6, "score": 1.2, "factor_status": "unknown"},
        {"code": "G", "rank": 7, "score": float("nan"), "factor_status": "admitted"},
    ]
    assert generate_signals(items) == []
    # 正对照：admitted 正常放行
    ok = [{"code": "H", "rank": 1, "score": 1.2, "factor_status": "admitted"}]
    sigs = generate_signals(ok)
    assert len(sigs) == 1 and sigs[0]["signal_type"] == "buy"
