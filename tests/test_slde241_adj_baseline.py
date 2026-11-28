# -*- coding: utf-8 -*-
"""复权因子回归防线：Route A `compute_factor_series` 等价用例。

迁移背景（DS-DEV-016 · PM-686）：
  原用例依赖 `data/slde241/slde241_backfill.py` 的 `adj_for_stock`，该目录整体缺失、
  原件未入 git 且不可恢复，测试收集阶段即 `ModuleNotFoundError`。被测函数已不在生产
  链路，现役实现为 `scripts/dsde200_backfill_adjfactor_routeA.py` 的
  `compute_factor_series`。本文件将回归防线迁移到现役实现，不是修复旧测试。

核心回归语义（原缺陷：窗口内 adj_factor=NULL 就写 1.0）：
  1) 窗口前已发生的除权事件必须参与累乘，不得因窗口内无事件而得到 1.0；
  2) 窗口前无事件 → 值为 1.0（原正确行为保持）；
  3) 窗口内事件 → 值 = 基线 × 窗口内事件乘数。

真票回放锚点说明（与派单 §五 字面差异，见交付件）：
  派单要求「Route A 重算值 == 生产库 2026-10-30 累计 adj_factor」。实测 000001/000831
  的 10-30 库值是 Route A 之前旧口径产物（Route A 值 394.32/4.946 vs 库 127.66/4.193），
  不构成 Route A 等价锚；而 2026-11-25 是所有 4 只 Route A 实际写入日，重算与库值
  rel=0。故真票主锚点取 11-25；002129/002623 因 10-30 亦为 Route A 产物，追加 10-30 双锚。
"""
import importlib.util
import logging
import pathlib
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "dsde200_backfill_adjfactor_routeA.py"
DB_PATH = ROOT / "data" / "fusiontrader.db"

ROUTE_A_ANCHOR = "2026-11-25"
# 这两只 2026-10-30 库值亦为 Route A 产物，可作双锚点（000001/000831 的 10-30 为旧口径，不纳入）
ROUTE_A_1030 = {"sz.002129", "sz.002623"}
REAL_CODES = ("sz.000001", "sz.000831", "sz.002129", "sz.002623")

_MOD = None
_GBBQ = None


