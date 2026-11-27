#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DEV-024 离线回归用例：收尾路径 R-3 进度写码契约。

背景：scripts/dsde118_disclosure_scheduler.py L746 曾按 dict 使用 records
（records.keys()），而 build_records() 实际返回 list[dict]（L388-391），
导致 AttributeError 使 R-3/R-4 从未执行。

本用例不运行 scheduler 全量（会发 5222 次 CNINFO 请求 + 写库），只做：
  1) 从源码中取出 L746 那一行的**真实表达式**，用样例 records 执行，
     断言 completed_codes 精确匹配预期（含非 A 股/空码排除）；
  2) 把模块 EVID 指到临时目录，验证 _save_progress 落盘 JSON 结构合法；
  3) 静态检查源码中不存在 records.keys()。

运行：python scripts/dsde118/test_progress_codes.py
"""
import ast
import importlib.util
import json
import sys
import tempfile
import textwrap
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "dsde118_disclosure_scheduler.py"


def _extract_progress_expr_lines():
    """取出 L746 收尾段 completed_codes 赋值语句的源码行（原文，不做改写）。"""
    lines = SRC.read_text(encoding="utf-8").splitlines()
    hits = [i for i, ln in enumerate(lines) if ln.strip().startswith("completed_codes =") ]
    # 收尾段那一条：文件内最后一条 completed_codes 赋值（前面的是 L667 的 _load_progress）
    assert hits, "源码中未找到 completed_codes 赋值语句"
    idx = hits[-1]
    # 括号平衡：单行修复应一行闭合；若未来拆行，按括号深度继续收集
    depth = 0
    out = []
    for ln in lines[idx:]:
        out.append(ln)
        depth += sum(ln.count(ch) for ch in "([{") - sum(ln.count(ch) for ch in ")]}")
        if depth <= 0:
            break
    return out


def _exec_progress_expr(records):
    src_lines = _extract_progress_expr_lines()
    # 源码行带 12 空格缩进，需 dedent 才能在模块级 exec
    snippet = textwrap.dedent("\n".join(src_lines))
    ns = {"records": records}
    exec(compile(snippet, "<progress-line-under-test>", "exec"), ns)
    return ns["completed_codes"]


def _load_module():
    spec = importlib.util.spec_from_file_location("dsde118_scheduler_under_test", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def case_codes():
    records = [
        {"code": "sh.600001", "name": "A", "report_period": "0930", "first": None, "actual": "2026-10-30", "source_tag": "cninfo"},
        {"code": "sz.000001", "name": "B", "report_period": "0930", "first": None, "actual": "2026-10-31", "source_tag": "eastmoney"},
        {"code": "bj.830001", "name": "C", "report_period": "0630", "first": None, "actual": None, "source_tag": "eastmoney"},
        {"code": "sh.688001", "name": "D", "report_period": "1231", "first": "2027-03-01", "actual": None, "source_tag": "eastmoney"},
        {"code": "hk.00700", "name": "E", "report_period": "0930", "first": None, "actual": None, "source_tag": "cninfo"},
        {"code": "", "name": "F", "report_period": "0930", "first": None, "actual": None, "source_tag": "eastmoney"},
        {"code": None, "name": "G", "report_period": "0930", "first": None, "actual": None, "source_tag": "eastmoney"},
    ]
    got = _exec_progress_expr(records)
    expected = {"sh.600001", "sz.000001", "bj.830001", "sh.688001"}
    assert got == expected, f"completed_codes 不匹配：got={sorted(got)} expected={sorted(expected)}"
    print(f"[PASS] 代码集合精确匹配 {len(got)} 只；非 A 股/空码已排除")


def case_empty():
    got = _exec_progress_expr([])
    assert got == set(), f"空 records 应得空集合，实际 {got}"
    print("[PASS] 空 records → 空集合")


def case_save_progress():
    mod = _load_module()
    with tempfile.TemporaryDirectory() as td:
        mod.EVID = Path(td)  # 仅临时目录，不碰 data/dsde118
        mod._save_progress("20261127_TEST", {"sh.600001", "sz.000001"})
        p = Path(td) / "progress_20261127_TEST.json"
        assert p.exists(), "进度文件未生成"
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data == {"completed_codes": ["sh.600001", "sz.000001"]}, f"JSON 结构非法：{data}"
        rd = mod._load_progress("20261127_TEST")
        assert rd == {"sh.600001", "sz.000001"}, f"回读不一致：{rd}"
    print("[PASS] _save_progress 落盘/回读合法（临时目录）")


def case_static_no_keys():
    text = SRC.read_text(encoding="utf-8")
    assert "records.keys()" not in text, "源码仍存在 records.keys()（dict 用法残留）"
    # 同时确认 build_records 仍返回 list（未被本单改动）
    tree = ast.parse(text)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "build_records")
    returns = [n for n in ast.walk(fn) if isinstance(n, ast.Return)]
    assert len(returns) == 1, f"build_records 返回语句数异常：{len(returns)}"
    print("[PASS] 无 records.keys() 残留；build_records 返回结构未改动")


def main():
    case_codes()
    case_empty()
    case_save_progress()
    case_static_no_keys()
    print("ALL PASS")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        print(f"[FAIL] {e}", file=sys.stderr)
        sys.exit(1)
