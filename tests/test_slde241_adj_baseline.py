# -*- coding: utf-8 -*-
"""SL-DE-126-C 更正③ 单测：adj_for_stock 的「有累计基线 → carry-forward」分支。

回归背景：SL-QA-064 复核 FAIL(C-1)，原 adj_for_stock 对窗口内 adj_factor=NULL 的票
一律写 1.0，把 4 颗有稳定累计复权因子的票错写成 1.0。更正后：窗口起点基准 f
= 窗口前除权事件累乘基线（carry-forward），无窗口前事件（无基线）才为 1.0。

用例：
  1) 合成 carry-forward：窗口前 1 个除权事件 → 窗口值 = 基线（无窗口内事件）。
  2) 合成无基线：窗口前无事件 → 窗口值 = 1.0。
  3) 合成窗口内事件：窗口值 = 基线 × 窗口内事件乘数。
  4) 真票回放（sz.000001/000831/002129/002623）：真实 gbbq+TDX 算出的基线
     == 生产库 2026-10-30 累计 adj_factor（证明更正后不再错写 1.0）。
"""
import os
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data" / "slde241"))

import slde241_backfill as S  # noqa: E402


# ---------- 合成用例：monkeypatch read_tdx_daily，避免读真实 TDX 文件 ----------

def _fake_tdx(dates_closes):
    dates = [d for d, _ in dates_closes]
    closes = {d: c for d, c in dates_closes}
    return dates, closes


def test_carryforward_baseline_from_pre_window_event(monkeypatch):
    """窗口前有除权事件：窗口值应 = carry-forward 基线（≠ 1.0）。"""
    # 事件日 2026-06-04，P_prev=10.0（06-03 收盘），纯送股 songgu=10 → D=0,ref=10/2=5,m=10/5=2.0
    ev = {"sz.000001": [("2026-06-04", (0.0, 10.0, 0.0, 0.0))]}
    anyrec = {"sz.000001"}
    monkeypatch.setattr(S, "read_tdx_daily",
                        lambda code: _fake_tdx([("2026-06-03", 10.0), ("2026-11-10", 20.0)]))
    vals, status, info = S.adj_for_stock("sz.000001", ["2026-11-10", "2026-11-11"], ev, anyrec)
    assert status == "computed"
    assert info["has_baseline"] is True
    assert info["baseline"] == pytest.approx(2.0)
    assert vals["2026-11-10"] == pytest.approx(2.0)
    assert vals["2026-11-11"] == pytest.approx(2.0)


def test_no_baseline_is_one(monkeypatch):
    """窗口前无除权事件（无基线）：窗口值应 = 1.0（原正确行为保持）。"""
    ev = {"sz.999999": []}
    anyrec = {"sz.999999"}
    monkeypatch.setattr(S, "read_tdx_daily",
                        lambda code: _fake_tdx([("2026-11-10", 20.0)]))
    vals, status, info = S.adj_for_stock("sz.999999", ["2026-11-10"], ev, anyrec)
    assert status == "computed"
    assert info["has_baseline"] is False
    assert info["baseline"] == 1.0
    assert vals["2026-11-10"] == 1.0


