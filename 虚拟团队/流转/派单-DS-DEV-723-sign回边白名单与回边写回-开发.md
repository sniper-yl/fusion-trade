# 派单：DS-DEV-723 · sign 回边白名单对齐回边表 + 回边同批写回索引 + SL 行机械迁移写回

> **单号**：DS-DEV-723
> **索引**：#735
> **派单回合**：PM-1688
> **优先级**：P1
> **承接角色**：开发
> **施工基线**：master `b4d3848`

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|--------|----------|----------|-------------|
| 白名单检查 | `grep DS-DEV-723 虚拟团队/白名单.md` | ☐ 否（非白名单任务） | PM / 2026-12-28 13:05 |
| 读索引实行 | `grep -n "DS-DEV-723" 虚拟团队/流转/00-任务闭环索引.md` | 状态：已派发（#735 新立） | PM / 2026-12-28 13:05 |
| 读台账最新回合 | `grep -A 20 "DS-DEV-723" 虚拟团队/05-台账.md` | 关键记录：PM-1688 立项 | PM / 2026-12-28 13:05 |
| 读交付件/报告 mtime | `stat 虚拟团队/流转/派单-DS-DEV-723-*.md` | mtime：本件落盘时 | PM / 2026-12-28 13:05 |
| 三源一致性 | 索引 + 台账 + 本件 | 一致 | PM / 2026-12-28 13:05 |

## §零 前置状态核实确认

- 索引 #735 已派发，台账 PM-1688 已落盘，本件为派单原件。
- 无同主题在办单（#637 DS-DEV-311 已结案但其白名单实现过宽，属修复不彻底；#638 DS-DEV-312 已结案但回边写回未落地）。
- 无同号骨架卡、无同号票、无同号 outbox。

## §一 任务目标

修复 `sign --back-to` 三处与纲领不符的机制缺陷，使回边行为与 `纲领/01 §三` 回边表、`纲领/05 §三.4` 审计通道完全对齐。

### 缺陷 1：白名单过宽（表外目标被接受）

`orchestrator/v1/sign_gate.py` 第 84-86 行：

```python
# DS-DEV-311：--back-to 白名单校验
if back_to and back_to not in ('dev', 'test', 'check'):
    return 2, f"⛔ 闸门三拒：--back-to 非法值 {back_to}（仅允许 dev|test|check）——拒绝打回"
```

`纲领/01 §三` 回边表四行迁入态**全部只有 dev**：

| 触发条件 | 迁出态 | 迁入态 |
|---|---|---|
| 派单方打回 | pm-review | dev |
| 测试/质量打回 | test | dev |
| R11 FAIL | test-review | dev |
| 结案评审驳回 | test-review | dev |

当前白名单允许 `check` 和 `test`，导致 SL-376 误执行 `sign --back-to check` 成功打回（rc=0，卡片移入 check）。正确行为：表外目标（check/test）或其他迁出态应拒绝，返回约定错误码 `E001`。

### 缺陷 2：回边不落索引/流水

`orchestrator/v1/orchestrator.py` `cmd_sign` 回边分支只调 `move_task`，不调 `writeback.writeback_state`，索引状态格与流水零写入。违反 `纲领/01 §三`：「任一打回触发时，骨架同批把索引状态列写回『执行中』、在备注列写上表对应的备注必写词、追加一行流水。」

### 缺陷 3：SL 行机械迁移被拒写

`orchestrator/v1/writeback.py` 第 145-146 行入口拒写 + 第 166-167 行区块拒写：

```python
if _SL_TID.match(tid):
    raise WriteBackError(f"SL 行拒绝：策略线任务表由守门人维护，骨架不写回（{tid}）")
```

与 `纲领/05 §三.4`（2026-12-13 PM-1341 补充）相抵：「机械迁移的状态列与流水改由骨架经审计通道写入……分权口径不变（系统线归 PM、策略线归守门人）。」守门人 SL-376 只能人工补写索引行。

## §二 判据（T23-1 ~ T23-4）

### T23-1 白名单对齐回边表

- `back_to` 仅允许 `dev`。
- 迁出态仅允许 `pm-review`、`test`、`test-review`。
- 表外目标（`check`、`test`）或其他迁出态 → 拒绝，返回约定错误码 `E001`，卡片零移动。
- `reason` 必填（空 reason 拒绝）。

### T23-2 回边同批写回索引/流水

- 打回触发时，同批调 `writeback.writeback_state`：
  - 索引状态格 → `执行中`
  - 备注列 → 回边表对应必写词（按迁出态）：
    - `pm-review` → `PM打回-回到执行中`
    - `test` → `QA打回-回到执行中`
    - `test-review` → `结案评审驳回` 或 `R11 FAIL 打回`（按触发来源区分）
  - 流水尾部追加一行五列
