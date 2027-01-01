# -*- coding: utf-8 -*-
"""两项攻坚强制落地回归（2027-01-01 核查：宣称达标但未真用 → 机检硬拦）。

1. 证据生成器必填：手写 Evidence Matrix（无 evidence_gen 指纹标记/摘要
   非生成器格式/产物非留痕格式）被 evidence_precheck 硬拦（seal 前退回）；
   生成器产物放行；生成后手改一行指纹不符硬拦；evidence_gen --check 同口径。
2. 拆小单 ≤6：阻塞判据超 6（反例计入、返工新增 A7 计入、声明少报）
   被 dispatch_criteria_check 硬拦（pre_dispatch_check.sh 接入）；≤6 放行。
"""
import hashlib
import importlib.util
from pathlib import Path

from _repo import REPO_ROOT

ROOT = REPO_ROOT


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pre = _load("evidence_precheck")
gen = _load("evidence_gen")
crit = _load("dispatch_criteria_check")


def _gen_delivery(tmp_path):
    items = [{"tag": f"A{i}", "command": "echo ok"} for i in range(1, 6)]
    matrix, _rows = gen.generate(items, tmp_path, Path("evidence"), 10)
    delivery = tmp_path / "交付-test.md"
    delivery.write_text("# 交付\n\n" + matrix, encoding="utf-8")
    return delivery, matrix


def test_generator_matrix_passes_precheck_and_check(tmp_path):
    delivery, matrix = _gen_delivery(tmp_path)
    assert "evidence_gen:v1" in matrix
    hard, _hints = pre.check_evidence(delivery, tmp_path)
    assert hard == [], hard
    assert gen.check_delivery_text(delivery.read_text(encoding="utf-8")) == []
    assert gen.main(["--check", str(delivery)]) == 0


def test_handwritten_matrix_blocked(tmp_path):
    # 手写矩阵：产物真实、size/MD5 抄对、rc 在摘要里——旧机检会放行，
    # 新机检须因无生成器标记/摘要格式/产物留痕格式硬拦。
    ev = tmp_path / "evidence"
    ev.mkdir()
    lines = ["## Evidence Matrix", "", gen.MATRIX_HEADER, gen.MATRIX_SEP]
    for i in range(1, 6):
        art = ev / f"E{i}_hand.txt"
        art.write_text(f"pytest 输出摘录\n{i} passed\nrc=0\n", encoding="utf-8")
        lines.append(
            f"| E{i} | `.venv/bin/python -m pytest tests/test_x.py -q` "
            f"| {i} passed，rc=0 | evidence/E{i}_hand.txt "
            f"| {int(art.stat().st_mtime)} | {art.stat().st_size} "
            f"| {hashlib.md5(art.read_bytes()).hexdigest()} |")
    delivery = tmp_path / "交付-hand.md"
    delivery.write_text("# 交付\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    hard, _hints = pre.check_evidence(delivery, tmp_path)
    joined = "\n".join(hard)
    assert "无 evidence_gen 生成器指纹标记" in joined, hard
    assert "输出摘要非生成器格式" in joined, hard
    assert "产物非生成器留痕格式" in joined, hard
    assert gen.main(["--check", str(delivery)]) == 1


def test_tampered_generator_matrix_blocked(tmp_path):
    delivery, _matrix = _gen_delivery(tmp_path)
    text = delivery.read_text(encoding="utf-8").replace("echo ok", "echo tampered", 1)
    delivery.write_text(text, encoding="utf-8")
    hard, _hints = pre.check_evidence(delivery, tmp_path)
    assert any("fp 与 E 行原文指纹不一致" in h for h in hard), hard
    assert gen.main(["--check", str(delivery)]) == 1


def _dispatch(a_ids, r_ids=(), declared=None, extra=""):
    lines = ["### §三-A 正向门槛"]
    lines += [f"- **{a}（阻塞）**：判据" for a in a_ids]
    lines.append("### §三-B 反例门槛")
    lines += [f"- {r}：反例" for r in r_ids]
    lines.append("### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）")
    if declared is not None:
        lines.append(f"**判据上限**：阻塞判据 {declared} 条。")
    if extra:
        lines.append(extra)
    return "\n".join(lines) + "\n"


def test_criteria_six_passes():
    # DS-DEV-746 口径：A1–A3 + R1–R3 = 6，声明 6
    text = _dispatch(["A1", "A2", "A3"], ["R1", "R2", "R3"], declared=6)
    assert crit.check_dispatch(text) == []


def test_criteria_over_six_blocked_counterexamples_count():
    # 反例「并入不另计」不成立：A1–A6 + R1–R3 = 9
    text = _dispatch([f"A{i}" for i in range(1, 7)], ["R1", "R2", "R3"], declared=6)
    problems = crit.check_dispatch(text)
    assert any("超上限" in p for p in problems), problems
    assert any("少于实数" in p for p in problems), problems


def test_criteria_rework_added_a7_blocked():
    # DS-DEV-747 口径：原 A1–A6，返工补充新增 A7 → 7 条（改写 A6 不重复计）
    text = _dispatch([f"A{i}" for i in range(1, 7)], declared=6,
                     extra="## §十三 返工补充\n"
                           "- **新增阻塞判据 A7（阻塞）**：新判据\n"
                           "- **A6（阻塞，改写后）**：改写不重复计")
    problems = crit.check_dispatch(text)
    assert any("阻塞判据 7 条超上限" in p for p in problems), problems


def test_criteria_checkbox_items_counted():
    # SL-DEV-070 口径：§三-A 勾选框条目 A1–A9 + §三-B 表格 R1–R6 = 15
    lines = ["### §三-A 正向门槛（A1–A9，全部满足才准交付）"]
    lines += [f"- [ ] **A{i} 判据**：内容" for i in range(1, 10)]
    lines.append("### §三-B 反例门槛（R1–R6）")
    lines += [f"| R{i} | 反例输入 | 必须拒绝 |" for i in range(1, 7)]
    problems = crit.check_dispatch("\n".join(lines))
    assert any("阻塞判据 15 条超上限" in p for p in problems), problems


def test_criteria_nonblocking_not_counted_and_cli(tmp_path):
    text = _dispatch([f"A{i}" for i in range(1, 7)], declared=6,
                     extra="| A7 | 非阻塞 | `echo x` | caveat |")
    assert crit.check_dispatch(text) == []
    ok = tmp_path / "派单-ok.md"
    ok.write_text(text, encoding="utf-8")
    assert crit.main([str(ok)]) == 0
    bad = tmp_path / "派单-bad.md"
    bad.write_text(_dispatch([f"A{i}" for i in range(1, 8)]), encoding="utf-8")
    assert crit.main([str(bad)]) == 2


def test_criteria_template_format_without_labels_blocked():
    text = "### §三-A 正向门槛\n- 功能跑通\n### §三-C 判据上限\n（未分级）\n"
    assert crit.check_dispatch(text), "模板格式未分级须硬拦"
    # QA 复核单 C 口径（无 §三-A/B/C）不在本机检范围，不拦
    qa = "## §三 交付与结论口径\n- C1–C10 逐条结果、R1–R6 反例逐条结果\n"
    assert crit.check_dispatch(qa) == []
