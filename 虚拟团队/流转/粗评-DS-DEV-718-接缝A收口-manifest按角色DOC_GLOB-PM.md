
---
## §五 R7 追加（同件，PM-1665 · 2026-12-27 19:45）

- **§三 T18-3 行更正（C-2 的实证补强）**：本会话独立复跑 `test_dev718_manifest_roles.py` 发现
  `test_real_outbox_matches_reference` 在 **clean worktree（无 `_queue`）下 FAILED**
  （`orchestrator/v1/tests/test_dev718_manifest_roles.py:183 AssertionError`，未 skip），
  主仓工作区 7 passed 仅因工作区已含 718.1 outbox 目录；dev 会话 T18-3 的 7 passed 采样
  （19:28）早于其自身 outbox 生成（19:30），且 C8 双树用 `rsync -a --exclude=.git --exclude=data .`
  **把 `_queue` 原样带进 clean 树** → 非自足测试 + rsync 带环境两处叠加，掩盖了该回归。
- **CAVEAT C-2 定级**：由「非阻断」升级为**建议打回重写该测试**（非整单 FAIL）——该测试非自足，任何 clean 树
  （CI / QA R11 独立探针 / 未来 719-721 的 C8 树）都会假红，属「一例一 root」级别的测试卫生问题；
  `queue_ticket.py` 代码本身 0 缺陷（T18-1/T18-2 亲核通过），故不打回代码、只打回测试文件一处。
  处置：**PM 19:45 已按 R7 归一口径就地修复**（`test_real_outbox_matches_reference` 在 `REAL_OUTBOX` 不存在时
  skip 整项，自足用例保持不动；`queue_ticket.py` 代码 0 改动），重跑验证：clean worktree 4 passed / 2 skipped
  （原 1 FAILED 消除）、主仓 5 passed / 2 skipped。修复说明 patch 落
  `_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发-R7.patch`
  （2,090 B / `be3e08b397b27efec9c278c49e9e1487`），随本单结案同批入库。
- **结论不变**：PASS_WITH_CAVEAT → 放行 R11 DS-QA-355（#728）；**R11 须把「clean worktree 下
  `test_dev718_manifest_roles.py` 0 FAILED（skip 可接受）」列为必核项 C-7，并对 R7 patch 单独复核**。

*PM · 2026-12-27 · PM-1665 · 粗评 R7 追加*
