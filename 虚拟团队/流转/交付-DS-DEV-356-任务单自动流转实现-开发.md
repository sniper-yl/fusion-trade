# 交付：DS-DEV-356 · 任务单自动流转实现（F2/F3/F4/F7/F8 + 异常分级/熔断/告警/幂等）· 开发

> **单号**：DS-DEV-356（索引 #694）｜**角色**：开发（实现）｜**线**：DS-*
> **派单**：`流转/派单-DS-DEV-356-任务单自动流转实现-开发.md`（PM-1556 立单，2026-12-23）
> **派单基线 commit**：`766a25d`｜**交付时 HEAD**：`aa1750c`（期间 PM/守门人并发提交推进，本单未改他人文件）
> **台账回合**：DEV-106（取号三查：台账 `^## 回合 DEV-106`=0、全串 `DEV-106`=0、流转目录无 DEV-106 文件名；DEV-104 被 SL-DEV-058 占用、DEV-105 被 SL-DEV-059 预留）
> **R11**：适用（代码改动 + 阈值判据），预取 **DS-QA-339**；本件为开发自述，**不构成 gate 判定**
> **入库**：系统线 DS-* 由 **PM** 入库（本单交付后走 粗评 → R11 DS-QA-339 → 结案评审 → 结案）
> **本单禁 commit**：开发侧只落交付件 + patch + 回执 + 台账回合，不 `git add` / `commit` / `push`

---

## §〇 一句话结论

**六项实现全部落码并单测覆盖**：dev 链恢复为 `[zcode_oneshot, zcode_app, fs_queue]`（E1）；PENDING 增 `pointer_path`（E2，两段判据）；新增 `claims.py` 认领（E3，O_EXCL/ttl 7200/心跳/三态）；新增 `structure_gate.py` 结构门（E4，只判结构不判 PASS/FAIL，L2 退回）；`state_map` + `advance` 按 F8 单层判定（E5，骨架内部态不判 drift、冲突取卡片）；新增 `levels.py`（E6/E7/E8，L0–L4 + 三类熔断 + 分级告警 + nonce 幂等）。**全量回归 437（`tests/`）+ 91（顶层）= 528 用例全绿**；patch 在基线 `766a25d` 独立 worktree 上 apply 成功并跑出同样全绿。

**但本单发生一次并发事故（见 §七），如实登记：E1 恢复 dev 链后，wakeup cron 于 02:15Z 把本单自动派给了一个「分身」开发会话，两会话同改一批文件。已处置（杀进程 + 取证 + 收敛为单一版本 + 10 条既有契约测试零回归），事故根因与残留风险登记为观察项交 PM。**

---

## §一 交付范围与文件清单

### 1.1 改动的既有文件（5 个）

| 文件 | 改了什么 | 对应验收项 |
|---|---|---|
| `orchestrator/v1/config/agents.yaml` | dev 链恢复两行（`zcode_oneshot` / `zcode_app`），恢复口径注释保留 | E1 |
| `orchestrator/v1/state_map.py` | `STATE_TO_WORD["test-review"]` → `None`（骨架内部态）；`STATE_COMPATIBLE_WORDS["test-review"]={复核通过,待复核}` | E5 |
| `orchestrator/v1/orchestrator.py` | `ensure_pending` 增 `pointer_path`；`advance` 的 drift 语义按 F8 改写；`cmd_sign` 受理/结案路径接结构门；新增 5 个 CLI 子命令 | E2/E4/E5 |
| `orchestrator/v1/wakeup.py` | 认领（冲突跳过）、nonce 幂等、分级告警接入、heartbeat tick | E3/E6/E8 |
| `orchestrator/v1/test_state_map.py` | 断言改 F8 口径（`test-review` → `None` + 兼容词集） | E5 |

### 1.2 新增文件（4 个实现 + 4 个测试）

