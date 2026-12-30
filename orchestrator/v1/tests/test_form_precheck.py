#!/usr/bin/env python3
"""test_form_precheck.py —— form_precheck 三档机检（DS-DEV-734 attempt 4 返工）

覆盖 C1（2026-12-30 新口径）与 R1–R3：
  档1 可自动补正（R1 标题级别/后缀归一、缺解释器行补写、版本不符改写）：
    rc=0，打印「自动补正 + 改前/改后」，交付件副本被就地改写，该项补正后 PASS
  档2 提示不阻断（三必答缺 / patch 无新增 / 路径越界）：
    rc=0，打印「提示受理人补正」清单，交付件不被改写，不进退回重投循环
  档3 红线：证据数字（E1 的 size/MD5/产物路径）与 patch 一律不被自动改写
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "form_precheck.py"

DELIVERY_OK = """# 交付：测试

任务对应：DS-TEST-001

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys;print(sys.version)"` | `3.14.10` | `虚拟团队/流转/x.txt` | 2026-12-30 | 1B | `abc` |
| E1 | `.venv/bin/python -I x.py` | ok | `虚拟团队/流转/x.txt` | 2026-12-30 | 1B | `abc` |

数据口径声明：本轮未动数据清洗/填充逻辑。
指标来源声明：本轮未动指标计算。
未成交·未执行记录声明：不涉及回测或信号。
"""

PATCH_NEW = """diff --git a/scripts/new.py b/scripts/new.py
new file mode 100644
index 0000000..1111111
--- /dev/null
+++ b/scripts/new.py
@@ -0,0 +1 @@
+print("new")
"""

PATCH_ONLY_MOD = """diff --git a/scripts/old.py b/scripts/old.py
index 1111111..2222222 100644
--- a/scripts/old.py
+++ b/scripts/old.py
@@ -1 +1 @@
-x = 1
+y = 2
"""


def _run(tmp_path: Path, delivery: str, patch: str) -> subprocess.CompletedProcess:
    d = tmp_path / "delivery.md"
    p = tmp_path / "change.patch"
    d.write_text(delivery, encoding="utf-8")
    p.write_text(patch, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--delivery", str(d), "--patch", str(p)],
        capture_output=True,
        text=True,
    )


def _run_read(tmp_path: Path, delivery: str, patch: str):
    """返回 (CompletedProcess, 改写后交付件文本)。"""
    d = tmp_path / "delivery.md"
    p = tmp_path / "change.patch"
    d.write_text(delivery, encoding="utf-8")
    p.write_text(patch, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--delivery", str(d), "--patch", str(p)],
        capture_output=True,
        text=True,
    )
    return r, d.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 档1：可自动补正（R1）
# ---------------------------------------------------------------------------

def test_c1_positive_all_pass(tmp_path):
    r, _ = _run_read(tmp_path, DELIVERY_OK, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1/5 精确标题: PASS" in r.stdout
    assert "2/5 解释器行: PASS" in r.stdout
    assert "3/5 三必答字段: PASS" in r.stdout
    assert "4/5 patch 新增文件: PASS" in r.stdout
    assert "5/5 路径范围: PASS" in r.stdout
    assert "自动补正" not in r.stdout  # 正向无补正


def test_r1_heading_level_autofix(tmp_path):
    """`### Evidence Matrix` → 自动归一为 `## Evidence Matrix` + 就地改写 + 打印改前/改后。"""
    r, new_text = _run_read(
        tmp_path, DELIVERY_OK.replace("## Evidence Matrix", "### Evidence Matrix"), PATCH_NEW
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "自动补正" in r.stdout
    assert "### Evidence Matrix" in r.stdout and "## Evidence Matrix" in r.stdout  # 改前/改后
    assert "## Evidence Matrix" in new_text and "### Evidence Matrix" not in new_text  # 就地改写
    assert "1/5 精确标题: PASS" in r.stdout  # 补正后该项 PASS


def test_r1_heading_suffix_autofix(tmp_path):
    """`## Evidence Matrix（七列）` → 自动归一为精确 `## Evidence Matrix`。"""
    r, new_text = _run_read(
        tmp_path, DELIVERY_OK.replace("## Evidence Matrix", "## Evidence Matrix（七列）"), PATCH_NEW
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "自动补正" in r.stdout
    assert "## Evidence Matrix（七列）" in r.stdout and "## Evidence Matrix" in r.stdout
    assert "## Evidence Matrix" in new_text and "（七列）" not in new_text
    assert "1/5 精确标题: PASS" in r.stdout


def test_r1_missing_interpreter_row_autofix(tmp_path):
    """缺 `解释器` 行 → 以实测版本补写（产物列占位），2/5 PASS。"""
    no_interp = DELIVERY_OK.replace(
        '| 解释器 | `.venv/bin/python -c "import sys;print(sys.version)"` | `3.14.10` | '
        '`虚拟团队/流转/x.txt` | 2026-12-30 | 1B | `abc` |\n', ""
    )
    assert "解释器" not in no_interp.split("| E1 |")[0]  # 确认 E 表里确实没有解释器行
    r, new_text = _run_read(tmp_path, no_interp, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "自动补正" in r.stdout
    assert "解释器行（缺）" in r.stdout
    assert "2/5 解释器行: PASS" in r.stdout
    assert "| 解释器 |" in new_text  # 补写行已就地写入


def test_r1_version_mismatch_autofix(tmp_path):
    """解释器版本 3.13.0 ≠ 实测 → 以实测版本改写该行 + 打印改前/改后。"""
    r, new_text = _run_read(
        tmp_path, DELIVERY_OK.replace("`3.14.10`", "`3.13.0`", 1), PATCH_NEW
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "自动补正" in r.stdout
    assert "3.13.0" in r.stdout and "3.14.10" in r.stdout  # 改前/改后
    assert "`3.14.10`" in new_text and "3.13.0" not in new_text  # 就地改写
    assert "2/5 解释器行: PASS" in r.stdout


# ---------------------------------------------------------------------------
# 档2：提示不阻断（rc 仍 0，不阻断，不进退回重投循环）
# ---------------------------------------------------------------------------

def test_r2_patch_only_mod_hint_not_block(tmp_path):
    """仅改存量文件的 patch → 打印「提示受理人补正」清单，rc=0，不得报 PASS。"""
    r, new_text = _run_read(tmp_path, DELIVERY_OK, PATCH_ONLY_MOD)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "提示受理人补正" in r.stdout
    assert "patch 无新增文件" in r.stdout
    assert "4/5 patch 新增文件: PASS" not in r.stdout  # 不得报 PASS
    assert new_text == DELIVERY_OK  # 交付件不被改写（patch 问题不是可自动补正）


def test_r3_abs_path_hint_not_block(tmp_path):
    """交付路径写 `/home/super/...` → 提示受理人补正，rc=0，交付件不改写。"""
    bad = DELIVERY_OK.replace("`虚拟团队/流转/x.txt`", "`/home/super/foo.txt`")
    r, new_text = _run_read(tmp_path, bad, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "提示受理人补正" in r.stdout
    assert "/home/super/" in r.stdout
    assert "5/5 路径范围: PASS" not in r.stdout
    assert new_text == bad  # 路径越界不是可自动补正 → 不改写


def test_r3_dotdot_path_hint_not_block(tmp_path):
    """交付路径含 `../` → 提示受理人补正，rc=0。"""
    bad = DELIVERY_OK.replace("`虚拟团队/流转/x.txt`", "`../outside.txt`")
    r, _ = _run_read(tmp_path, bad, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "提示受理人补正" in r.stdout
    assert "5/5 路径范围: PASS" not in r.stdout


def test_hint_missing_mandatory_not_block(tmp_path):
    """三必答缺 → 提示受理人补正，rc=0，交付件不改写。"""
    no_mandatory = DELIVERY_OK.replace(
        "指标来源声明：本轮未动指标计算。\n", ""
    ).replace("未成交·未执行记录声明：不涉及回测或信号。\n", "")
    r, new_text = _run_read(tmp_path, no_mandatory, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "提示受理人补正" in r.stdout
    assert "缺三必答字段" in r.stdout
    assert "3/5 三必答字段: PASS" not in r.stdout
    assert new_text == no_mandatory  # 不改写


# ---------------------------------------------------------------------------
# 档3：红线（证据数字 / patch 不被自动改写）
# ---------------------------------------------------------------------------

def test_redline_evidence_numbers_not_rewritten(tmp_path):
    """E1 行的证据数字（size/MD5/产物路径）不得被自动改写。"""
    with_evidence = DELIVERY_OK.replace(
        "| E1 | `.venv/bin/python -I x.py` | ok | `虚拟团队/流转/x.txt` | 2026-12-30 | 1B | `abc` |",
        "| E1 | `.venv/bin/python -I x.py` | ok | `虚拟团队/流转/x.txt` | 2026-12-30 | 999B | `e1md5` |",
    )
    r, new_text = _run_read(tmp_path, with_evidence, PATCH_NEW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "999B" in new_text and "`e1md5`" in new_text  # 证据数字原样保留


def test_redline_patch_not_rewritten(tmp_path):
    """patch 文件本身不得被自动改写（红线：patch/证据件不自动改）。"""
    d = tmp_path / "delivery.md"
    p = tmp_path / "change.patch"
    d.write_text(DELIVERY_OK.replace("## Evidence Matrix", "### Evidence Matrix"), encoding="utf-8")
    p.write_text(PATCH_NEW, encoding="utf-8")
    before = p.read_text(encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--delivery", str(d), "--patch", str(p)],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert p.read_text(encoding="utf-8") == before  # patch 内容未变


# ---------------------------------------------------------------------------
# 工具级硬错误 → rc=1
# ---------------------------------------------------------------------------

def test_missing_delivery_rc1(tmp_path):
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--delivery", str(tmp_path / "nope.md"),
         "--patch", str(tmp_path / "nope.patch")],
        capture_output=True, text=True,
    )
    assert r.returncode == 1
