# 复核单：DS-QA-273 · DS-DEV-299（close 闸门交付件内容校验·业主-R1 落地）独立复核

> **性质**：R11 独立复核（改骨架判定逻辑=代码改动 → 05 §四 必派；修骨架单先例 DS-DEV-082/077/079）
> **复核对象**：`orchestrator/v1/orchestrator.py` 的 `validate_deliverable_head()` + `sign close` 闸门接入 + 测试件
> **派单件**：`流转/派单-DS-DEV-299-close闸门交付件内容校验-开发.md`
> **交付件**：`流转/交付-DS-DEV-299-close闸门交付件内容校验-开发.md`
> **基线**：PM 主仓 `master@b1406a1`（本单改动全部为未提交工作区改动）
> **派发回合**：PM-1318｜**R11 预取复核号**：DS-QA-273

## §一 改动面（提交前三件齐）

| 文件 | 性质 |
|---|---|
| `orchestrator/v1/orchestrator.py` | +`import re`；+`validate_deliverable_head()`；`sign close` 分支在 `move_task(done)` **之前**接内容校验 |
| `orchestrator/v1/tests/test_validate_deliverable_head.py` | 新增 9 例（合规/派单拷贝/错单号/前缀串号/ASCII 冒号/裁定分流/CRLF/`find_deliverable` 语义不变） |

**判据实现要点**（复核须逐条打勾）：
- 首行匹配 `^#\s*交付：<tid>(?![A-Za-z0-9_-])`：全角冒号为准；`DS-DEV-2991` 之类更长单号不得误判通过。
- `裁定-*.md` / `架构判定-*.md` 按 DS-DEV-079 `sign_gate.RULING_FIRST_LINES` 分流豁免，不套 `# 交付：`。
- 不改 `find_deliverable()` 返回语义（`cmd_sign accept` 亦调用它）。
- 不合规 → **拒签 close（rc≠0），卡不变 done**，报错写明 `首行不含 …（疑拷贝件/占位件）`。
- 存量不动：只接管 **有交付件** 的 close 路径；`deliverable is None` 的老分支保持原样。

## §二 复核方法（禁在仓库内跑 v1 单测，必须沙箱）

```
# 1) 建沙箱：必须保持 orchestrator/v1 两级目录（safeio.REPO_ROOT = V1_ROOT.parent.parent）
S=$(mktemp -d /tmp/opencode/qa273.XXXXXX)
mkdir -p "$S/orchestrator/v1" "$S/虚拟团队"
cp /home/super/workbuddy/fusion-trade/orchestrator/v1/*.py "$S/orchestrator/v1/"
cp -a /home/super/workbuddy/fusion-trade/orchestrator/v1/tests "$S/orchestrator/v1/"
cp -a /home/super/workbuddy/fusion-trade/虚拟团队/纲领 /home/super/workbuddy/fusion-trade/虚拟团队/流转 "$S/虚拟团队/"
cp /home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md "$S/虚拟团队/"

# 2) 回归 + 本单用例（用项目自带 .venv，不 pip install）
cd "$S/orchestrator/v1" && PYTHONPATH="$S/orchestrator/v1" \
  /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest -q \
  test_done_guard.py test_sign_gate.py tests/test_accept_routing_079.py \
  tests/test_r11_exempt_channel_083.py tests/test_min_loop_contract.py \
  tests/test_validate_deliverable_head.py

# 3) 三条核心验收（派单 §三-A）：合规放行 / 派单拷贝件阻断 / 架构裁定件豁免
```

**已知预期（非本单回归，PM 2026-12-12 10:20 复测更正）**：
- 同一 full-run 组合下，基线 `b1406a1` 为 **5 failed / 58 passed / 6 subtests**（`dsdev295_r2` 的 FAIL、BLOCK 两子测 + `r3` + `k2b` + `k5`），改后为 **1 failed / 69 passed / 8 subtests**（仅 `k5_dispatched_must_move`），`k2b`/`r3`/`r2` 共 4 项由红转绿。
- `test_k5_dispatched_must_move` 是**既有夹具顺序耦合抖动**：与 `test_done_guard.py` 同进程跑时依赖 `AdvanceAfterDoneReceipt` 夹具顺序，首跑红；单独 `-k k5`（连跑 6 次）、`done_guard+min_loop` 组合（13 passed）、`r11_exempt_083+min_loop`（13 passed）均绿；**基线同组合亦红**，非本单引入。
- 行为等价拆组（基线与改后**同一** `--deselect tests/test_min_loop_contract.py::TestMinLoop::test_k5_dispatched_must_move`）：基线 **4 failed / 58 passed / 6 subtests**，改后 **69 passed / 8 subtests** 全绿。
- **判据**：FAIL 全集（按测试名）不得出现基线之外的项；不要求 k5 转绿，也不接受把 k5 记成「本单已修」。复测环境须带 `虚拟团队/纲领`、`虚拟团队/05-台账.md`、`虚拟团队/流转/`（`test_sign_gate.py` 的 `TestExceptionsTwoWay` 3 例会 `FileNotFoundError`）。
- 计数会随未跟踪的 `test_min_loop_contract.py` 改动漂移——请以**同一次沙箱内基线/改后两跑**为对比依据，并记录所用 deselect 口径。

## §三 结论口径

- **PASS**：§三-A 三条全过 + 回归不劣于基线 + `find_deliverable` 语义未变 + 存量单不因新校验新增失败。
- **PARTIAL**：判据生效但某条回归证据缺（补证据，不重做）。
- **FAIL**：破坏 `cmd_sign accept`、使存量已结案单重新变红、或 `# 交付：` 校验可被拷贝派单件绕过。

## §四 硬约束

- 禁在仓库内跑 v1 单测/`test_done_guard.py`（PM-1136 红线，曾 rmtree 真实 `sessions/`）；只在 `/tmp` 沙箱。
- 报告只写 `虚拟团队/流转/复核报告-DS-QA-273-*DS-DEV-299*-测试质量.md`。
- 禁改 `orchestrator/v1/*.py`、禁 commit/push（提交归 PM 结案）。
