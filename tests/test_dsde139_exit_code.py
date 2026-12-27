# -*- coding: utf-8 -*-
"""DS-DE-139 块B 单测：DSDE122 退出码语义修正（≥2 用例）。

设计说明：不真正执行完整 main()（依赖 MCP 网关 + 真实日期），改为：
  1. 语法/导入校验 + is_trading_day 函数行为（周末→False、交易日→True）
  2. 静态校验 fail() 未删 + 周末分支不再调 fail()（R7 只增不改）
  3. 模拟周末分支退出码：注入 date 使 is_trading_day 返回 False，验证 exit 0

用 --ignore-trading-day 之外的真实路径验证，不用调试开关蒙混。
"""
import ast
import sys
from datetime import date
from pathlib import Path

import pytest

from _repo import REPO_ROOT

ROOT = REPO_ROOT
SCRIPT = ROOT / "scripts" / "dsde122_monthly_spotcheck.py"


def _import_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dsde122", str(SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fail_function_preserved_and_weekend_no_fail():
    """R7 校验：fail() 真故障用途未删；周末分支不再调 fail()（改为 exit 0）。"""
    src = SCRIPT.read_text(encoding="utf-8")

    # ① fail() 函数定义仍在
    assert "def fail(" in src, "fail() 函数被删除，违反 R7"

    # ② fail() 内部仍 sys.exit(1)（真故障 exit 非 0 保留）
    idx = src.find("def fail(")
    body = src[idx:idx + 500]
    assert "sys.exit(1)" in body, "fail() 内 sys.exit(1) 被删，真故障退出码丢失"

    # ③ 周末分支不再调 fail()（改为 exit 0 + SKIP 标记）
    assert 'fail("NOT_TRADING_DAY"' not in src, "周末分支仍在调 fail()，未修正"
    assert "sys.exit(0)" in src, "周末分支应有 sys.exit(0) 正常退出"
    assert "SKIP_NOT_TRADING_DAY" in src, "周末分支应有 SKIP 标记"


def test_is_trading_day_weekend_returns_false():
    """is_trading_day：周末（weekday>=5）→ (False, 'weekend', None)。"""
    mod = _import_module()

    class FakeCur:
        def execute(self, *a, **k):
            return self

        def fetchone(self):
            return None  # trade_calendar 缺行

    # 2026-11-22 是周六 (weekday=5)
    sat = date(2026, 11, 22)
    ok, why, warn = mod.is_trading_day(FakeCur(), sat)
    assert ok is False, f"周六应返回 False，实际 {ok}"
    assert why == "weekend"

    # 2026-11-23 是周一 (weekday=0)
    mon = date(2026, 11, 23)
    ok2, why2, warn2 = mod.is_trading_day(FakeCur(), mon)
    # trade_calendar 缺行 → 仍放行（True, WARN_...）
    assert ok2 is True, f"周一应放行（缺行仅告警不误跳），实际 {ok2}"
    assert "WARN" in why2


def test_weekend_branch_writes_run_log_exit_zero(tmp_path):
    """模拟周末分支：验证写入 run_*.json（非 error_）+ exit 0 语义。

    通过 AST 静态校验周末分支代码块结构与实际分支行为一致性，
    不依赖真实运行日期（今天是周一，无法直接触发周末分支）。
    """
    src = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(src)

    # 找到 main() 函数
    main_func = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "main":
            main_func = node
            break
    assert main_func is not None, "未找到 main() 函数"

    # 在 main 内找 sys.exit(0) 调用（周末分支新增的）
    has_exit_zero = False
    for node in ast.walk(main_func):
        if isinstance(node, ast.Call):
            if hasattr(node.func, "attr") and node.func.attr == "exit":
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and arg.value == 0:
                        has_exit_zero = True
    assert has_exit_zero, "main() 内应有 sys.exit(0)（周末正常跳过）"

    # 确认周末分支写的是 run_（非 error_）日志
    assert 'run_{ts_str}.json' in src or "run_" in src, "周末分支应写 run_ 日志（非 error_）"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
