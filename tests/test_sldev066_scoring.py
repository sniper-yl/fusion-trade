"""SL-DEV-066 · C1/C5：准入七项硬过滤 + G1 双门 + 方向同号 + caveat 允许清单 +
factor_status 三态 + 有效评分集合零叠权（隔离夹具，不碰生产库）。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data import storage
from src.selection import scoring_policy
from src.selection.engine import (
    CAVEAT_UNLOCK_TOKEN,
    PENDING_LABEL,
    _admitted_factor_set,
    _factor_status_map,
    compute_scores,
)

AS_OF = "2026-11-26"


def _db(tmp_path, *, caveat="calibrated_ok", rows=(), registry=("rsi_14",)):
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
    for raw in rows:
        row = {
            "code": "CROSS_SECTION", "factor": "rsi_14", "ic": 0.05, "rankic": 0.06,
            "is_latest": 1, "evaluation_method": "CALIBRATED_CROSS_SECTIONAL",
            "holding_period": "h5", "level_tag": "advice", "window_end": AS_OF,
        }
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
    conn.commit()
    conn.close()
    return db


PANEL = {
    "sh.600000": {"rsi_14": 1.0, "macd_hist": 2.0},
    "sz.000001": {"rsi_14": 3.0, "macd_hist": 4.0},
}


# ---------------------------------------------------------------- C5 评分策略

def test_factor_meta_23_all_direction_plus1():
    assert len(scoring_policy.FACTOR_META) == 23
    assert all(m["direction"] == 1 for m in scoring_policy.FACTOR_META.values())
    assert all(m["disposition"] in ("keep", "exclude_level", "exclude_dup")
               for m in scoring_policy.FACTOR_META.values())


def test_level_and_dup_excluded_from_scoring_set():
    # 价格/规模水平量退出；重复组被剔项退出；主项保留
    avail = ["ma_20", "boll_mid", "vol_ma5", "amount_ma5", "vol_ratio",
             "turnover_anomaly", "rsi_14"]
    chosen = scoring_policy.select_scoring_factors(avail)
    assert chosen == ["rsi_14", "vol_ratio"]
    assert scoring_policy.is_level_factor("ma_20")
    assert scoring_policy.is_level_factor("boll_mid")
    assert scoring_policy.is_duplicate_removed("turnover_anomaly")
    assert not scoring_policy.is_duplicate_removed("boll_mid")


def test_dup_group_zero_double_weight():
    # 两个重复组：主项 keep、被剔项 exclude_dup（不叠权）
    groups = scoring_policy.DUP_GROUPS
    assert groups["MA20_BOLLMID"] == ("ma_20", "boll_mid")
    assert groups["VOLRATIO_TURNOVER"] == ("vol_ratio", "turnover_anomaly")
    for _g, (main_f, dup_f) in groups.items():
        # 同组两项都不得同时进入评分：被剔项要么 exclude_dup、要么是水平量
        # （MA20_BOLLMID 组因两者均为价格水平量而整体退出，不叠权）。
        assert dup_f not in scoring_policy.SCORING_FACTORS
        assert main_f not in scoring_policy.SCORING_FACTORS or \
            not scoring_policy.is_level_factor(main_f)
    assert scoring_policy.FACTOR_META["vol_ratio"]["disposition"] == "keep"
    assert scoring_policy.FACTOR_META["ma_20"]["disposition"] == "exclude_level"
    assert scoring_policy.FACTOR_META["boll_mid"]["disposition"] == "exclude_level"


def test_zero_weight_probe_no_level_no_dup(tmp_path):
    # E5 探针：注册并给 ma_20 / boll_mid / turnover_anomaly 都造合规校验行，
    # 评分权重仍只落在 keep 集合上（水平量与重复项零权重、零贡献）。
    db = _db(tmp_path, registry=("ma_20", "boll_mid", "vol_ratio", "turnover_anomaly",
                                 "rsi_14"),
             rows=[{"factor": "ma_20"}, {"factor": "boll_mid"},
                   {"factor": "vol_ratio"}, {"factor": "turnover_anomaly"},
                   {"factor": "rsi_14"}])
    panel = {
        "sh.600000": {"ma_20": 1.0, "boll_mid": 1.1, "vol_ratio": 1.2,
                      "turnover_anomaly": 1.2, "rsi_14": 1.3},
        "sz.000001": {"ma_20": 2.0, "boll_mid": 2.1, "vol_ratio": 2.2,
                      "turnover_anomaly": 2.2, "rsi_14": 2.3},
    }
    out, label, weights = compute_scores(panel, db, top_n=10, as_of=AS_OF)
    assert label == "admitted"
    assert set(weights) == {"rsi_14", "vol_ratio"}
    assert all(f not in weights for f in ("ma_20", "boll_mid", "turnover_anomaly"))
    assert sum(weights.values()) == pytest.approx(1.0)


# ---------------------------------------------------------------- C1 准入过滤

@pytest.mark.parametrize("broken", [
    {"is_latest": 0},
    {"code": "SINGLE"},
    {"evaluation_method": "ROLLING"},
    {"holding_period": "h10"},
    {"level_tag": "B3_POINTINTIME"},
])
def test_seven_item_filter_rejects_broken_rows(tmp_path, broken):
    db = _db(tmp_path, rows=[dict(broken)])
    assert _admitted_factor_set(db, as_of=AS_OF) == set()
    # 不通过五重过滤的行视为「不存在」→ no_valid_data（§2.6）
    assert _factor_status_map(db, as_of=AS_OF) == {"rsi_14": "no_valid_data"}
    out, label, weights = compute_scores(PANEL, db, top_n=10, as_of=AS_OF)
    assert label == PENDING_LABEL and len(out) == 0 and weights == {}


def test_window_end_null_is_no_valid_data(tmp_path):
    # window_end NULL / 空串 → no_valid_data（不准入、不补零）
    db = _db(tmp_path, rows=[{"window_end": None}])
    assert _factor_status_map(db, as_of=AS_OF) == {"rsi_14": "no_valid_data"}
    assert _admitted_factor_set(db, as_of=AS_OF) == set()


def test_window_end_future_is_pending(tmp_path):
    # window_end > as_of 不得准入（禁止前视）
    db = _db(tmp_path, rows=[{"window_end": "2027-01-01"}])
    assert _factor_status_map(db, as_of=AS_OF) == {"rsi_14": "pending"}
    assert _admitted_factor_set(db, as_of=AS_OF) == set()


@pytest.mark.parametrize("ic,rankic", [
    (0.02, 0.06),    # IC 低于门
    (0.05, 0.02),    # RankIC 低于门
    (0.0361, -0.0011),  # 异号（库内实有反例）
    (-0.05, -0.06),  # 同号负向：本单不翻转
    (0.05, -0.06),   # 方向相反
])
def test_g1_dual_gate_and_direction_same_sign(tmp_path, ic, rankic):
    db = _db(tmp_path, rows=[{"ic": ic, "rankic": rankic}])
    assert _admitted_factor_set(db, as_of=AS_OF) == set()
    out, label, _w = compute_scores(PANEL, db, top_n=10, as_of=AS_OF)
    assert label == PENDING_LABEL and len(out) == 0


def test_g1_positive_control_admitted(tmp_path):
    db = _db(tmp_path, rows=[{"ic": 0.03, "rankic": 0.03}])
    assert _admitted_factor_set(db, as_of=AS_OF) == {"rsi_14"}
    assert _factor_status_map(db, as_of=AS_OF) == {"rsi_14": "admitted"}


def test_as_of_missing_or_unparseable_fail_closed(tmp_path):
    db = _db(tmp_path, rows=[{"ic": 0.05, "rankic": 0.06}])
    for bad_as_of in (None, "", "   ", "garbage", "2026/11/26"):
        out, label, weights = compute_scores(PANEL, db, top_n=10, as_of=bad_as_of)
        assert label == PENDING_LABEL, bad_as_of
        assert len(out) == 0, bad_as_of
        assert weights == {}, bad_as_of
        assert _admitted_factor_set(db, as_of=bad_as_of) == set()


def test_as_of_accepts_iso_and_compact(tmp_path):
    db = _db(tmp_path, rows=[{"window_end": AS_OF}])
    assert _admitted_factor_set(db, as_of="20261126") == {"rsi_14"}
    assert _admitted_factor_set(db, as_of="2026-11-26") == {"rsi_14"}
    assert _admitted_factor_set(db, as_of="20261125") == set()


@pytest.mark.parametrize("caveat,allowed", [
    ("calibrated_ok", True),
    ("  calibrated_ok  ", True),      # strip 后精确相等
    ("not calibrated", False),
    ("calibrated_ok; not calibrated", False),
    ("calibrated", False),
    ("", False),
])
def test_caveat_allowlist_exact(tmp_path, caveat, allowed):
    db = _db(tmp_path, caveat=caveat, rows=[{"ic": 0.05, "rankic": 0.06}])
    got = _admitted_factor_set(db, as_of=AS_OF)
    assert (got == {"rsi_14"}) is allowed


def test_caveat_none_and_missing_row_block(tmp_path):
    db = _db(tmp_path, caveat=None, rows=[{"ic": 0.05, "rankic": 0.06}])
    assert _admitted_factor_set(db, as_of=AS_OF) == set()
    # 无 factor_pool_scale 行 → 阻断
    db2 = str(tmp_path / "t2.db")
    storage.init_schema(db2)
    conn = sqlite3.connect(db2)
    conn.execute(
        "INSERT INTO custom_factor_registry (name, expr, ts, holding_period) "
        "VALUES ('rsi_14','1','2026-01-01T00:00:00','h5')")
    conn.commit()
    conn.close()
    assert _admitted_factor_set(db2, as_of=AS_OF) == set()


def test_registry_name_only_without_validation_never_admitted(tmp_path):
    # F1 反例：仅登记名称（如 limit_streak）不得直通
    db = _db(tmp_path, registry=("limit_streak",))
    assert _admitted_factor_set(db, as_of=AS_OF) == set()
    out, label, _w = compute_scores(PANEL, db, top_n=10, as_of=AS_OF)
    assert label == PENDING_LABEL and len(out) == 0


def test_no_zero_fill_when_all_pending(tmp_path):
    # 全 pending 不得用零分 / 原全列补齐
    db = _db(tmp_path, rows=[{"ic": 0.01, "rankic": 0.01}])
    out, label, weights = compute_scores(PANEL, db, top_n=10, as_of=AS_OF)
    assert label == PENDING_LABEL
    assert len(out) == 0
    assert weights == {}