- 幂等：重复打回不重复写流水。

### T23-3 SL 行机械迁移写回

- `writeback.writeback_state` 移除 SL 入口拒写（第 145-146 行）与区块拒写（第 166-167 行）。
- DS/SL 两线机械迁移同走审计通道；分权不变（只写状态格与流水，不重排编号、不删行）。
- 既有测试 `test_writeback.py` E6/R4/test_e15 断言 SL 拒写，须同步改写为写回断言。

### T23-4 兼容

- `close` 路径行为不变（`writeback_close` 仍只写结案）。
- 既有测试不破坏（除 T23-3 要求改写的 SL 拒写断言外）。
- 全仓 pytest 无新增 FAILED。

## §三 验收门槛

### §三-A 正向门槛

- **A**：全仓 pytest 与聚焦测试（`test_writeback`、`test_min_loop_contract`、`test_dev362_auto_issue`）无新增 FAILED，贴数字。
- **B**：表外目标拒绝——`pm-review→check`、`pm-review→test`、`test-review→check`、`test-review→test` 均 `E001` 拒绝，rc≠0，卡片零移动。
- **C**：合法打回——`pm-review→dev`、`test→dev`、`test-review→dev` 成功，索引状态格=`执行中`、备注=对应必写词、流水+1 行。
- **D**：幂等——重复打回不重复写流水。
- **E**：DS/SL 两线各验一例写回。
- **F**：Evidence Matrix 七列实值，三必答齐，`validate_evidence_matrix=(True, [])`。

### §三-B 反例门槛

1. 表外目标 `check`/`test` 必须拒绝，卡片零移动。
2. 无 `reason` 必须拒绝。
3. 重复打回不重复写流水（幂等）。
4. DS 单号行落在策略线区块仍拒绝（编号错配保护保留）。

## §四 结论分档

- **PASS**：A-F 全过，无阻断项。
- **PASS_WITH_CAVEAT**：A-F 全过，有观察项但不阻断。
- **FAIL**：任一正向门槛未过。

## §五 执行约束

- 施工基线：master `b4d3848`。
- 白名单（仅准改这 4 个文件）：
  - `orchestrator/v1/sign_gate.py`
  - `orchestrator/v1/orchestrator.py`
  - `orchestrator/v1/writeback.py`
  - `orchestrator/v1/tests/test_dev723_back_to_whitelist.py`（新建）
- 禁改：台账本体、索引本体、`data/`、`虚拟团队/纲领/`、其他检查器、他单交付件。
- 禁接生产库、联网、真实调度、Git 暂存/提交/推送。
- 测试用仓内隔离目录（`TMPDIR` 设在 `.pytest_cache/` 下），不复制生产库。

## §六 交付物与取证

落点：`虚拟团队/流转/_queue/outbox/DS-DEV-723.1/`

| 文件 | 要求 |
|---|---|
| `交付-DS-DEV-723-sign回边白名单与回边写回-开发.md` | 首行 `# 交付：DS-DEV-723 …`；三必答；`## Evidence Matrix` 字面标题 + 七列表头 |
| `patch-DS-DEV-723-sign回边白名单与回边写回-开发.patch` | 相对干净基线 b4d3848 的完整 4 文件 patch |
| `DONE_DS-DEV-723.md` | seal 自动生成，禁手工制造 |
| 证据 E1-E5 | 实数、可复验 |

Evidence Matrix 表头（字面）：

```markdown
## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
```

## §七 零越权边界

- 不碰策略线交付件、不碰他单、不改纲领、不改台账/索引本体。
- 不代替守门人判断策略线任务状态。
- 不代替 QA 做独立复核。

## §八 后续流程

交付 → PM 受理 → 粗评 → R11 独立复核（预取 DS-QA-360，#736 暂不派发）→ 结案。

## §九 依据

- `纲领/01 §三` 回边表
- `纲领/05 §三.4` 审计通道
- SL-376 移交（签字命令接受规范表外目标、SL 行机器回写被拒）
- PM-1688 立项回合
- PM 仓内隔离复现（10 例 sign --back-to 全矩阵）

## §十 Git 结案提交锁定

- 提交人：PM
- 提交范围：本单交付件 + patch + 代码 + 卡片
- 禁 `git add .` / `git add -A`；逐文件点名；走 `scripts/safe_commit.sh`

## §十一 建卡与三条验证

- 本单不建骨架卡（走票盘直投）。
- 派单后三条验证：①票盘 inbox 有票；②值班员唤醒；③开发 claim。

## §十二 回执落点

- 回执 stage 必须为 `dev`（卡片当前阶段），禁写 `done`。
- 回执路径：`虚拟团队/流转/_queue/outbox/DS-DEV-723.1/DONE_DS-DEV-723.md`