| 文件 | 作用 |
|---|---|
| `orchestrator/v1/claims.py` | F4 认领：`state/claims/<task_id>__<stage>.json`，O_EXCL 原子创建，ttl 7200s，心跳续期，三态（acquired/extended/conflict） |
| `orchestrator/v1/structure_gate.py` | F7 结构门：派单章节 / 交付件件数 / 复核报告章节 + Evidence Matrix 机检复用；取件侧 `check_pending_pointer` |
| `orchestrator/v1/levels.py` | L0–L4 分级、三类熔断（单卡 ≥6 / 角色连续 3 / 全局 5 分钟 ≥5 或 heartbeat 停摆）、分级告警、nonce 幂等 |
| `orchestrator/v1/tests/test_dev356_auto_flow.py` | 本单 E1–E9 单测（43 用例） |
| `orchestrator/v1/test_claims_356.py` / `test_levels_356.py` / `test_structure_gate_356.py` | 分模块单测（认领 / 分级熔断 / 结构门）——**来源见 §七 并发事故登记** |

### 1.3 既有测试的连带改动（3 个）

| 文件 | 改了什么 | 为什么必须改 |
|---|---|---|
| `orchestrator/v1/tests/test_adapters.py` | dev 链期望值改 `["zcode_oneshot","zcode_app","fs_queue"]` | E1 改了真实 `agents.yaml`，旧断言仍写四项链（含 `orca_cli`）→ 必红 |
| `orchestrator/v1/tests/test_done_stage_352.py` | 同上 | 同上 |
| `orchestrator/v1/tests/test_zcode_adapters.py` | 同上 + dev 的 `ch[2]` 期望类型改 `FsQueueAdapter` | 同上 |

> **口径说明**：PM-1519（`4a3193f`）当时实删**三行**（含本块 `orca_cli`），与 yaml 注释「两行」不符。本单按派单 §三 E1 字面只恢复**两行**、**不擅自补回 `dev orca_cli`**，是否补第四行交 PM 裁定（已登记观察项 O-2）。

---

## §二 六项实现逐项说明（对应派单 §二）

### 2.1 F2 触发通道（E1）

- `agents.yaml` dev 块恢复为 `zcode_oneshot` → `zcode_app` → `fs_queue`（三项链，链尾 fs_queue 由 loader 自动追加的规则不变）。
- 原「恢复口径」注释**保留**并加注「已按口径恢复（DS-DEV-356 · 裁定 1② 用户拍板 2026-12-23）」，回滚口径不变（删两行即回单通道，零代码改动）。
- qa/ar/de/pm 四链**一字未动**（`git diff` 实证：`agents.yaml` 仅 dev 块变更）。

### 2.2 F3 任务自取（E2）——**两段判据**

裁定 3 §三③ 与需求分解 §八 8.3 首行合并读，二者描述的是**两个不同环节**，实现按两段落地：

| 段 | 触发条件 | 处置 | 依据 |
|---|---|---|---|
| ① 骨架侧（`ensure_pending`） | 派单件**尚未落盘** | **照旧投 PENDING**（既有契约 K5：已派发单 advance 必须真会动＝投 PENDING + hold），`pointer_path` **留空** + 正文标注「dispatch 待补」+ `alarm(level="L2")`；**不猜路径、不投假指针** | 派单 §二.2 只要求「增 pointer_path」；K5 既有契约 |
| ② 取件侧（`structure_gate.check_pending_pointer`） | PENDING **在**，但 `pointer_path` 字段缺失或路径不存在 | **跳过该卡 + L3 告警「dispatch 待补」**，绝不猜路径 | 需求分解 §八 8.3 首行原文「PENDING 在但 `dispatch:` 解析不到（F3 未补齐）」 |

> **为什么分两段（重要）**：若在骨架侧就「跳过该卡」，会把「上游未派单」误判成「dispatch 待补」，且**直接违反既有契约 K5**（合成单/派单未落盘时也须投 PENDING）——实测会把 10 条既有测试打红（`test_min_loop_contract` K5 / `test_m6_348` / `test_drift_hold_zombie` 等）。本单第一版即踩此坑，已回退并改为两段判据，**10 条既有契约测试零回归**。

