# -*- coding: utf-8 -*-
"""SL-DE-150 读取侧 step-function PIT 选择器单测（隔离夹具 + 反例门槛）。

覆盖派单 §四 反例门槛 ≥3 条：
  反例1 夹具注入 snapshot_date > t 行 → selector 结果零命中该行（available 不回退未来行）
  反例2 t 早于最早快照 → available=False 且零行（不抛异常、不取最早行充数）
  反例3 同日同 (code, block_code) 多行（不同 source_tag）→ 去重后 1 行、concept_cnt=1、
           vendor 冲突计数留档（vendor_conflict_cnt / vendor_conflicts）
  正例   跨多快照日 → 每 code/as_of 只取 max(snapshot_date<=t) 最近一档

另覆盖 stock_industry 同口径（PK 含 snapshot_date）与 _norm_date 两格式。
全部用 sqlite3 `:memory:` 夹具，不触生产库、不写盘。
"""
import sqlite3
import sys
from pathlib import Path

import pytest

from _repo import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT))

from src.data import pit_snapshot as pit  # noqa: E402


def _mk_concept_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE concept_membership(code TEXT, block_code TEXT, vendor TEXT, "
        "source_tag TEXT, snapshot_date TEXT, PRIMARY KEY(code, block_code, source_tag))"
    )
    con.execute("CREATE TABLE concept_block(block_code TEXT PRIMARY KEY, block_name TEXT)")
    con.executemany(
        "INSERT INTO concept_block VALUES(?,?)",
        [("BK001", "概念A"), ("BK002", "概念B"), ("BK003", "概念C"), ("BK004", "概念D")],
    )
    rows = [
        # (code, block, vendor, source_tag, snapshot_date)
        ("sh.600000", "BK001", "tdx", "s_w1", "2026-11-11"),
        ("sh.600000", "BK002", "tdx", "s_w1", "2026-11-11"),
        # 未来行：2026-12-28 才出现的第三概念 + 第四概念（as_of=2026-12-01 时必须零命中）
        ("sh.600000", "BK003", "tdx", "s_w3", "2026-12-28"),
        ("sh.600000", "BK004", "tdx", "s_w3", "2026-12-28"),
        # 同日同 (code, block) 多 source_tag：BK001 在 2026-12-02 有两来源 → 去重后 1 行
        ("sh.600000", "BK001", "tdx", "s_w2a", "2026-12-02"),
        ("sh.600000", "BK001", "ifind", "s_w2b", "2026-12-02"),
    ]
    con.executemany("INSERT INTO concept_membership VALUES(?,?,?,?,?)", rows)
    con.commit()
    return con


def test_reverse_1_no_future_rows():
    """反例1：t=2026-12-01，未来 12-28 行零命中，不因 fetch 回退到未来行。"""
    con = _mk_concept_db()
    res = pit.select_concept_membership(con, "sh.600000", "2026-12-01")
    assert res["available"] is True
    assert res["snapshot_date"] == "2026-11-11"  # step-function 取 <=t 最近一档
    codes = {c["block_code"] for c in res["concepts"]}
    assert "BK003" not in codes and "BK004" not in codes  # 未来行零命中
    assert all(c["snapshot_date"] <= "2026-12-01" for c in res["concepts"])
    con.close()


def test_reverse_2_t_before_any_snapshot():
    """反例2：t 早于最早快照 → available=False，零行，不抛异常。"""
    con = _mk_concept_db()
    res = pit.select_concept_membership(con, "sh.600000", "2020-01-01")
    assert res["available"] is False
    assert res["snapshot_date"] is None
    assert res["concepts"] == []
    assert res["concept_cnt"] == 0
    con.close()


def test_reverse_3_same_day_multi_source_tag():
    """反例3（§三-B 门槛3）：同日同 (code, block) 多 source_tag → 去重后 1 行、
    concept_cnt=1、vendor 冲突计数留档（不静默丢弃冲突事实）。"""
    con = _mk_concept_db()
    res = pit.select_concept_membership(con, "sh.600000", "2026-12-02")
    assert res["available"] is True
    assert res["snapshot_date"] == "2026-12-02"
    bk1 = [c for c in res["concepts"] if c["block_code"] == "BK001"]
    assert len(bk1) == 1  # 去重后仅 1 行（派单 §一「同日同 (code, block_code) 去重」）
    # 代表行确定性：source_tag 字典序最小者（s_w2a < s_w2b）
    assert bk1[0]["source_tag"] == "s_w2a" and bk1[0]["vendor"] == "tdx"
    # concept_cnt = 去重后计数 = 1（R11 FAIL ③ 修复：2 → 1）
    assert res["concept_cnt"] == len(res["concepts"]) == 1
    # vendor 冲突计数留档：BK001 同日两 source 行 → 冲突组数 1、线性源行数 2
    assert res["vendor_conflict_cnt"] == 1
    assert res["source_row_cnt"] == 2
    assert bk1[0]["vendor_conflicts"] == 2
    con.close()


