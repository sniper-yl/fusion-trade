"""DS-DEV-016 · window_end（信息闭合日）口径 + 引擎取数改造单测。

覆盖（派单 §二.R-4 + §四 验收 3/4）：
  A. 截面清单推导 window_end 可复算（AR-062 §二.1 公式）
     A1 常规：末截面已闭合 → window_end = T_last + H
     A2 **末截面未来收益未回收 → 回退到最后已闭合截面**（非取末截面，核心红线用例）
     A3 全部截面未闭合 → None（宁缺不造，R1）
     A4 空清单 → None
     A5 未知持有期 → ValueError（禁默认 H）
     A6 截面日不在日历 → 跳过不造数
     A7 可复算性：同输入恒同输出
  B. 机械断言（AR-062 §四.3）
     B1 window_end ≤ ts 通过
     B2 window_end > ts → AssertionError
     B3 window_end None → 不参与断言
     B4 detect_constant_window_end 批量同值检出
  C. 引擎取数改造（load_icir_from_validation）
     C1 window_end ≤ as_of 取数正确（slim 临时副本注入 fixture）
     C2 旧 ts ≤ as_of 不再作为过滤（window_end NULL 行不取）
     C3 holding_period 过滤不回归
     C4 无 as_of 取全部（向后兼容）

单测隔离 slim 库（临时副本，不写生产库）；纯 fixture 注入，不连行情、不判 gate。
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys

import pytest

# DS-DEV-353 附带（如实登记）：原硬编码 Windows 路径在 Linux 工作区为相对路径、测试基线即失败；
# 改为仓库根相对（仅路径常量，断言零改动）。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.selection.window_end_caliber import (
    derive_window_end, last_closed_cross_section, holding_period_days,
    assert_window_end_le_ts, detect_constant_window_end, load_trading_calendar,
)
from src.selection.weight_adaptive import load_icir_from_validation

SLIM = os.path.join(ROOT, "data/fusiontrader_slim.db")

# 固定交易日历（20 个交易日，2026-09-01 起；单测注入，不连库）
# 索引:  0          1          2    ...   19
CAL = [f"2026-09-{d:02d}" for d in range(1, 21)]  # 简化：全为交易日（测试用）


# ===========================================================================
# A. 截面清单推导 window_end（可复算）
# ===========================================================================
def test_A1_last_section_closed_derives_t_last_plus_h():
    """末截面已闭合：window_end = T_last + H。截面含 09-01..09-10，H=5。"""
    cs = ["2026-09-01", "2026-09-02", "2026-09-10"]
    # T_last_closed=09-10（09-10 后还有 ≥5 交易日 09-11..09-15），window_end=09-15
    we = derive_window_end(cs, "h5", CAL)
    assert we == "2026-09-15", f"window_end 应=09-10+5=09-15，得 {we}"
    # 逐项复算校验：T_last_closed=09-10
    assert last_closed_cross_section(cs, "h5", CAL) == "2026-09-10"


def test_A2_last_section_not_recovered_falls_back():
    """**末截面未来收益未回收 → 回退到最后已闭合截面，不取末截面**（核心红线用例）。

    末截面 09-20（日历最后一天，其后无 5 交易日 → 未闭合）；
    最后已闭合截面 09-15（09-15 后有 09-16..09-20 共 5 交易日 → 闭合）。
    window_end 应回退到 09-15+5=09-20，**而非取未闭合的末截面 09-20 本身**。
    """
    cs = ["2026-09-01", "2026-09-15", "2026-09-20"]  # 09-20 是末截面但未闭合
    assert last_closed_cross_section(cs, "h5", CAL) == "2026-09-15", \
        "T_last_closed 应回退到 09-15，不取未闭合末截面 09-20"
    we = derive_window_end(cs, "h5", CAL)
    assert we == "2026-09-20", f"window_end=09-15+5=09-20，得 {we}"
    # 关键：window_end(09-20) ≠ 末截面(09-20) 恰因回退——若误取末截面 09-20 当 T_last，
    # 则 window_end 会是 09-20+5=越界(None)。这里 09-20 是「回退截面+H」的结果，非末截面。


def test_A2b_h20_uses_20_day_horizon():
    """h20 口径：H=20。末截面 09-20 后无 20 交易日 → 回退到最早闭合截面或 None。"""
    cs = ["2026-09-01", "2026-09-10", "2026-09-20"]
    # h20 需 T 后 20 交易日；日历仅 20 天，仅 09-01(i=0) 满足 0+20<20? 否(20<20假) → 全未闭合
    assert last_closed_cross_section(cs, "h20", CAL) is None
    assert derive_window_end(cs, "h20", CAL) is None  # 宁缺不造


def test_A3_all_sections_unclosed_returns_none():
    """全部截面未闭合 → None（宁缺不造，R1）。"""
    cs = ["2026-09-18", "2026-09-19", "2026-09-20"]  # 全在日历尾部，后无 5 交易日
    assert derive_window_end(cs, "h5", CAL) is None


def test_A4_empty_cross_section_returns_none():
    """空截面清单 → None。"""
    assert derive_window_end([], "h5", CAL) is None
    assert derive_window_end([], "h20", CAL) is None


def test_A5_unknown_holding_period_raises():
    """未知持有期口径 → ValueError（禁默认 H、禁造数）。"""
    with pytest.raises(ValueError):
        holding_period_days("h7")
    with pytest.raises(ValueError):
        derive_window_end(["2026-09-01"], "h7", CAL)


def test_A6_cross_section_date_not_in_calendar_skipped():
    """截面日不在日历（非交易日）→ 跳过，不造数。"""
    cs = ["2026-09-99", "2026-09-10"]  # 09-99 非法，09-10 合法
    we = derive_window_end(cs, "h5", CAL)
    assert we == "2026-09-15"  # 只用 09-10 推导


def test_A7_deterministic_recomputable():
    """可复算性：同输入（截面清单+H+日历）恒同输出（乱序/重复不影响）。"""
    cs1 = ["2026-09-01", "2026-09-05", "2026-09-10"]
    cs2 = ["2026-09-10", "2026-09-01", "2026-09-05", "2026-09-05"]  # 乱序+重复
    assert derive_window_end(cs1, "h5", CAL) == derive_window_end(cs2, "h5", CAL)
    # 换日历顺序（内部去重升序）仍一致
    assert derive_window_end(cs1, "h5", list(reversed(CAL))) == derive_window_end(cs1, "h5", CAL)


def test_A8_real_calendar_prod_db():
    """真实日历（prod trade_calendar）：末截面未回收回退可用。只读。"""
    cal = load_trading_calendar(os.path.join(ROOT, "data/fusiontrader.db"))
    assert len(cal) > 4000
    # 取日历内一段：最后一天未闭合回退
    tail = cal[-30:]
    we = derive_window_end(tail, "h5", cal)
    # 末截面 cal[-1] 后无 5 交易日 → 回退到 cal[-6]（其 +5 = cal[-1]）
    assert we == cal[-1]
    assert last_closed_cross_section(tail, "h5", cal) == cal[-6]


# ===========================================================================
# B. 机械断言（AR-062 §四.3）
# ===========================================================================
def test_B1_assert_window_end_le_ts_pass():
    assert assert_window_end_le_ts("2026-10-20", "2026-11-02T11:17:09") is True
    assert assert_window_end_le_ts("2026-11-02", "2026-11-02") is True  # 相等允许


def test_B2_assert_window_end_gt_ts_raises():
    """window_end > ts → AssertionError（防伪造早闭合）。"""
    with pytest.raises(AssertionError):
        assert_window_end_le_ts("2026-12-01", "2026-11-02T11:17:09")


def test_B3_assert_none_window_end_skip():
    """window_end None（未定窗口）不参与断言。"""
    assert assert_window_end_le_ts(None, "2026-11-02") is True


def test_B4_detect_constant_window_end():
    """批量同值 window_end 检出（防手填常量伪造）。"""
    vals = ["2026-10-30"] * 5 + ["2026-11-05", "2026-11-06"]
    flagged = detect_constant_window_end(vals, threshold=5)
    assert "2026-10-30" in flagged
    # 正常分散值不误报
    normal = ["2026-10-20", "2026-10-27", "2026-11-03", "2026-11-10"]
    assert detect_constant_window_end(normal, threshold=5) == []


# ===========================================================================
# C. 引擎取数改造（load_icir_from_validation，slim 临时副本注入 fixture）
# ===========================================================================
@pytest.fixture()
def slim_with_window_end(tmp_path):
    """slim 库临时副本 + 注入确定性 factor_validation_results 行（含 window_end）。

    行设计（factor A/B/C，holding_period h5/h20，window_end 各异）：
      A: window_end=2026-06-01, h5, icir=1.0   ← 应被 as_of>=06-01 取到
      B: window_end=2026-09-01, h5, icir=2.0   ← 仅 as_of>=09-01 取到
      C: window_end=NULL,       h5, icir=3.0   ← 永不取（未定窗口，宁缺不造）
      D: window_end=2026-06-01, h20, icir=4.0  ← h20 口径
    """
    dst = tmp_path / "slim_wend.db"
    shutil.copy(SLIM, dst)
    conn = sqlite3.connect(str(dst))
    cur = conn.cursor()
    # 单测隔离：slim 库可能尚未跑 SL-DE-127(holding_period)/DS-DEV-016(window_end) 加列，
    # 在临时副本上确保两列存在（ALTER 只作用于 tmp_path 副本，不污染共享 slim、不写生产库）。
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    if "holding_period" not in cols:
        cur.execute("ALTER TABLE factor_validation_results ADD COLUMN holding_period TEXT")
        cols.add("holding_period")
    if "window_end" not in cols:
        cur.execute("ALTER TABLE factor_validation_results ADD COLUMN window_end TEXT")
        cols.add("window_end")
    rows = [
        ("2026-06-10T10:00:00", "CROSS_SECTION", "A", 1.0, "h5", "2026-06-01"),
        ("2026-09-10T10:00:00", "CROSS_SECTION", "B", 2.0, "h5", "2026-09-01"),
        ("2026-09-10T10:00:00", "CROSS_SECTION", "C", 3.0, "h5", None),
        ("2026-06-10T10:00:00", "CROSS_SECTION", "D", 4.0, "h20", "2026-06-01"),
    ]
    # 动态列（slim 无 level_tag 等列时跳过，只插必填 5 列 + holding_period/window_end）
    base_cols = ["ts", "code", "factor", "icir", "source", "is_latest"]
    extra_cols = [c for c in ("holding_period", "window_end", "level_tag") if c in cols]
    all_cols = base_cols + extra_cols
    ph = ",".join("?" for _ in all_cols)
    for ts, code, factor, icir, hp, we in rows:
        # 按列名显式建值映射（避免 extra 顺序与取值错位——holding_period 必须落到其列）
        col_values = {"holding_period": hp, "window_end": we, "level_tag": "TEST"}
        vals = [ts, code, factor, icir, "post_close", 1] + [col_values[c] for c in extra_cols]
        cur.execute(
            f"INSERT INTO factor_validation_results ({','.join(all_cols)}) VALUES ({ph})",
            vals)
    conn.commit()
    conn.close()
    return str(dst)


def test_C1_window_end_le_asof_filter(slim_with_window_end):
    """window_end ≤ as_of 取数正确。"""
    db = slim_with_window_end
    # as_of=2026-06-15：A(06-01≤06-15)取到、B(09-01>)不取、C(NULL)不取
    got = load_icir_from_validation(db, as_of="2026-06-15")
    assert got.get("A") == 1.0
    assert "B" not in got
    assert "C" not in got, "window_end NULL 行不取（宁缺不造）"
    # as_of=2026-09-15：A、B 都取到
    got2 = load_icir_from_validation(db, as_of="2026-09-15")
    assert got2.get("A") == 1.0 and got2.get("B") == 2.0
    assert "C" not in got2
    # as_of 极早：全不取
    assert load_icir_from_validation(db, as_of="2020-01-01") == {}


def test_C2_old_ts_filter_no_longer_used(slim_with_window_end):
    """旧 ts ≤ as_of 不再作为过滤：C 行 ts 很新(09-10)但 window_end NULL → 不取。"""
    db = slim_with_window_end
    # 若误用 ts 过滤，C(ts=09-10) 在 as_of>=09-10 会被取到；正确按 window_end 则不取
    got = load_icir_from_validation(db, as_of="2026-12-31")
    assert "C" not in got, "window_end NULL 行不应因 ts 新而被取（旧 ts 过滤已删）"


def test_C3_holding_period_filter_no_regression(slim_with_window_end):
    """holding_period 过滤不回归：h5 取 A/B、h20 取 D，禁混合。"""
    db = slim_with_window_end
    h5 = load_icir_from_validation(db, as_of="2026-09-15", holding_period="h5")
    assert "A" in h5 and "B" in h5 and "D" not in h5
    h20 = load_icir_from_validation(db, as_of="2026-09-15", holding_period="h20")
    assert "D" in h20 and "A" not in h20 and "B" not in h20


def test_C4_no_asof_returns_all_nonnull(slim_with_window_end):
    """无 as_of → 取全部 is_latest=1 非 NULL window_end 行（向后兼容，仍排 NULL）。"""
    db = slim_with_window_end
    got = load_icir_from_validation(db)
    assert got.get("A") == 1.0 and got.get("B") == 2.0 and got.get("D") == 4.0
    assert "C" not in got  # window_end NULL 仍不取（未定窗口，两分支一致排除）


def test_C5_prod_db_window_end_filter_runs():
    """prod 库（DEV-016 加列 + DE-158 静态回填 + DE-159 滚动回填）→ as_of 前视过滤按 window_end 取数正确。

    回填后 prod 有 12 行非空 window_end：静态 3 行（171@h5=10-14、040/144@h20=11-04，DS-DE-158）
    + 滚动 9 行（DE-159，window_end∈{09-07,09-29,10-14}，含 rolling_icir/rolling_cross_sectional）。
    as_of=2026-10-30 时：
      - h5：171 静态(10-14≤10-30)取到；
      - h20：静态(11-04>10-30)被前视过滤挡掉，取滚动(09-29≤10-30 已闭合，数值正确无前视)。
    双口径分别取数（禁混合），前视防线正确（window_end>as_of 不取）。
    AR-068 §Q2 新排序（DS-DEV-017）见 tests/test_decision_date_ar068.py。
    """
    prod = os.path.join(ROOT, "data/fusiontrader.db")
    # h5 口径：171 window_end=10-14 ≤ 10-30 → 取到
    h5 = load_icir_from_validation(prod, as_of="2026-10-30", holding_period="h5")
    assert h5.get("gtja191_171") is not None, "h5 行 window_end=10-14 ≤ as_of=10-30 应取到"
    # h20 口径：静态(11-04>10-30)未闭合不取；滚动(09-29≤10-30 已闭合)取到（无前视，DE-159 B1）
    h20 = load_icir_from_validation(prod, as_of="2026-10-30", holding_period="h20")
    assert set(h20) == {"alpha101_040", "gtja191_144"}, \
        f"h20 as_of=10-30 应取到滚动 09-29 行(040/144)，得 {sorted(h20)}"
    # 早于所有 window_end（含滚动最早 09-07）的 as_of → 全不取（前视防线）
    assert load_icir_from_validation(prod, as_of="2026-09-01", holding_period="h5") == {}
    assert load_icir_from_validation(prod, as_of="2026-09-01", holding_period="h20") == {}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