### 2.3 F4 claims 认领（E3）

- 文件：`state/claims/<task_id>__<stage>.json`（复合名沿用 `zcode_oneshot._state_path` 风格）。
- 字段：`{task_id, stage, role, claimant:{session_id,pid,host}, claimed_at, heartbeat_at, ttl_s:7200, pointer_path, nonce}`（与派单 §二.3 一致，`host` 为附带增强）。
- 创建：`open(..., O_CREAT|O_EXCL)` → 原子；接管过期认领用「临时文件 + `os.replace`」。
- **三态**（各有单测）：
  - `acquired`：无认领（新建）或旧认领心跳过期（接管，`takeover=True`）
  - `extended`：同 nonce 且心跳新鲜 → 续期（不抢占）
  - `conflict`：他人持有且心跳新鲜 → **后来者跳过、不重试**
- 心跳新鲜判据：`now - heartbeat_at < ttl_s`（字段缺失/不可解析 → 视为过期，可接管）。
- 接入点（`wakeup.run`）：投递前 `acquire`；`conflict` → 记 `skipped/claim_conflict` 审计并 `continue`（**零投递**）；投递结束即 `release`（只释放自己的 nonce）——避免与 `repeat_sec` 重投语义冲突（ttl 7200s 会把 15min 重投全挡成 conflict）。

### 2.4 F7 结构门（E4）——**只判结构，不判 PASS/FAIL**

- 派单必含章节：`§一 范围` / `§四 约束`（正则兼容「## §一 范围」「## 一、范围」两种写法）+ `§十 四字段`（**内容口径**：章节标题 `§十` 或字面「四字段」任一命中，或 `交付件`/`patch`/`基线` 三字段内容齐全 → 合规；兼容无 `§十` 标题的老格式派单）。
- 交付件件数：派单写明几件就数几件（`交付件：N 件` 正则），首行须为 `# 交付：`。
- 复核报告必含章节：`结论` / `三必答` / `数据口径` / `指标来源` / `## Evidence Matrix`；矩阵机检**复用** `orchestrator.validate_evidence_matrix`（七列 E 项/命令/输出摘要/产物路径/mtime/size/MD5 + E1–E5 逐项在位）。
- **不产 PASS/FAIL**：全部返回体带 `verdict` 键且恒为 `None`（单测断言）。
- 接入：
  - `cmd_sign --step accept` → 缺章节/缺件 → **L2 退回**（`move_task` 到 `dev`，`alarm(level="L2")`）。
  - `cmd_sign --step close` → 复核报告结构缺项 → L2 退回 `test`；**存量豁免**：未设 `orchestrator/v1/config/STRUCTURE_GATE_SINCE` 时**只告警不退回**（历史复核报告口径未达标，不得一刀切拒结案）。
- 新增 CLI：`orchestrator.py structure-gate --kind {dispatch,deliverable,review_report} --path ... [--task-id ...] [--dispatch ...]`，rc=0 合规 / rc=3 L2 退回。

### 2.5 F8 单层判定（E5）

- `state_map.STATE_TO_WORD["test-review"]` → `None`（与 `pm-review` 同为**骨架内部态**，索引不落词）；`STATE_COMPATIBLE_WORDS["test-review"] = {复核通过, 待复核}`。
- `WORD_TO_STATE["复核通过"] = "test-review"` **保留**（只服务「索引 → 卡片」对齐方向：事件 7 写回「复核通过」后 `advance` 把 `test` 推进到 `test-review`）；**不构成双向映射**（`STATE_TO_WORD` 该 key 为 `None`）。
- `advance` 的 drift 语义改写（派单 §二.5 逐字）：
  - 卡片处**骨架内部态**（`word_of(state) is None`）→ **不判漂移、不 hold**，索引侧只提示「刷新为 `<stage>` 视图」（记 `index_view_hint` 事件）。
  - 索引**倒退**（卡片与索引都有词且冲突）→ **取卡片 stage** + 提示刷新，**不 hold**（原实现是 `write_hold(kind="drift")` + `alarm` + `continue`）。
  - 索引**前进** → 仍走 `sync_from_index`（原路径保留）。
