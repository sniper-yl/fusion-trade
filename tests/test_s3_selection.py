import os
import shutil
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.selection.engine import _factor_weights, compute_scores, run as selection_run
from src.signals.generator import generate_signals

import os
SOURCE_DB = os.environ.get("FT_TEST_DB", "data/fusiontrader.db")


@pytest.fixture()
def db(tmp_path):
    """每个用例一份库副本：读真实数据，写只落副本，不污染 data/fusiontrader.db。"""
    dst = tmp_path / "test_fusiontrader.db"
    shutil.copyfile(SOURCE_DB, dst)
    return str(dst)


def _panel():
    # 合成两标的因子面板 (仅测试评分/排序逻辑)
    return {
        "sz.000001": {"ma_5": 0.8, "ma_20": 0.7, "rsi_14": 60.0},
        "sh.600000": {"ma_5": -0.8, "ma_20": -0.7, "rsi_14": 40.0},
    }


def test_scores_rank_order(db):
    panel = _panel()
    out, label, weights = compute_scores(panel, db, top_n=10)
    assert not out.empty
    # sz.000001 因子值更高 -> rank=1
    top = out.iloc[0]
    assert top["code"] == "sz.000001"
    assert top["rank"] == 1


def test_pending_label(db):
    # 当前无 admitted 因子 -> 标注 pending (D-9 降级), 不报错
    panel = _panel()
    out, label, weights = compute_scores(panel, db, top_n=10)
    assert "pending" in label
    assert not out.empty  # 不得静默返回空


# ===== P1-0 caveat A 修复: 全因子等权 (1/N), 零前视 =====

def test_caveatA_factor_weights_equal_weight():
    # 必办A: _factor_weights 对任意因子名序列返回恒等 1/N
    cases = [["a"], ["a", "b"], ["ma_5", "ma_20", "rsi_14"],
             ["f%d" % i for i in range(23)]]
    for names in cases:
        w = _factor_weights(names)
        n = len(names)
        assert set(w.keys()) == set(names)
        dev = max(abs(v - 1.0 / n) for v in w.values())
        assert dev < 1e-12, "N=%d 最大偏离 %.2e" % (n, dev)
    # 空序列 -> {}
    assert _factor_weights([]) == {}


def test_caveatA_compute_scores_weights_equal(db):
    # 必办A: compute_scores 的 weights 恒等 1/N, 不读校验表
    panel = _panel()
    out, label, weights = compute_scores(panel, db, top_n=10)
    n = len(weights)
    assert n == 3
    dev = max(abs(v - 1.0 / n) for v in weights.values())
    assert dev < 1e-12


def test_caveatA_weights_independent_of_validation_table(db):
    # 必办A: 权重与 factor_validation_results 内容无关 —— 清空该表仍恒等 1/N
    # (用库副本, 不污染生产库)
    import sqlite3
    c = sqlite3.connect(db)
    c.execute("DELETE FROM factor_validation_results")
    c.commit()
    c.close()
    panel = _panel()
    out, label, weights = compute_scores(panel, db, top_n=10)
    n = len(weights)
    assert n == 3
    dev = max(abs(v - 1.0 / n) for v in weights.values())
    assert dev < 1e-12


def test_caveatA_selection_run_persists_equal_weights(db):
    # 必办A: selection.run 落库的 factor_contributions 权重全部相等
    import json
    res = selection_run(["sh.600000", "sz.000001"], db_path=db)
    c = sqlite3.connect(db)
    try:
        rows = c.execute(
            "SELECT code, factor_contributions FROM selection_results WHERE batch=?",
            (res["batch"],),
        ).fetchall()
    finally:
        c.close()
    assert len(rows) >= 1
    for code, fc in rows:
        d = json.loads(fc)
        ws = [v["weight"] for v in d.values()]
        assert ws, "%s 无因子贡献" % code
        assert max(ws) - min(ws) < 1e-9, "%s 权重不等: %s" % (code, sorted(set(ws)))


def test_signals_buy_sell_hold():
    sel = [
        {"code": "A", "rank": 1, "score": 1.2},
        {"code": "B", "rank": 2, "score": -1.2},
        {"code": "C", "rank": 3, "score": 0.1},
    ]
    sigs = generate_signals(sel)
    m = {s["code"]: s for s in sigs}
    assert m["A"]["signal_type"] == "buy"
    assert m["B"]["signal_type"] == "sell"
    assert m["C"]["signal_type"] == "hold"
    assert 0 <= m["A"]["confidence"] <= 1
    assert 0 <= m["A"]["position_suggestion"] <= 1
    assert all(s["trigger_factor"] for s in sigs)


def test_selection_and_signal_persist(db):
    res = selection_run(["sh.600000", "sz.000001"], db_path=db)
    sigs = generate_signals(res["selected"])
    from src.signals.generator import persist
    persist(sigs, db_path=db)
    c = sqlite3.connect(db)
    try:
        n_sel = c.execute(
            "SELECT COUNT(*) FROM selection_results WHERE batch=?", (res["batch"],)
        ).fetchone()[0]
        n_sig = c.execute(
            "SELECT COUNT(*) FROM signals WHERE source='post_close'"
        ).fetchone()[0]
    finally:
        c.close()
    assert n_sel >= 1
    assert n_sig >= 1
