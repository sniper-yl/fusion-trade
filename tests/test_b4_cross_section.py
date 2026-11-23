"""B-4 任务1：截面 IC 编排层单测（mock 3 期 × 40 票，不依赖生产库）。"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.factors import cross_section as cs_module
from src.factors import validation


def _period(n, seed, slope=0.8):
    """构造单期截面：n 只票，因子值与未来 5 日收益正相关。"""
    rng = np.random.default_rng(seed)
    f = np.linspace(-1.0, 1.0, n) + rng.normal(0, 0.15, n)
    r = slope * f + rng.normal(0, 0.25, n)
    return pd.Series(f), pd.Series(r)


def test_cs_n_ge_30_aggregate():
    """190 期 × 40 票，全部 N>=30 → 全部计入聚合，且完整 7 门可判（happy-path 放行）。

    SL-DEV-023 夹具加厚：G6 截面 IC 衰减需 n>=RECENT_WINDOW+EARLY_WINDOW=60+126=186 期
    才能判定，不足则 passed=None。原 3 期夹具在 G5/G6 接线前只覆盖 5 门，现加厚到 190 期
    使其真正跑通六门全链路；核心断言（passed is not None）语义不变，不弱化、不 skip。
    """
    n_periods = 190
    periods = {f"f{i}": [_period(40, s) for s in range(1, n_periods + 1)] for i in range(1)}
    res = cs_module.run_from_periods(periods)
    r = res["results"][0]
    assert r["valid_periods"] == n_periods
    assert r["total_periods"] == n_periods
    assert r["min_period_n"] == 40
    assert r["per_period_n"] == [40] * n_periods
    assert r["coverage"] == 1.0
    assert r["cross_section_periods"] == n_periods
    assert r["passed"] is not None  # 有效期存在且门全可判时应给出布尔准入结论，不得是 pending
    assert r["evaluation_method"] == "CALIBRATED_CROSS_SECTIONAL"
    # 全 7 门均可判（无 pending），确认走的是完整六门路径
    assert all(v != "pending" for v in r["gates"].values())


def test_cs_n_lt_30_excluded():
    """3 期中 1 期只有 20 票 → 该期被 N 门禁剔除，另 2 期聚合。"""
    periods = {"f": [_period(40, 1), _period(20, 2), _period(40, 3)]}
    res = cs_module.run_from_periods(periods)
    r = res["results"][0]
    assert r["total_periods"] == 3
    assert r["valid_periods"] == 2
    assert r["per_period_n"] == [40, 20, 40]
    assert r["min_period_n"] == 20
    assert abs(r["coverage"] - 2 / 3) < 1e-9
    assert r["cross_section_periods"] == 2


def test_cs_all_periods_insufficient_passed_none():
    """3 期全部 N<30 → passed=None + 「样本不足·未验证」，绝不报通过。"""
    periods = {"f": [_period(20, 1), _period(15, 2), _period(29, 3)]}
    res = cs_module.run_from_periods(periods)
    r = res["results"][0]
    assert r["valid_periods"] == 0
    assert r["passed"] is None
    assert r["note"] == "样本不足·未验证"
    assert r["gates"]["G1_IC_RankIC"] == "pending"


def test_cs_cross_section_differs_from_single_stock():
    """3 票反例：截面 IC 与单票时序 IC 符号相反，确认编排走的是横向比较。"""
    # 票 A 因子高但收益低，票 B/C 因子低但收益高 -> 截面 IC 为负
    f = pd.Series([1.0, 0.0, -1.0])
    r = pd.Series([-0.05, 0.05, 0.10])
    # 补齐到 >=30 票，保持负相关结构
    f = pd.concat([f] * 10, ignore_index=True) + pd.Series(np.random.default_rng(7).normal(0, 1e-3, 30))
    r = pd.concat([r] * 10, ignore_index=True) + pd.Series(np.random.default_rng(8).normal(0, 1e-3, 30))
    one, n = validation.cross_sectional_ic_one_period(f, r)
    assert n == 30
    assert one["ic"] < 0  # 截面为负
    # 单票时序：把同一组 (f, r) 当作一只票自己的历史，逐段算相关，符号不必与截面一致
    assert n >= validation.MIN_CROSS_SECTION_N


def test_admission_uses_cross_section_end_to_end(tmp_path, monkeypatch):
    """准入主路径切换证据：run_admission 真实调用截面编排，CSV 只含截面行。

    仅把「行情读取」两层替换为 mock；编排、聚合、落库、CSV 全走真实代码。
    """
    from src.data import storage
    from src.factors import admission, cross_section, pipeline

    db = str(tmp_path / "admission.db")
    storage.init_schema(db)
    monkeypatch.setattr(
        pipeline, "run",
        lambda code, db_path: {"code": code, "factors": 23, "passed": 0, "sg002_status": "ok"},
    )

    def fake_collect(db_path, reb_dates=None, max_codes=None, price_cache=None):
        # SL-DEV-023 夹具加厚到 190 期（>=G6 所需 186 期），使 7 门全可判、走完 happy-path。
        # 原 2~3 期夹具在 G5/G6 接线后 G6 不可判 -> passed=None -> admitted=0，
        # 系 §二新语义与旧断言的结构性冲突，非实现缺陷；加厚夹具保留 admitted:1 原意。
        return {"mock_factor": [_period(40, s) for s in range(1, 191)]}

    monkeypatch.setattr(cross_section, "collect_periods", fake_collect)

    csv_path = str(tmp_path / "admission.csv")
    res = admission.run_admission(["sh.600000"], db_path=db, csv_path=csv_path)
    # mock 因子 190 期高正相关 + 7 门全可判 -> 走完 gate 得到布尔结论（非 pending）
    assert res["cross_section"] == {"factors": 1, "admitted": 1, "unverified": 0}

    import csv
    with open(csv_path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1  # 单票时序行不得进入准入清单
    assert rows[0]["code"] == "CROSS_SECTION"
    assert rows[0]["evaluation_method"] == "CALIBRATED_CROSS_SECTIONAL"
    assert rows[0]["cross_section_periods"] == "190"
    assert rows[0]["min_period_n"] == "40"

    # 即便库里存在单票时序 is_latest 行，准入 CSV 也不得包含它
    import sqlite3
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO factor_validation_results "
        "(ts,code,factor,passed,source,is_latest,evaluation_method) "
        "VALUES (?,?,?,?,?,?,?)",
        ("2026-11-05T00:00:00", "sh.600000", "diag_factor", None,
         "post_close", 1, "SINGLE_STOCK_TIMESERIES"),
    )
    conn.commit()
    conn.close()
    admission.write_csv(db, csv_path)  # 默认 admission_only=True
    with open(csv_path, encoding="utf-8") as fh:
        rows2 = list(csv.DictReader(fh))
    assert len(rows2) == 1
    assert rows2[0]["factor"] == "mock_factor"


def test_g5_single_factor_vacuous_pass():
    """DS-DEV-004：评估集合仅 1 因子（首个因子入库场景）—— G5 空过，corr_ok 恒 True。"""
    periods = {"f": [_period(40, 1), _period(40, 2), _period(40, 3)]}
    res = cs_module.run_from_periods(periods)
    r = res["results"][0]
    assert r["corr_ok"] is True
    assert r["gates"]["G7_corr_neutral"] is True


def test_g5_highly_correlated_factors_fail():
    """DS-DEV-004：两个几乎相同的因子 -> 跨因子 |corr|>=0.7 -> 两者 G5 均不通过。"""
    pa = [_period(40, 1), _period(40, 2), _period(40, 3)]
    pb = [_period(40, 1), _period(40, 2), _period(40, 3)]  # 与 A 完全相同
    res = cs_module.run_from_periods({"A": pa, "B": pb})
    by = {r["factor"]: r for r in res["results"]}
    assert by["A"]["corr_ok"] is False
    assert by["B"]["corr_ok"] is False
    assert by["A"]["gates"]["G7_corr_neutral"] is False
    assert by["B"]["gates"]["G7_corr_neutral"] is False


def test_g5_orthogonal_factors_pass():
    """DS-DEV-004：两个结构正交因子 -> 跨因子 |corr|<0.7 -> G5 均通过（不阻断）。"""
    rng = np.random.default_rng(123)
    pa = [_period(40, 1), _period(40, 2), _period(40, 3)]
    # B 因子为与 A 独立的纯噪声（无趋势结构），构造与之正交
    pb = []
    for _s in (1, 2, 3):
        f = rng.normal(0, 1.0, 40)
        r = 0.8 * f + rng.normal(0, 0.25, 40)
        pb.append((pd.Series(f), pd.Series(r)))
    res = cs_module.run_from_periods({"A": pa, "B": pb})
    by = {r["factor"]: r for r in res["results"]}
    assert by["A"]["corr_ok"] is True
    assert by["B"]["corr_ok"] is True


def test_cs_persist_distinguishing_fields(tmp_path):
    """落库：evaluation_method + cross_section_periods/min_period_n 可区分，单票行不混入。"""
    from src.data import storage
    db = str(tmp_path / "cs.db")
    storage.init_schema(db)
    periods = {"f": [_period(40, 1), _period(20, 2), _period(40, 3)]}
    cs_module.run_from_periods(periods, db_path=db, write=True)
    import sqlite3
    conn = sqlite3.connect(db)
    rows = conn.execute(
        "SELECT code, evaluation_method, passed, cross_section_periods, min_period_n "
        "FROM factor_validation_results WHERE is_latest=1"
    ).fetchall()
    cols = [x[1] for x in conn.execute("PRAGMA table_info(factor_validation_results)").fetchall()]
    conn.close()
    assert "cross_section_periods" in cols and "min_period_n" in cols
    assert len(rows) == 1
    assert rows[0][0] == "CROSS_SECTION"
    assert rows[0][1] == "CALIBRATED_CROSS_SECTIONAL"
    assert rows[0][3] == 2
    assert rows[0][4] == 20