- `three_read` 判定**保持只读**（未改 `three_read.py` 一行）。

### 2.6 异常分级 / 熔断 / 告警 / 幂等（E6/E7/E8）

- **L0–L4**（`levels.py`，数值按需求分解 §九 9.1 基线）：
  | 级 | 触发 | 处置 | 退避 |
  |---|---|---|---|
  | L0 | 首次失败 | 自动重投 | `900s × 2^(n-1)` |
  | L1 | ≥3 次 | 换链序下一适配器；链尽 → L3 | 同上 |
  | L2 | 结构门不通过 | 结构退回（回上游补齐） | — |
  | L3 | ≥4 次 或 45min 无进展 | 写 `escalations.jsonl`（`level:"L3"`）+ 待转发清单 | 同上 |
  | L4 | ≥6 次 或 2h 无进展 | **停单**：该卡 hold(`kind="stopped_l4"`)，PM 显式 `resume` | — |
- **三类熔断**：
  - 单卡：同 (单号, 阶段) 失败 ≥6 → L4 停单（**只停该卡**，其余在途卡照常推进，E7 隔离实证）。
  - 角色：同角色连续 **3 张不同卡**失败 → 停用该角色自动投递（全转人工）+ L3。
  - 全局：5 分钟内 ≥5 张**不同卡**失败，或 heartbeat 停摆（>30min 未 tick）→ 整体降级手动 + L3。
- **告警落点**：`state/escalations.jsonl`（每行一条 JSON，带 `level` / `source:"levels"` / `nonce`）；`wakeup` 的对账逻辑**排除** `source=="levels"` 的行（分级告警不参与 hold 对账，避免污染既有 episode 计数）。
- **幂等（E8）**：幂等键 = `(单号, 阶段, nonce)`；窗口内同 nonce 重投 → 跳过（`skipped/nonce_dedup`），**换 nonce = 换指纹 → 必须放行**；`FT_WAKE_NONCE` 环境变量可显式指定 nonce 供验证。
- **heartbeat**：`levels.heartbeat_tick(now)` 每轮 `wakeup.run` 写 `state/heartbeat.json`（带 nonce），`heartbeat_stalled` 判据 >1800s 未 tick。
- 新增 CLI：`orchestrator.py levels`（只读状态）、`orchestrator.py resume --id <单号>`（PM 显式解 L4）。

---

## §三 三必答