def test_reverse_3b_no_conflict_single_source():
    """反例3 对照：同日各 block 均单 source → 去重后行数=线性行数、冲突计数 0。"""
    con = _mk_concept_db()
    res = pit.select_concept_membership(con, "sh.600000", "2026-12-28")
    assert res["available"] is True
    assert res["snapshot_date"] == "2026-12-28"
    assert [c["block_code"] for c in res["concepts"]] == ["BK003", "BK004"]
    assert res["concept_cnt"] == 2 == res["source_row_cnt"]
    assert res["vendor_conflict_cnt"] == 0
    assert all(c["vendor_conflicts"] == 1 for c in res["concepts"])
    con.close()


def test_normal_step_function_across_snapshots():
    """正例：多个 as_of 各取最近一档，证据样例（供交付报告引用）。"""
    con = _mk_concept_db()
    # as_of=2026-11-11 → 2 条（BK001/BK002 @11-11）
    r0 = pit.select_concept_membership(con, "sh.600000", "2026-11-11")
    assert r0["snapshot_date"] == "2026-11-11" and r0["concept_cnt"] == 2
    assert r0["vendor_conflict_cnt"] == 0 and r0["source_row_cnt"] == 2
    assert all(c["vendor_conflicts"] == 1 for c in r0["concepts"])
    # as_of=2026-12-01 → 仍 2 条（无 12-02 前新快照）
    r1 = pit.select_concept_membership(con, "sh.600000", "2026-12-01")
    assert r1["snapshot_date"] == "2026-11-11" and r1["concept_cnt"] == 2
    assert r1["vendor_conflict_cnt"] == 0 and r1["source_row_cnt"] == 2
    assert all(c["vendor_conflicts"] == 1 for c in r1["concepts"])
    # as_of=2026-12-02 → 1 条（去重：BK001 两来源 → 1 行，BK002 被截断）
    r2 = pit.select_concept_membership(con, "sh.600000", "2026-12-02")
    assert r2["snapshot_date"] == "2026-12-02" and r2["concept_cnt"] == 1
    assert r2["vendor_conflict_cnt"] == 1 and r2["source_row_cnt"] == 2
    assert r2["concepts"][0]["block_code"] == "BK001"
    assert r2["concepts"][0]["vendor_conflicts"] == 2
    # as_of=2026-12-28 → 2 条（BK003/BK004 来到，各 1 source）
    r3 = pit.select_concept_membership(con, "sh.600000", "2026-12-28")
    assert r3["snapshot_date"] == "2026-12-28" and r3["concept_cnt"] == 2
    assert r3["vendor_conflict_cnt"] == 0 and r3["source_row_cnt"] == 2
    assert all(c["vendor_conflicts"] == 1 for c in r3["concepts"])
    con.close()


def test_stock_industry_pit_and_nodata():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE stock_industry(code TEXT, tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, "
        "sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT, source_tag TEXT, snapshot_date TEXT, "
        "PRIMARY KEY(code, snapshot_date))"
    )
    con.executemany(
        "INSERT INTO stock_industry VALUES(?,?,?,?,?,?,?,?,?)",
        [
            ("bj.920000", "可选消费", "x", "y", "sw1", "sw2", "sw3", "tdx_local", "2026-11-11"),
            ("bj.920000", "信息技术", "x", "y", "sw1", "sw2", "sw3", "tdx_local", "2026-12-28"),
        ],
    )
    con.commit()
    r1 = pit.select_stock_industry(con, "bj.920000", "2026-12-01")
    assert r1["available"] is True and r1["snapshot_date"] == "2026-11-11"
    assert r1["industry"]["tdx_l1"] == "可选消费"
    r2 = pit.select_stock_industry(con, "bj.920000", "2026-12-29")
    assert r2["snapshot_date"] == "2026-12-28" and r2["industry"]["tdx_l1"] == "信息技术"
    r3 = pit.select_stock_industry(con, "bj.920000", "2020-01-01")
    assert r3["available"] is False and r3["industry"] is None
    con.close()


def test_norm_date_formats():
    assert pit._norm_date("20261201") == "2026-12-01"
    assert pit._norm_date("2026-12-01") == "2026-12-01"
    with pytest.raises(ValueError):
        pit._norm_date("")
    with pytest.raises(ValueError):
        pit._norm_date("bad")