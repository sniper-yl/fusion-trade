#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-157 R-A 回归：build_records 每票只调一次 fetch_cninfo_active + 异常全走 R-2 降级。

既有 test_dsde118_hardening.py 5 项不改（本文件为新增，不删改任何既有断言）。
设计：
  T1 正常路径：patch fetch_cninfo_active 返回空，断言每票调用次数 == 1（非 2）、cninfo_req 计数一致。
  T2 异常路径：patch fetch 抛 RetriesExhausted，断言不冒泡、调用次数 == 1、失败票收录、error log 被调用。
  T3 静态守卫：build_records 源码中 fetch_cninfo_active( 调用点恰 1 处（def 定义行不算）。
"""
import inspect
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from scripts.dsde118_disclosure_scheduler import (
    build_records, fetch_cninfo_active, RetriesExhausted,
)


def _em_df():
    return pd.DataFrame({
        "raw_code": ["600000", "000001"],
        "report_period": ["0930", "0930"],
        "name": ["浦发银行", "平安银行"],
        "first_scheduled_date": ["2026-10-20", "2026-10-20"],
        "actual_disclosure_date": ["2026-10-25", "2026-10-25"],
    })


def test_t1_each_code_fetched_exactly_once():
    """正常路径：2 只票 → fetch 调用恰 2 次（每票 1 次），不再是 4 次（双调）。"""
    with patch("scripts.dsde118_disclosure_scheduler.fetch_cninfo_active") as mock_fetch, \
         patch("scripts.dsde118_disclosure_scheduler.fetch_eastmoney_all") as mock_em, \
         patch("scripts.dsde118_disclosure_scheduler.write_error_log"):
        mock_em.return_value = _em_df()
        mock_fetch.return_value = []  # 无 CNINFO 命中，走空返回分支
        out, hit, req, fails = build_records(_em_df(), ["sh.600000", "sz.000001"])

    assert mock_fetch.call_count == 2, (
        f"2 票应恰好 2 次 fetch（每票 1 次），实际 {mock_fetch.call_count}"
        "（=4 说明双调 bug 未修）")
    codes = [c.args[0] for c in mock_fetch.call_args_list]
    assert sorted(codes) == ["000001", "600000"], f"每票各调用一次，实际调用参数 {codes}"
    assert req == 2, f"cninfo_req 应=2（每票 +1），实际 {req}"
    assert hit == 0 and fails == []
    assert {r["code"] for r in out} == {"sh.600000", "sz.000001"}
    print(f"  T1 PASS: 2 票 fetch 调用 {mock_fetch.call_count} 次（每票 1 次）")


def test_t2_exception_goes_through_r2_degrade_no_second_call():
    """异常路径：单票 RetriesExhausted → 不冒泡、只调 1 次、失败票收录、error log 记录。"""
    with patch("scripts.dsde118_disclosure_scheduler.fetch_cninfo_active") as mock_fetch, \
         patch("scripts.dsde118_disclosure_scheduler.write_error_log") as mock_err, \
         patch("scripts.dsde118_disclosure_scheduler.fetch_eastmoney_all") as mock_em:
        mock_em.return_value = _em_df()

        def side(code6):
            raise RetriesExhausted(code6, 503, "HTTP 503 after 3 retries")
        mock_fetch.side_effect = side

        # 不应冒泡中断
        out, hit, req, fails = build_records(_em_df(), ["sh.600000", "sz.000001"])

    assert mock_fetch.call_count == 2, (
        f"异常票也应只调 1 次（共 2 次），实际 {mock_fetch.call_count}")
    assert req == 2
    assert sorted(f["code6"] for f in fails) == ["000001", "600000"]
    assert all(f["last_status"] == 503 for f in fails)
    assert mock_err.called
    assert {r["code"] for r in out} == {"sh.600000", "sz.000001"}  # 东财兜底保留
    print(f"  T2 PASS: 异常票 fetch 各 1 次、降级收录 2 票、error log 被调用")


def test_t3_static_call_site_count_is_one():
    """静态守卫：build_records 源码中 fetch_cninfo_active( 调用点恰 1 处。"""
    src = inspect.getsource(build_records)
    # 去掉纯注释行后计数，避免注释里的函数名干扰
    code_lines = [ln for ln in src.splitlines() if not ln.strip().startswith("#")]
    n = "\n".join(code_lines).count("fetch_cninfo_active(")
    assert n == 1, f"build_records 中 fetch 调用点应恰 1 处，实际 {n}（>1 即双调回归）"
    print(f"  T3 PASS: 静态调用点 = {n}")


if __name__ == "__main__":
    test_t1_each_code_fetched_exactly_once()
    test_t2_exception_goes_through_r2_degrade_no_second_call()
    test_t3_static_call_site_count_is_one()
    print("\n=== DS-DE-157 R-A 三项回归全过 ===")