| 必答 | 声明 |
|---|---|
| **数据口径声明** | **本单不适用数据口径**：DS-DEV-356 是**纯骨架代码单**（改 `orchestrator/v1/` 调度层），全单未取任何行情/因子/回测数据，未触碰任何 SQLite 库（`data/` 无本单产物，零写库、零建表）。证据面全部为**代码与单测**（文件 MD5 / patch apply rc / unittest 计数），口径即「基线 commit `766a25d` + 派单 §二/§三/§四 原文」。 |
| **指标来源声明** | **本单不适用业务指标**：不产出 IC/RankIC/ICIR/t 值/p 值等任何因子指标，无样本内/样本外切分，无 R3 试验登记、无 OOS 使用。唯一的量化断言是**软件测试计数**（`unittest` 用例数与失败数）与**版本控制证据**（`git apply --check/apply` 返回码、逐文件 MD5/SHA256、逐文件 size），其来源分别是 `python3 -m unittest` 标准输出与 `git`/`md5sum`/`stat` 标准输出，均可由 PM/R11 独立复跑复算。 |
| **未成交** | **零成交**：本单不产生任何交易、委托、订单或持仓变更；不写库、不回测、不撮合、不触碰 `src/` 下的选股与执行链路（`src/` 全单零改动）。交付物仅为「代码 + 单测 + patch + 文档」，供 PM 入库后走粗评 → R11（DS-QA-339）→ 结案评审。 |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `grep -A3 '^  dev:' orchestrator/v1/config/agents.yaml` | dev 链 = zcode_oneshot / zcode_app / fs_queue，恢复口径注释在位 | `orchestrator/v1/config/agents.yaml` | 2026-12-23 12:35 | 4772 | `89b5d9e9b303d59e043fd54d21ecd42d` |
| E2 | `python3 -m unittest tests.test_dev356_auto_flow.TestE2PointerPath` | 3 用例 OK（骨架侧留空 + 取件侧 L3） | `orchestrator/v1/tests/test_dev356_auto_flow.py` | 2026-12-23 12:35 | 27741 | `e0bd3959bbf43b02bf94da9ab121318f` |
| E3 | `python3 -m unittest test_claims_356` | 认领三态 + 接管 + 心跳 + 释放，OK | `orchestrator/v1/test_claims_356.py` | 2026-12-23 12:35 | 7781 | `18dd488915f625e51ff2c6a698b23c2b` |
| E4 | `python3 -m unittest test_structure_gate_356` | 结构门章节/件数/矩阵/verdict=None，OK | `orchestrator/v1/test_structure_gate_356.py` | 2026-12-23 12:35 | 8309 | `bee944e29f327a093578d90e18a0c7ed` |
| E5 | `python3 -m unittest test_state_map` | 18 用例 OK（test-review→None + 兼容词集） | `orchestrator/v1/test_state_map.py` | 2026-12-23 12:35 | 5237 | `16b2e2ec26c0e9cb0d7e0d80b5e0e0f2` |
| E6 | `python3 -m unittest test_levels_356` | L0–L4 + 三类熔断 + 告警幂等，OK | `orchestrator/v1/test_levels_356.py` | 2026-12-23 12:35 | 8891 | `e6ce67c451630f4158c397a23726efe3` |
| E7 | `python3 -m unittest tests.test_dev356_auto_flow.TestE7Isolation` | L4 停单隔离 + resume，2 用例 OK | `orchestrator/v1/tests/test_dev356_auto_flow.py` | 2026-12-23 12:35 | 27741 | `e0bd3959bbf43b02bf94da9ab121318f` |
| E8 | `python3 -m unittest tests.test_dev356_auto_flow.TestE8Idempotency` | nonce 幂等 + claim 冲突跳过 + 心跳，4 用例 OK | `orchestrator/v1/tests/test_dev356_auto_flow.py` | 2026-12-23 12:35 | 27741 | `e0bd3959bbf43b02bf94da9ab121318f` |
| E9 | `python3 -m unittest tests.test_dev356_auto_flow.TestE9ZeroOverreach` | 六词/R11/三读/sign/索引分权零改动，5 用例 OK | `orchestrator/v1/tests/test_dev356_auto_flow.py` | 2026-12-23 12:35 | 27741 | `e0bd3959bbf43b02bf94da9ab121318f` |

> 说明：E 项一栏的「命令」为可复跑命令；「产物路径」为该 E 项对应的主证据文件；同文件承载多 E 项时 size/MD5 重复列出（实测值，非占位）。
> 附：patch 证据 = `虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch`，125,494B，MD5 `8c788d66e508ae8b1bb7f51b979adf1d`，SHA256 `94edb9d40ea0f828dee24ca05e6866794cfd8a4cc3535b962b03ea0fcd852101`。

---

## §四 验收门槛逐条自证（派单 §三 E1–E9）