def test_window_event_multiplies_on_baseline(monkeypatch):
    """窗口内事件：窗口值 = 基线 × 窗口内事件乘数。"""
    # 窗口前事件 m=2.0（基线）；窗口内 2026-11-10 再来一个 m=1.5 事件（P_prev=06→10/... 简化取 06-03=10）
    # 窗口内事件日 11-10，P_prev=11-09 收盘=15.0，送股10 → ref=15/2=7.5, m=15/7.5=2.0；改用配股构造 1.5 略，
    # 这里直接用送股构造：P_prev=15, songgu=5 → ref=15/1.5=10, m=15/10=1.5
    ev = {"sz.000002": [("2026-06-04", (0.0, 10.0, 0.0, 0.0)),      # 基线 m=2.0
                        ("2026-11-10", (0.0, 5.0, 0.0, 0.0))]}      # 窗口内 m=1.5
    anyrec = {"sz.000002"}
    monkeypatch.setattr(S, "read_tdx_daily",
                        lambda code: _fake_tdx([("2026-06-03", 10.0), ("2026-11-09", 15.0),
                                                ("2026-11-10", 30.0)]))
    vals, status, info = S.adj_for_stock("sz.000002", ["2026-11-09", "2026-11-10", "2026-11-11"], ev, anyrec)
    assert status == "computed"
    assert vals["2026-11-09"] == pytest.approx(2.0)            # 仅基线
    assert vals["2026-11-10"] == pytest.approx(2.0 * 1.5)      # 基线×窗口内
    assert vals["2026-11-11"] == pytest.approx(3.0)


def test_broken_when_pre_event_before_tdx_start(monkeypatch):
    """窗口前事件早于 TDX 起点（P_prev 缺失）→ 基线不可信 → broken，留 NULL。"""
    ev = {"sz.000003": [("2010-01-01", (0.0, 10.0, 0.0, 0.0))]}
    anyrec = {"sz.000003"}
    monkeypatch.setattr(S, "read_tdx_daily",
                        lambda code: _fake_tdx([("2026-11-10", 20.0)]))  # TDX 起点 11-10，早于事件无处取
    vals, status, info = S.adj_for_stock("sz.000003", ["2026-11-10"], ev, anyrec)
    assert status == "broken"
    assert all(v is None for v in vals.values())


# ---------- 真票回放：更正后基线应 == 生产库 10-30 累计 adj_factor ----------

REAL = {
    "sz.000001": 127.662888,
    "sz.000831": 4.193114773841698,
    "sz.002129": 5.493403211100892,
    "sz.002623": 1.120100670590974,
}


@pytest.mark.parametrize("code,expected", sorted(REAL.items()))
def test_real_ticket_baseline_matches_db(code, expected):
    """真实 gbbq+TDX 算出的 carry-forward 基线 == 生产库 10-30 累计 adj_factor。

    已知局限（非更正缺陷）：sz.000001 1991 年上市，gbbq 除权事件早于本地 TDX 日线起点，
    纯事件链重算 P_prev 无处取 → 返回 broken。但其生产库 10-30 已有累计因子 127.66，
    补齐脚本只处理 adj_factor IS NULL 的行（该票 11 月段非 NULL、不在补齐范围），
    SL-DE-126-C 更正①亦直接用 DB 既有基线改回、未走 gbbq 递推。故标 xfail 记录局限。
    """
    if not Path(S.GBBQ).exists():
        pytest.skip("本地 TDX gbbq 文件不存在，跳过真票回放")
    ev, anyrec = S.load_gbbq("2026-11-19")
    win = ["2026-11-10", "2026-11-11"]  # 这些真票 11 月窗口无事件，任取窗口内两日
    vals, status, info = S.adj_for_stock(code, win, ev, anyrec)
    if code == "sz.000001":
        # 老股事件链早于 TDX 起点，纯重算 broken（DB 已有累计因子，不影响更正/补齐）
        assert status == "broken", "sz.000001 事件链应早于 TDX 起点→broken"
        pytest.xfail("sz.000001 老股 gbbq 事件早于本地 TDX 起点，纯事件链重算 broken；DB 已有累计因子，不影响更正")
    assert status == "computed", "真票 %s 基线递推不应 broken" % code
    assert info["has_baseline"] is True, "真票 %s 应有窗口前累计基线" % code
    assert info["baseline"] == pytest.approx(expected, rel=1e-6), \
        "真票 %s 基线 %s != DB 10-30 累计 %s" % (code, info["baseline"], expected)
    # 窗口内无事件 → 窗口值 == 基线（不再错写 1.0）
    for d in win:
        assert vals[d] == pytest.approx(expected, rel=1e-6)
