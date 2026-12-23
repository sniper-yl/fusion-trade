# 派单：DS-DEV-356 · 任务单自动流转实现（F2/F3/F4/F7/F8 + 异常分级/熔断/告警/幂等）

> **单号**：DS-DEV-356｜**索引**：#694｜**立单回合**：PM-1556
> **派发角色**：PM｜**承接角色**：开发（实现）
> **任务性质**：**代码单**（改骨架，不动业务判定）｜**优先级**：P2｜**立单时间**：2026-12-23
> **设计基线**：DS-AR-075 裁定件（`流转/裁定-DS-AR-075-任务单自动流转-架构.md`，26,922B）+ QA-338 落点补正 + `流转/需求分解-任务单自动流转-PM.md` §八/§九
> **上游**：DS-AR-075 已结案（#691，PM-1555）；DS-AR-076 正在补正裁定件落点（**#693**，本单**不等它**——落点以本派单 §四 补正表为准）

---

## §零 前置状态核实

| 核查项 | 结果 |
|---|---|
| 索引 #694 | 空位（#693 为 DS-AR-076，本单 #694） |
| 同主题在办单 | 无（自动流转实现无在途单） |
| 派单前检查 | 见 PM-1556 台账回合 |
| 基线 commit | `766a25d`（工作区 `/home/super/workbuddy/fusion-trade`） |
| R11 适用 | **是**（有代码改动 + 阈值判据），复核单 DS-QA-339 预取 |

## §一 任务目标

把「8 环节里唯一靠人的那一步（触发下游开工）」自动化，并补齐 §八 异常处置矩阵的 L0–L4 分级、三类熔断、告警落点。**不改受控六词、不改 R11 语义、不改索引状态列写入分权、不判 gate、不写库。**

## §二 范围（白名单 · 6 个实现项）

### 1. F2 触发通道（`agents.yaml` 链序 + 降级）

- qa/ar/de 链序确认：`zcode_oneshot` 首（spawn `--prompt` 一次性会话）→ `zcode_app`（常驻）→ `orca_cli` → `fs_queue`（链尾自动追加）。**本单不改这三条链的顺序**（现状即裁定 1 结论）。
- **裁定 1②（用户拍板「恢复」）**：dev 链恢复自动通道——把 `agents.yaml:32-33` 注释掉的 `zcode_oneshot` / `zcode_app` 两行恢复启用，保留 `fs_queue` 作链尾兜底。恢复后 dev 链 = `[zcode_oneshot, zcode_app, fs_queue]`。
- 通道失败 → L1 降级下一适配器（`wakeup.deliver_chain` 现有循环已支持，确认链尾兜底生效）。

### 2. F3 任务自取（`ensure_pending` 补 `pointer_path`）

- `orchestrator/v1/orchestrator.py` `ensure_pending`（现 :222）：在 PENDING front-matter 增 **`pointer_path:`**（派单文件相对路径），供角色自取时直接读派单。
- 取值：`<role>/<task_id>.md`（dispatch pointer 约定，与 `zcode_cli.pointer_message` 一致）。
- 解析不到 → **跳过该卡 + 告警「dispatch 待补」**，不猜路径。

### 3. F4 claims 认领（新增，`state/claims/`）

- 文件：`state/claims/<task_id>__<stage>.json`（`O_EXCL` 原子创建；沿用 `zcode_oneshot._state_path` 复合名风格）。
- 字段：`{task_id, stage, role, claimant:{session_id,pid}, claimed_at, heartbeat_at, ttl_s:7200, pointer_path, nonce}`。
- 过期 7200s（对齐 `MAX_RUNTIME`）；**抢占前查心跳**（`heartbeat_at` 新鲜则延长不抢，防双写）；冲突 → 后来者跳过不重试。

### 4. F7 结构门（只判结构，不判 PASS/FAIL）

- 判：派单必含章节（§一 范围 / §四 约束 / §十 四字段）；交付件件数（派单写明几件就数几件）；复核报告必含章节（结论 / 三必答 / 数据口径 / 指标来源 / Evidence Matrix / 未成交）。
- Evidence Matrix 机检复用 `sign_gate.validate_evidence_matrix`（七列 E1–E5）。
- 不合格 → **L2 退回**（`sign --back-to` 同语义），**不得产出 PASS/FAIL**。

### 5. F8 单层判定（按已入文的 `纲领/01 §二`）

- `state_map.STATE_TO_WORD` 的 `pm-review`/`test-review` → `None` = **骨架内部态**，**不得**因「卡片进了索引没有词的态」判 drift。
- drift 只在「卡片与索引**都有词且冲突**」时触发，此时**取卡片 stage**，索引侧只提示「刷新为 `<stage>` 视图」，**不 hold**。
- `orchestrator.py` `advance` 的 drift 语义按此调整（`three_read` 判定保持只读）。

### 6. 异常分级 / 熔断 / 告警 / 幂等（§九）