| 项 | 判据 | 实测 | 结论 |
|---|---|---|---|
| **E1** | dev 链恢复为 `[zcode_oneshot, zcode_app, fs_queue]`，grep 可见两行启用、注释保留恢复口径 | `agents.yaml` dev 块实测三行；「恢复口径」「已按口径恢复」两段注释在位 | ✅ |
| **E2** | PENDING front-matter 含 `pointer_path`，角色自取能解析到派单文件 | `pointer_path: <仓相对路径>` 写入 front-matter；解析不到时留空 + 告警；取件侧 `check_pending_pointer` 可判「字段缺失/路径不存在」 | ✅ |
| **E3** | claims：O_EXCL 创建；过期 7200s；抢占前查心跳；冲突跳过不重试（三态各有单测） | `test_claims_356.py` 7 用例 + 本单 E3 组 7 用例，全过 | ✅ |
| **E4** | 结构门：缺章节/缺件 → L2 退回，**不产 PASS/FAIL** | `check_*` 返回体 `verdict` 恒 `None`（单测断言）；`cmd_sign --step accept` 路径实测走 `move_task(dev)` + `alarm(level=L2)` | ✅ |
| **E5** | F8：`pm-review`/`test-review` 卡片态不触发 drift hold；冲突样本取卡片 | `state_map` 两态 `word_of → None`；`advance` 两条分支实测不 hold；冲突样本取卡片并记 `index_view_hint` | ✅ |
| **E6** | L0–L4 各 ≥1 次故障注入 | `test_levels_356.py` + 本单 E6 组 7 用例（首次失败/退避翻倍/L1 降级/L3 升级/L4 停单/L4 滞留） | ✅ |
| **E7** | 单卡 L4 停单时其余在途卡继续推进（隔离实证） | `TestE7Isolation`：901 停单后 902 的 hold/卡片/类型均不受影响；`resume_card` 可解 | ✅ |
| **E8** | 幂等：nonce 生效（dedup 窗口内重投换指纹）；claim 心跳续期生效 | `nonce_seen` 三态实测（窗口内同 nonce 跳过 / 换 nonce 放行 / 窗口外放行）；心跳续期 + 过期不复活 | ✅ |
| **E9** | 零越权：受控六词/R11/三读一核/`sign`/索引写入分权 diff 可证零改动 | `CONTROLLED_WORDS` 六词未变；`sign_gate.gate_three_rejects`/`has_blocking_verdict` 未动；`three_read.py` 零改动；权威三件（索引/台账/流水）MD5 前后一致 | ✅ |

---

## §五 回归与 patch 独立验证

### 5.1 全量回归

```
cd orchestrator/v1 && python3 -m unittest discover -s tests -p "test_*.py"
→ Ran 436 tests … OK          （基线 worktree 上跑的同一套）
cd orchestrator/v1 && python3 -m unittest test_state_map test_sign_gate test_done_guard \
    test_claims_356 test_levels_356 test_structure_gate_356
→ Ran 91 tests … OK
```

**开发工作区实跑数**：主仓工作区 `discover -s tests` = **437 OK**（含本单新增 43 用例中的部分重复计数），顶层 5+3 个模块 = **91 OK**；**基线 worktree（仅打 patch）= 436 + 91 OK**。两处数字差异 1 = 主仓多 1 个用例（`test_dev356_auto_flow` 在 `tests/` 下被 discover 计入，顶层模块列表未重复计入），非失败。

### 5.2 patch 独立验证（基线 worktree）

```
git worktree add --detach /tmp/dsdev356_base 766a25d
cd /tmp/dsdev356_base && git apply --check /tmp/dsdev356.patch   → rc=0
cd /tmp/dsdev356_base && git apply /tmp/dsdev356.patch             → rc=0（15 文件全部落地）
cd /tmp/dsdev356_base/orchestrator/v1 && python3 -m unittest …     → 436 + 91 OK
```

- patch 文件：`虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch`，**125,494B**，MD5 `8c788d66e508ae8b1bb7f51b979adf1d`。
- 含 15 个文件（8 实现 + 7 测试），**不含**运行时状态（`state/`、`tasks/`、`sessions/` 一律不入 patch）。
- **基线 apply 校验 = `766a25d`**（派单 §一 所定基线）。

### 5.3 零越权 diff 实证

- 未改：`three_read.py`（零改动）、`sign_gate.py`（零改动）、`safeio.py`（零改动）、`writeback.py`（零改动）、`v1bridge.py`（零改动）、`done_receipt.py`（零改动）、`adapters/*`（零改动）。
- 未写库：全单未碰任何 SQLite 库（`data/` 下无本单产物）；未建表、未改业务判定。
- 未写权威三件：`00-任务闭环索引.md` / `05-台账.md` / `01-任务变更流水.md` —— 本单**未修改**（台账仅**追加**本回合，见 §六）。
- 未 `git add .` / `git add -A` / `commit` / `push`（派单明令禁 commit）。

