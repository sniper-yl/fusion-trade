# 交付：SL-DEV-067 · C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）

> 单号 SL-DEV-067（策略线 #5095）｜台账回合 SL-470｜立单 2026-12-31
> 承接角色：开发（dev）｜R11：适用（本交付仅为开发侧产出，QA 复核另派 SL-QA-*）
> 施工场地：仓内 worktree `.worktrees/SL-DEV-067`（基于 clean HEAD 40bcd210，分离头）
> 本票为**第 2 次**（返工）：第 1 次因 Evidence Matrix 表头不合规 + 占位值、outbox 根 patch 为 0 字节被 seal 拒；本次按真实测量重建，代码改动与第 1 次相同
> 交付件与 patch 同批导出主仓 `虚拟团队/流转/`：本文件 + `SL-DEV-067.patch` + `_evidence/SL-DEV-067/`

## 三必答

- **数据口径声明**：本单为纯代码文案改动 + 只读核对，不写库、不复制库、不碰 `data/`；生产读取仅 `file:...?mode=ro` 只读，未触及。
- **指标来源声明**：验收指标全部来自本单实跑（pytest 4 项新测、A4 回归 52 passed、grep 扫描、git diff --stat、git apply --check），无外部数据源。
- **未成交·未执行记录声明**：本单无交易/回测执行，无未成交记录。

## 交付摘要

| 项 | 内容 |
|---|---|
| 变更文件 | `src/scheduler/s14.py`（:13 文档串 + :38 常量）、`tests/test_sldev067_s14_copy.py`（新增，63 行） |
| 变更内容 | `UNVERIFIED` 由字面量 `"未验证 · 仅供研究参考"` 改为引用 `selection_engine.UNVERIFIED_TEXT`（`src/selection/engine.py:29` 单一源）；:13 文档串同步改为「未校准，仅供研究」；4 处使用点（:187 / :201 / :212 / :261）不变，仍引用 `UNVERIFIED` |
| 基线 | 主仓 clean HEAD `40bcd210`（施工时）；主仓现 HEAD `de2dfb70` 对 `src/scheduler/s14.py` 无改动（`git diff 40bcd210 HEAD -- src/scheduler/s14.py` 为空），patch 在现 HEAD 上 `git apply --check` 通过 |
| patch | `虚拟团队/流转/SL-DEV-067.patch`（3857 字节 / 84 行；2 文件，+58 −2）；outbox 副本 `patch-SL-DEV-067-1.patch` |
| 未改范围 | 未碰 `web/`、`data/`、`engine.py`、`config/*_connector.json`；未提交、未推送、未改台账/索引/他单文件 |
| 存量备注 | `s14.py:163` `decision_basis="S14 自动模拟·研究参考（未验证，非买卖指令）"` 为存量字段文案，非 C-1 指认的 `UNVERIFIED` 常量，本单不扩围修改（diff 未触及） |

## 验收对照

| 门槛 | 要求 | 实跑结果 |
|---|---|---|
| A1 常量统一 | `UNVERIFIED` 引用 `engine.UNVERIFIED_TEXT` | s14.py:38 `UNVERIFIED = selection_engine.UNVERIFIED_TEXT`；单测 `assertIs(s14.UNVERIFIED, engine.UNVERIFIED_TEXT)` PASSED |
| A2 旧文案清零 | `grep -c "未验证 · 仅供研究参考" src/scheduler/s14.py` = 0 | 0（E1） |
| A3 使用点 | 4 处使用点仍引用常量 | :187 / :201 / :212 / :261，AST 扫描 `UNVERIFIED` 引用 ≥ 5（1 定义 + 4 使用），PASSED |
| A4 回归 | 新测 4 项 + 回归全绿 | 新测 4 passed（E2）；回归 52 passed, 2 warnings（E3） |
| A5 导入分支 | try/except ImportError 双分支结构保留 | 两分支均保留 `from src.selection import engine as selection_engine`，单测 PASSED |
| A6 范围 | `git diff --stat` 仅 2 文件 | 2 files changed, 58 insertions(+), 2 deletions(-)（E4） |
| B1–B3 反例 | 不碰 web/data、不引入第三套文案 | web/ 与 data/ 改动 0 行；未新增第三套文案（E5） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | 虚拟团队/流转/_evidence/SL-DEV-067/E0_interpreter.txt | 1798656214 | 8 | 2222cf36cadc328f8669289d2cc6a3ea |
| E1 | `grep -n "UNVERIFIED" src/scheduler/s14.py`；`grep -c "未验证 · 仅供研究参考" src/scheduler/s14.py` | :38 定义引用 selection_engine.UNVERIFIED_TEXT + 4 使用点(:187/:201/:212/:261)；旧文案计数 0；engine.py:29 UNVERIFIED_TEXT=「未校准，仅供研究」 | 虚拟团队/流转/_evidence/SL-DEV-067/E1_grep.txt | 1798656214 | 817 | 06beb0ad92231d5472a4f5ffc61e1933 |
| E2 | `.venv/bin/python -m pytest tests/test_sldev067_s14_copy.py -v` | 4 passed in 1.42s（test_a1/a2/a3/a5 全 PASSED） | 虚拟团队/流转/_evidence/SL-DEV-067/E2_newtests.txt | 1798656221 | 1268 | eddeada084ad03db0e1e075c02001db2 |
| E3 | `.venv/bin/python -m pytest tests/test_s3_selection.py tests/test_sldev066_outlets.py tests/test_sldev066_scoring.py tests/test_sldev067_s14_copy.py -q` | 52 passed, 2 warnings in 8.50s | 虚拟团队/流转/_evidence/SL-DEV-067/E3_regression.txt | 1798656231 | 1573 | 12b13622a7d766d93140bc01e853a8d1 |
| E4 | `git -C .worktrees/SL-DEV-067 diff HEAD --stat`；`git apply --check --whitespace=nowarn 虚拟团队/流转/SL-DEV-067.patch` | 2 files changed, 58 insertions(+), 2 deletions(-)；APPLY_OK（主仓 HEAD de2dfb70） | 虚拟团队/流转/_evidence/SL-DEV-067/E4_scope_apply.txt | 1798656239 | 478 | e4c773206d45810344952e4b53bc7287 |
| E5 | `git -C .worktrees/SL-DEV-067 diff HEAD --name-only -- web/ data/`；`grep -n "未验证 · 仅供研究参考" src/scheduler/s14.py` | web/ 与 data/ 改动 0 行；旧文案命中 0 行；未引入第三套文案 | 虚拟团队/流转/_evidence/SL-DEV-067/E5_negative.txt | 1798656455 | 322 | c5f59f691492b3f7fc05d6b8c22bf7ea |

## 证据与 patch 清单

- 主仓 `虚拟团队/流转/SL-DEV-067.patch`（3857 字节，2 文件）
- 主仓 `虚拟团队/流转/_evidence/SL-DEV-067/`：`E0_interpreter.txt`、`E1_grep.txt`、`E2_newtests.txt`、`E3_regression.txt`、`E4_scope_apply.txt`、`E5_negative.txt`、`SL-DEV-067.patch`
- outbox `虚拟团队/流转/_queue/outbox/SL-DEV-067.2/`：本交付件 + `patch-SL-DEV-067-1.patch` + `_evidence/SL-DEV-067/`

## 遗留与建议

- worktree `.worktrees/SL-DEV-067` 为施工隔离区，patch 与交付件已导出主仓，可在 QA 复核通过后清理。
- R11 独立复核待守门人另派 `SL-QA-*`（派单 §一 明示不预取）。
