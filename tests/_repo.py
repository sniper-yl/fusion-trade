"""tests/_repo.py —— 遗留测试的仓库根解析（禁硬编码 Windows 路径）。

背景：tests/ 下 11 个文件早期在 Windows 开发机写死 `D:/文档/WorkBuddy/FusionTrader`，
在 Linux 上运行会创建字面量 `D:/...` 残迹目录并污染仓库根（2026-12-27 G-3 清理）。
本模块统一改为按 `__file__` 解析仓库根；如某测试需要真实库而库不存在，调用方自行 skip。
"""
from __future__ import annotations

from pathlib import Path

# tests/_repo.py -> tests -> 仓库根
REPO_ROOT = Path(__file__).resolve().parents[1]