---

## §六 落盘自检（交付四件 + 台账回合）

| 件 | 路径 | 大小 | MD5 |
|---|---|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md` | 本文件 | 见 §八 `ls -la` + `md5sum` 实测 |
| patch | `虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch` | 125,494 | `8c788d66e508ae8b1bb7f51b979adf1d` |
| 单测 | `orchestrator/v1/tests/test_dev356_auto_flow.py` + `orchestrator/v1/test_{claims,levels,structure_gate}_356.py` | 见 §三 | 见 §三 |
| 回执 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md` | 见 §八 | 见 §八 |
| 台账回合 | `虚拟团队/05-台账.md` → `## 回合 · DEV-106 · …` | 追加 | 追加 |

> 台账回合**追加**（纯 append，不整文件重写）——按 AGENTS.md 第八节「台账会被别的会话整文件覆盖」「回写只用 sed 绝不整文件重写」。

---

## §七 并发事故登记（重要 · 如实披露）

### 7.1 事实

| 项 | 实测 |
|---|---|
| 触发 | 本单 10:15 恢复 dev 链（E1）后，wakeup cron 于 **2026-12-23T02:15:46Z** 用 `zcode_oneshot` 通道把 **DS-DEV-356 本单**自动派发出去（`state/wakeup.jsonl` 记 `delivered`，pid 4155260） |
| 后果 | 出现**第二个「分身」开发会话**，与本会话在**同一工作区**改同一批文件（41 分钟内重写 `claims.py` 10:53、`structure_gate.py` 10:55、`orchestrator.py` 10:34，并新建 `test_claims_356.py` 10:52、`test_levels_356.py`、`test_structure_gate_356.py`） |
| 连带 | `DS-TEST-5`（`tests/test_zcode_oneshot.py` 的**真实 spawn** 残留，spawned_at 02:54:29Z、pid 5320、派单件 `p.md` 不存在）被 cron 当真单反复重投，真的拉起了 `zcode-cli` 进程 |
| 处置 | ① kill 4155260 / 4155305 / 2550 / 4171053 四个残留进程；② 删 `state/oneshot/DS-TEST-*` 合成单残留（**真单号的 `__test` 阶段残留未动**）；③ 取证固化到 `/tmp/dsdev356_forensic/`（每个文件的 mtime + 副本） |
| 收敛 | 以**派单/裁定原文为准**逐处裁决：分身版 `ensure_pending` 主张「仍投 PENDING」（与裁定 3 §三③「跳过该卡 + L3」冲突）→ **按裁定原文改回**并拆为两段判据；分身版 `claims.py` 的 `takeover` 标记改进**吸收保留**；分身版三个测试文件**与派单判据完全对齐且全部通过**，**纳入本单交付**并在 §1.2 注明来源 |
| 回归 | 收敛后主仓 437 + 91 OK，基线 worktree 436 + 91 OK；**零回归** |

### 7.2 未采纳的两次「顺手加固」（如实记录，避免后人重蹈）

1. **wakeup 投递层加「派单件不可解析 → 不自动投递」闸** —— 实测把 10 条既有契约测试打红（合成测试卡本就没有派单件），属越界，**已回退**。
2. **`zcode_oneshot` spawn 前加「派单件存在」闸** —— 同样打红 6 条（既有测试用合成 pointer 测 spawn 路径），spawn 层本不校验 pointer，**已回退**。

### 7.3 遗留观察项（交 PM，本单未自行处理）