- **L0** 重投：退避 `900s × 2^n`，最多 3 次（`max_wakes=3`）。
- **L1** 降级：链序下一适配器，链尽 → L3。
- **L2** 结构退回：结构门/证据格式门。
- **L3** 告警：写 `state/escalations.jsonl`（字段：`ts, level, task_id, stage, kind, detail, action`）+ 待转发清单。
- **L4** 停单：同 `(task_id, stage)` 累计 ≥6 次失败 或 单卡故障 >2h → 写 hold（`state/hold/`），**其余在途卡继续**（隔离）。
- **熔断**：单卡（≥6 次）/ 角色（同角色连续 3 张卡在执行环节失败 → 停该角色自动投递）/ 全局（5 分钟内 ≥5 张失败或 heartbeat 停摆 → 自流转整体降级手动）；熔断期间在途卡继续，只停新唤醒；恢复 = PM 显式 resume。
- **幂等**：投递 content 带 `nonce`（dedup 窗口内重投必换指纹）；claim 心跳续期（长任务每 600s）；过期/超时用**单调时钟**，mtime 只作辅证。

## §三 验收门槛

- [ ] **E1** `agents.yaml` dev 链恢复为 `[zcode_oneshot, zcode_app, fs_queue]`（`grep` 可见两行启用、注释保留恢复口径）。
- [ ] **E2** PENDING front-matter 含 `pointer_path`，且角色自取能解析到派单文件。
- [ ] **E3** claims：`O_EXCL` 创建；过期 7200s；抢占前查心跳；冲突跳过不重试（三态各有单测）。
- [ ] **E4** 结构门：缺章节/缺件 → L2 退回，**不产 PASS/FAIL**（注入缺章节报告验证）。
- [ ] **E5** F8：`pm-review`/`test-review` 卡片态不触发 drift hold；冲突样本取卡片。
- [ ] **E6** L0–L4 各 ≥1 次故障注入实证（含「注入后系统停住而不是静默吞掉」）；三类熔断各 1 次触发 + 恢复实证。
- [ ] **E7** 单卡 L4 停单时其余在途卡继续推进（隔离实证）。
- [ ] **E8** 幂等：nonce 生效（dedup 窗口内重投换指纹）；claim 心跳续期生效。
- [ ] **E9** 零越权：受控六词/R11/三读一核/`sign`/索引写入分权 diff 可证零改动。

## §四 落点补正表（**以本表为准，不照裁定件旧行号**）

| 裁定件旧引用 | 正确落点（HEAD `766a25d` 实测） |
|---|---|
| `fs_queue.py:31-44` `_atomic_write` | `writeback.py:79`（`fs_queue.py` 无此函数、无 `O_EXCL`） |
| `done_receipt.py:52` `_candidates` | `candidate_dirs`(`:85`) / `iter_done_files`(`:94`) |
| `agents.yaml:51/52-54/54` 阈值 | `:65` `repeat_sec` / `:67` `max_wakes` / `:68` `upgrade_after_min` |
| `zcode_oneshot.py:67-69` | `:75-80`（`_oneshot_dir`/`_state_path`）；`:50` → `:9-13`/`:232` |
| 裁定 6③ 引「§九9.1 L2 定义」 | §九 L2 = **结构退回**；裁定 6 的 L2（hold+alarm）语义差异见裁定件 §十三（DS-AR-076 补正） |
| 裁定 4③(b)「≥2 次即 L3」 | 与需求分解 §八8.4 矛盾，取舍见裁定件 §十三 |

> **注意**：DS-AR-076 补正期间，本表即为 DS-DEV-356 的权威落点。

## §五 约束

- **禁**改受控六词、R11 语义、`sign` 闸门语义、索引状态列写入分权；
- **禁**写库、建表、改业务判定逻辑（因子/选股/回测一律不碰）；
- **禁** `git add .`/`-A`；提交用 `git add -u` + 未跟踪逐个点名；
- **禁**在 PM 主仓工作区 `npm run build`；
- 交付须含：代码 patch + 新文件 + 单测 + 自跑记录（命令与输出）。

## §六 产出

- 代码：`orchestrator/v1/`（`orchestrator.py`/`wakeup.py`/`state_map.py`/`done_receipt.py`/`adapters/`/`config/agents.yaml` 按 §二 落点）
- 单测：`orchestrator/v1/test_*.py`（claims/结构门/单层判定/熔断/幂等）
- 交付件：`虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md`（含 §三 E1–E9 逐条证据）
- patch：`虚拟团队/流转/patch-DS-DEV-356-*.patch` + MD5（按非 PM worktree 交付交接硬规则同批导出）
- 回执：`orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md`

## §七 输入材料（按序读）

1. `流转/需求分解-任务单自动流转-PM.md`（§二 F1–F8 / §三 S1–S7 / §八 矩阵 / §九 分级熔断）
2. `流转/裁定-DS-AR-075-任务单自动流转-架构.md`（9 项裁定；落点以 §四 补正表为准）
3. `流转/复核报告-DS-QA-338-…-测试质量.md`（C3/C4 证据）
4. `纲领/01-状态与流程定义.md §二`（**已入文的单层判定**）
5. 现码：`orchestrator/v1/{orchestrator,wakeup,state_map,done_receipt,writeback}.py`、`adapters/zcode_oneshot.py`、`config/agents.yaml`

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md` |
| patch | `虚拟团队/流转/patch-DS-DEV-356-*.patch`（+ MD5） |
| 基线 commit | `766a25d` |
| 入库 | 系统线 DS-\* 由 **PM** 入库（本单交付后 PM 走粗评 → R11 DS-QA-339 → 结案评审 → 结案） |

*PM · 2026-12-23 · PM-1556 · 派单（代码单 · 6 实现项 · E1–E9 · R11 预取 DS-QA-339）*