def _load_routeA():
    """从 scripts/ 按路径加载被测模块。

    被测脚本在模块级创建 `data/dsde200/logs/` 与 FileHandler；本单硬边界禁止动 data/，
    故导入瞬间临时抑制 mkdir 与文件日志（load 后立即恢复，仅作用于导入窗口）。
    """
    _mkdir, _basic, _filehandler = (
        pathlib.Path.mkdir,
        logging.basicConfig,
        logging.FileHandler,
    )

    class _NullHandler(logging.Handler):
        def __init__(self, *args, **kwargs):
            super().__init__()

    pathlib.Path.mkdir = lambda self, *a, **k: None
    logging.basicConfig = lambda **k: None
    logging.FileHandler = _NullHandler
    try:
        spec = importlib.util.spec_from_file_location("routeA_under_test", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        pathlib.Path.mkdir, logging.basicConfig, logging.FileHandler = (
            _mkdir,
            _basic,
            _filehandler,
        )


def _S():
    global _MOD
    if _MOD is None:
        _MOD = _load_routeA()
    return _MOD


# ---------- 合成用例：直接构造 dates/closes/events，不读外部文件 ----------

def test_carryforward_pre_window_event_participates():
    """窗口前有除权事件：窗口值 = 基线累乘结果（≠ 1.0），不得因窗口内无事件写 1.0。

    事件日 2026-06-06 不在交易日序列内（除权登记日/数据缺口场景），Route A 按
    `bisect_left` 取严格早于事件日的最近收盘 06-05=10.0，送股率 1.0（10 送 10）
    → ref=10/2=5，m=2.0；映射段以 `ev_date<=t` 前视，故 11-10 起应携带 2.0。
    """
    dates = [20260605, 20261110, 20261111]
    closes = [10.0, 20.0, 20.0]
    events = [(20260606, 0.0, 0.0, 1.0, 0.0)]

    series = _S().compute_factor_series("sz.000001", dates, closes, events)

    assert series[20260605] == pytest.approx(1.0)   # 事件前 = 上市首日基准
    assert series[20261110] == pytest.approx(2.0)   # 窗口前事件已参与累乘
    assert series[20261111] == pytest.approx(2.0)


def test_no_pre_window_event_is_one():
    """窗口前无除权事件（无基线）：值为 1.0（原正确行为保持）。"""
    series = _S().compute_factor_series("sz.999999", [20261110], [20.0], [])

    assert series[20261110] == pytest.approx(1.0)


def test_window_event_multiplies_on_baseline():
    """窗口内事件：值 = 基线 × 窗口内事件乘数。

    基线事件 06-06（不在交易日序列）：P_prev=06-05 收盘 10 → ref=5，m=2.0；
    窗口内事件 11-10（不在交易日序列）：P_prev=11-09 收盘 15 → 送股率 0.5
    → ref=15/1.5=10，m=1.5；累计 11-10 起 = 2.0 × 1.5 = 3.0。
    """
    dates = [20260603, 20260605, 20261109, 20261111]
    closes = [10.0, 10.0, 15.0, 10.0]
    events = [
        (20260606, 0.0, 0.0, 1.0, 0.0),   # 基线 m=2.0
        (20261110, 0.0, 0.0, 0.5, 0.0),   # 窗口内 m=1.5
    ]

    series = _S().compute_factor_series("sz.000002", dates, closes, events)

    assert series[20260603] == pytest.approx(1.0)
    assert series[20260605] == pytest.approx(1.0)
    assert series[20261109] == pytest.approx(2.0)
    assert series[20261111] == pytest.approx(3.0)


# ---------- 真票回放：Route A 重算值 == 生产库同口径累计 adj_factor ----------

def _resolve_tdx_root():
    """定位本地 gbbq：优先模块常量，其次 AGENTS.md 唯一路径。"""
    candidates = [Path(_S().TDX_ROOT), Path("/home/super/tdx_data/new_tdx")]
    for root in candidates:
        if (root / "T0002" / "hq_cache" / "gbbq").exists():
            return root
    pytest.fail("本地 TDX gbbq 不存在，无法执行真票回放（禁止 skip 掩盖）")


@pytest.fixture(scope="module")
def routeA_env():
    global _GBBQ
    mod = _S()
    root = _resolve_tdx_root()
    mod.TDX_ROOT = root
    mod.GBBQ_PATH = root / "T0002" / "hq_cache" / "gbbq"
    _GBBQ = mod.load_gbbq_events()  # 模块级只读一次，避免 4 只真票重复解析 gbbq
    return mod


def _db_adj(code: str, trade_date: str):
    """只读查询生产库指定日 adj_factor。"""
    if not DB_PATH.exists():
        pytest.fail(f"生产库缺失：{DB_PATH}，无法核对真票锚点（禁止 skip 掩盖）")
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        cur = con.execute(
            "SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?",
            (code, trade_date),
        )
        row = cur.fetchone()
    finally:
        con.close()
    assert row is not None, f"生产库无 {code} {trade_date} 记录"
    assert row[0] is not None, f"生产库 {code} {trade_date} adj_factor 为空"
    return float(row[0])


@pytest.mark.parametrize("code", REAL_CODES)
def test_real_ticket_matches_db(code, routeA_env):
    """真实 gbbq + TDX 日线重算的累计因子 == 生产库累计 adj_factor。

    主锚点 2026-11-25（Route A 实际写入日，4 只全部 rel=0）；
    002129/002623 追加 2026-10-30 双锚（其 10-30 库值亦为 Route A 产物）。
    """
    dates, closes = routeA_env.load_day_closes(code)
    assert dates and closes, f"{code} 本地 TDX 日线缺失"
    events = _GBBQ.get(code, [])
    series = routeA_env.compute_factor_series(code, dates, closes, events)

    anchor = int(ROUTE_A_ANCHOR.replace("-", ""))
    assert anchor in series, f"{code} 重算序列不含 {ROUTE_A_ANCHOR}"
    assert series[anchor] == pytest.approx(_db_adj(code, ROUTE_A_ANCHOR), rel=1e-6), \
        f"{code} Route A {ROUTE_A_ANCHOR} 重算 != 库值"

    if code in ROUTE_A_1030:
        assert series[20261030] == pytest.approx(_db_adj(code, "2026-10-30"), rel=1e-6), \
            f"{code} Route A 2026-10-30 重算 != 库值"