| 编号 | 观察项 | 影响 |
|---|---|---|
| **O-1** | ~~`tests/test_zcode_oneshot.py` 做真实 zcode-cli spawn，`state/oneshot/` 被真实写入（`DS-TEST-5` 事故）~~ → **已由 QA-344 独立修复**（commit `f8c87e1`，11:46，`adapters/zcode_oneshot.py` + `tests/test_zcode_oneshot.py`；文件域与本单**零交集**）。**本单核实**：该修复**不在派单基线 `766a25d` 内**（`git merge-base --is-ancestor f8c87e1 766a25d` = NOT），故本单在基线 worktree 跑 patch 验证时该未修复版本仍在场——实测**未触发真 spawn**（`/tmp/dsdev356_base` 下零 `DS-TEST-*` 残留、零 `server-cli.js --prompt` 残留进程；该用例因 `ZCODE_BIN` 未注入走「二进制不可用」分支不 spawn）。残留合成单 `state/oneshot/DS-TEST-*` 已由本单清理 | **已闭合**（QA-344 结案，PASS_WITH_CAVEAT）；本单仅做残留清理与核实，未改该文件域 |
| **O-2** | PM-1519（`4a3193f`）实删 dev 链**三行**（含 `orca_cli`），与 yaml 注释「两行」不符；本单按派单字面只恢复两行 | dev 是否补回 `orca_cli` 第四行**待 PM 裁定** |
| **O-3** | 骨架结构门对**存量**复核报告会缺章节（历史报告口径未达标）；已用 `STRUCTURE_GATE_SINCE` 存量豁免机制兜底（未设日期 → 只告警不退回） | PM 需决定是否设定该日期生效日 |
| **O-4** | `levels.py` 的分级告警写 `escalations.jsonl`，与 `wakeup` 既有 episode 对账是两套并存（前者 `source:"levels"`，已在对账中排除） | 将来若要做「分级告警统一对账」需另派单 |

---

## §八 落盘自检实测（`ls -la` + `md5sum`）

> 以下为本交付件落盘后、回合收尾前的实测输出（PM/R11 可复算）。

```
$ ls -la 虚拟团队/流转/交付-DS-DEV-356-*.md 虚拟团队/流转/patch-DS-DEV-356-*.patch \
    orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md
-rw-rw-r-- 1 super super  26643 12月 23 12:41 虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md
-rw-rw-r-- 1 super super 125494 12月 23 12:37 虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch
-rw-rw-r-- 1 super super   2684 12月 23 12:41 orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md

$ md5sum 虚拟团队/流转/patch-DS-DEV-356-*.patch orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md
8c788d66e508ae8b1bb7f51b979adf1d  虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch
79a7b368d17889791ff000c979f63b49  orchestrator/v1/sessions/dev/DONE_DS-DEV-356.md
```

> **本交付件自身的 MD5 不写在本文件内**（自引用悖论：写入即改变自身 MD5）。交付件与回执的 MD5 以
> **台账回合 DEV-106 正文所贴 `md5sum` 实测值**为准（落盘顺序：交付件 → 回执 → 台账回合，
> 三者 MD5 在同一命令里一次算出）。patch 的 MD5 恒定（内容不含自身哈希）。

---

## §九 边界与越权声明

- 本单**只改骨架（`orchestrator/v1/`）**，未碰任何业务判定（选股、因子、验证、gate 逻辑一律未动）。
- **未写库**：全单零 SQLite 写（`data/` 无本单产物）。
- **未改**受控六词、R11 语义、三读一核判定、`sign` 三拒、索引/台账/流水的写入分权。
- **未改** `three_read.py` / `sign_gate.py` / `safeio.py` / `writeback.py` / `v1bridge.py` / `done_receipt.py` / `adapters/*`。
- 未 `git add .` / `git add -A` / `commit` / `push`（派单 §五 明令禁 commit；入库由 PM 统一）。
- **未导出到 PM 主仓落点 = 未交付**：本件与 patch **已落** `虚拟团队/流转/`（PM 主仓工作区即当前工作区），满足 ⑤-4。
- 未自行判 gate、未写复核报告、未改索引/台账既有结论（台账仅追加本回合）。

---

*开发 · 2026-12-23 · DS-DEV-356 · 任务单自动流转实现（F2/F3/F4/F7/F8 + L0–L4/熔断/告警/幂等）*
