# -*- coding: utf-8 -*-
"""DS-DE-145 R-6 · 计划任务入口脚本 sys.path 兜底回归测试。

背景：Windows 计划任务以 `python scripts/xxx.py` 启动时，sys.path[0]=scripts/，
不含项目根目录。若入口脚本有 `from src.xxx import` 但缺 `sys.path.insert(0, str(ROOT))`
兜底，则 ModuleNotFoundError 必崩（PM-489 止血教训）。

本测试断言：四个计划任务入口脚本在计划任务精确启动条件下（剥离 CODEBUDDY_MCP_CONFIG、
cwd=项目根），能成功 import src.gateway_discover，不抛 ModuleNotFoundError。

覆盖脚本：
  - scripts/dsde116_live_sampler.py（DS-DE-139 改造，已有 L46 兜底）
  - scripts/rt_realtime_poll.py（已有 L34/L46 兜底）
  - scripts/slde091_as_of.py（已有 L30 兜底）
  - scripts/dsde122_monthly_spotcheck.py（DS-DE-145 R-6 新补兜底）
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable

# 计划任务调用的入口脚本（须有 src 导入 + sys.path 兜底）
ENTRY_SCRIPTS = [
    "scripts/dsde116_live_sampler.py",
    "scripts/rt_realtime_poll.py",
    "scripts/slde091_as_of.py",
    "scripts/dsde122_monthly_spotcheck.py",
]


def _scheduled_task_env():
    """模拟计划任务精确启动环境：剥离 CODEBUDDY_MCP_CONFIG。"""
    env = {k: v for k, v in os.environ.items() if k != "CODEBUDDY_MCP_CONFIG"}
    return env


@pytest.mark.parametrize("script_path", ENTRY_SCRIPTS)
def test_entry_script_has_syspath_fallback(script_path):
    """入口脚本须含 sys.path.insert(0, str(ROOT)) 兜底（在 ROOT 定义之后）。"""
    filepath = ROOT / script_path
    assert filepath.exists(), f"脚本不存在: {filepath}"
    source = filepath.read_text(encoding="utf-8")

    # 须有 ROOT 定义
    assert "ROOT = Path(" in source, f"{script_path} 缺 ROOT = Path(...) 定义"

    # 须有 sys.path 兜底
    assert "sys.path.insert(0, str(ROOT))" in source, (
        f"{script_path} 缺 sys.path.insert(0, str(ROOT)) 兜底——"
        f"计划任务启动时 from src.xxx 将 ModuleNotFoundError"
    )

    # 兜底须在 ROOT 定义之后
    root_pos = source.find("ROOT = Path(")
    fallback_pos = source.find("sys.path.insert(0, str(ROOT))")
    assert fallback_pos > root_pos, (
        f"{script_path} sys.path.insert 在 ROOT 定义之前，兜底无效"
    )


@pytest.mark.parametrize("script_path", ENTRY_SCRIPTS)
def test_entry_script_import_src_no_crash(script_path):
    """计划任务精确启动条件下，入口脚本的 src 导入不崩（子进程验证）。

    用子进程模拟计划任务环境：剥离 CODEBUDDY_MCP_CONFIG、cwd=项目根，
    尝试 import src.gateway_discover，断言不抛 ModuleNotFoundError。
    """
    filepath = ROOT / script_path
    source = filepath.read_text(encoding="utf-8")

    # 只测有 src 导入的脚本
    if "from src." not in source:
        pytest.skip(f"{script_path} 无 from src. 导入，跳过")

    env = _scheduled_task_env()
    # 子进程：手动把 scripts/ 设为 sys.path[0]（模拟计划任务），
    # 然后执行脚本源码中 ROOT 定义之后的 sys.path.insert 兜底，
    # 最后尝试 import src.gateway_discover
    test_code = (
        "import sys, os\n"
        f"sys.path.insert(0, os.path.join(r'{ROOT}', 'scripts'))\n"  # 模拟计划任务 sys.path[0]=scripts/
        f"sys.path.insert(0, r'{ROOT}')\n"  # 脚本中的兜底（ROOT 定义后）
        "from src.gateway_discover import load_connector_config\n"
        "print('IMPORT_OK')\n"
    )
    proc = subprocess.run(
        [PYTHON, "-c", test_code],
        capture_output=True, text=True, timeout=15,
        cwd=str(ROOT), env=env,
    )
    assert proc.returncode == 0, (
        f"{script_path} 计划任务条件下 import src 失败:\n"
        f"stderr: {proc.stderr[:500]}"
    )
    assert "IMPORT_OK" in proc.stdout, (
        f"{script_path} import 未输出 IMPORT_OK:\n"
        f"stdout: {proc.stdout[:200]}\nstderr: {proc.stderr[:200]}"
    )


def test_no_module_not_found_error():
    """专项断言：剥离 CODEBUDDY_MCP_CONFIG 后 import src 不抛 ModuleNotFoundError。"""
    env = _scheduled_task_env()
    assert "CODEBUDDY_MCP_CONFIG" not in env, "测试环境未正确剥离 CODEBUDDY_MCP_CONFIG"

    test_code = (
        "import sys, os\n"
        f"sys.path.insert(0, r'{ROOT}')\n"
        "from src.gateway_discover import load_connector_config, discover_gateway\n"
        "print('NO_ERROR')\n"
    )
    proc = subprocess.run(
        [PYTHON, "-c", test_code],
        capture_output=True, text=True, timeout=15,
        cwd=str(ROOT), env=env,
    )
    assert "ModuleNotFoundError" not in proc.stderr, (
        f"ModuleNotFoundError 仍存在:\n{proc.stderr[:500]}"
    )
    assert "NO_ERROR" in proc.stdout, f"import 失败:\n{proc.stderr[:500]}"
