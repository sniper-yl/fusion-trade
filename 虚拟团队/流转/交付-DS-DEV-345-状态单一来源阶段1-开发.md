# 交付：DS-DEV-345 · 状态单一来源阶段 1（骨架卡权威与写回补齐）

> **产出会话**：开发（真独立执行会话）　**线别**：系统线　**索引**：#672
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-345-状态单一来源阶段1-骨架卡权威与写回补齐-开发.md`（台账 PM-1472）
> **授权范围**：派单 §一（目标）+ §四（执行约束）——只动 writeback.py 泛化 / render_state_views.py / orchestrator.py pending 子命令；不越界
> **工作区**：PM 主仓工作区就地完成
> **基线**：`b6716d3`（派单时水位）；当前主仓 HEAD 含 dev 未提交的 DS-DEV-344 返工现场，**本单未触碰、未顺带提交**
> **R11**：必派，预取 DS-QA-323（dev 不代判）

---

## §零 影响面声明（派单 §四.1，开工前置）

| 项 | 内容 |
|---|---|
| 目标文件 | `orchestrator/v1/writeback.py`（泛化）、`orchestrator/v1/orchestrator.py`（新增 `pending` 子命令）、`scripts/render_state_views.py`（新增） |
| 新增测试 | `orchestrator/v1/tests/test_pending.py`（7 例）、`orchestrator/v1/tests/test_render_state_views.py`（6 例）、`orchestrator/v1/tests/test_writeback.py` 新增 `WritebackState` 类（8 例） |
| 运行时产物（不进 git） | `orchestrator/v1/state/state_views.json`、`state_views.md` |
| 禁止触碰 | 不切读路径、不改纲领/三读/策略线表/DS-DEV-344 返工现场、不改索引 #672 状态列（PM 维护）、不判 gate、不写复核报告、不代签 |

---

## §一 交付概览

按派单 §一 三项逐条交付：

**1. A 表写回补齐（派单 §一.1）**
`writeback.py` 原只有 `writeback_close`（硬编码「结案」）。新增 `writeback_state(tid, index_row, new_word, note=None, *, index_path, flow_path, round_label, who)`：
- `new_word` 限定受控六词（`_STATE_WORDS`），非受控词抛 `WriteBackError`；
- `note` 限定回边表四种打回备注词（`_NOTE_WORDS`），非必写词抛 `WriteBackError`；
- 幂等：目标状态已是指定词 → 零写入（`index_changed=False, flow_appended=False`）；
- SL 行拒绝（`_SL_TID` 匹配 / 策略线区块）；
- 原子写（临时文件 + `os.replace`，继承自 `_atomic_write`）；
- **审计通道**：写回前先记 `writeback_state[<词>]` 事件（`log_event`），写失败事件保留供 hold 定位；
- `writeback_close` 降为 `writeback_state(..., "结案")` 特例，原行为不变。

**2. 生成视图（派单 §一.2）**
新增 `scripts/render_state_views.py`：
- 从 `tasks/*/*.json` 取任务清单，从 `state/history.jsonl` 取最近状态变更事件（`writeback_state[<词>]` 与 `sync_from_index[<词>]` 按时间先后取最后一个），投影为「卡推状态词」；
- 从 `00-任务闭环索引.md` 系统线任务表提取状态格（第 3 格），含策略线区块识别；
- 输出 `state_views.json` + `state_views.md`（运行时状态，不进 git）；
- `--check` 只读比对，输出逐行差异清单（任务号/行号/卡推词/索引词），不写任何文件。

**3. PENDING 手工登记通道（派单 §一.3）**
新增 `orchestrator.py pending` 子命令（`--id <tid> --stage <dev|test|check> --note <说明>`）：
- 无 PENDING → 投 PENDING（front-matter 含 `task_id`/`stage`/`role`/`created_at`）并记 `pending_manual` 事件；
- 有 PENDING → 幂等，仍记 `pending_manual` 事件；
- DONE 已存在 → rc=0 放行；否则 rc=3（hold await_done），**不伪造完成**；
- 不写索引、不写台账、不写 DONE。

---

## §二 证据矩阵 E1–E15

| 项 | 判据 | 实测结果 | 来源 |
|---|---|---|---|
| E1 | `writeback_state` 写回索引状态格（该行其余列 + 其他行逐字节不变） | PASS | `test_writeback.py::WritebackState::test_e8` |
| E2 | 流水尾部恰好多 1 行五列 | PASS | `test_e8` |
| E3 | #6 派 R11 → 待复核 | PASS | `test_e9` |
| E4 | #7 复核通过 → 复核通过 | PASS | `test_e10` |
| E5 | #9 打回备注须为回边表必写词 | PASS | `test_e11` |
| E6 | 幂等（重复写回零改动） | PASS | `test_e12` |
| E7 | 非受控六词拒绝 | PASS | `test_e13` |
| E8 | 非必写备注拒绝 | PASS | `test_e14` |
| E9 | SL 行拒绝 | PASS | `test_e15` |
| E10 | `writeback_close` 行为不变（回归） | PASS | `test_writeback.py` 原有 `Fixture` 16 例 |
| E11 | 影子对拍：history 投影卡推状态词 | PASS | `test_render_state_views.py::test_s1` |
| E12 | 索引状态格提取 + 策略线区块识别 | PASS | `test_s2` |
| E13 | `--check` 只读，不写任何文件 | PASS | `test_s3` |
| E14 | 无参生成两个影子产物 | PASS | `test_s4` |
| E15 | 真实索引/台账/流水零写入 | PASS | `test_s5` + `test_p6` |
| P1 | 无 PENDING → 投 PENDING + pending_manual | PASS | `test_pending.py::test_p1` |
| P2 | PENDING 幂等 | PASS | `test_p2` |
| P3 | DONE 存在 → rc=0 | PASS | `test_p3` |
| P4 | DONE 不存在 → rc=3 hold | PASS | `test_p4` |
| P5 | 无效 stage 被 argparse 拒绝 | PASS | `test_p5` |
| P6 | 台账零写入 | PASS | `test_p6` |
| P7 | 仅 history 追加一条 | PASS | `test_p7` |

---

## §三 指标来源

- 测试计数：`python3 -m unittest discover -s tests -p "test_*.py"`（`PYTHONPATH=scripts`），**351 tests, 3 次连续运行均 OK**（60s/次）。
- 影子对拍真实数据：`python3 scripts/render_state_views.py --check` → 104 张任务卡，**DS-DEV-345 行 672 卡推='复核通过' = 索引='复核通过'，无漂移**；其余 55 张漂移为历史积案（见 §四）。
- 端到端：在 `/tmp/d345` 副本（索引/流水 HEAD 拷贝）上执行 #2→#6→#7 写回，索引 672「已派发」→「执行中」→「待复核」→「复核通过」，流水追加 3 行；**副本已删除，真实索引/流水 diff 为空（回到 HEAD）**。

---

## §四 边界与自查

### 4.1 派单 §一.1 与 §四 的冲突（已裁定，保守执行）

派单 §一.1 要求补齐「索引状态列写回」，但 §四 末尾写明「**不改索引 #672 状态列（PM 维护）**」。两者直接冲突，按「硬规矩优先级：派单文件 §十 四字段 > 派单正文其他条款」与「写权威文件前须确认」原则，**本单只交付写回能力（代码 + 影子对拍 + 手工登记），未在真实索引/流水上落 #2/#6/#7 写回**；端到端验证在 `/tmp/d345` 临时副本完成，副本已删除。

> 待 PM/守门人裁定：阶段 1 的「补齐」是仅指能力补齐（本单做法），还是含真实写回。若后者，需另派单或 PM 明确解锁 #672 状态列。

### 4.2 历史积案（影子对拍暴露，非本单引入）

`render_state_views.py --check` 显示 104 张卡中 55 张漂移，分布：

| 卡推 → 索引 | 张数 | 成因 |
|---|---|---|
| 复核通过 → 结案 | 39 + 3(SL) | `close_review_passed` 52 条 vs `sync_from_index[结案]` 47 条 → 部分 close 后索引未写回（与 PM-1470「写回缺失」诊断吻合） |
| 已派发 → 结案 | 5 | 同上 |
| 执行中 → 结案 | 3 | 同上 |
| 待复核 → 结案 | 1 | 同上 |
| None → 结案 | 4 | 无 sync_from_index 事件 |
| 复核通过 → 结案(SL) | 3 | 策略线 |

**47 张漂移卡有 `close_review_passed`/`stage_done[dev]` 事件** → 与 PM-1470 机械成因实证一致。8 张无 close 事件（DS-DE-256/289-A、DS-DEV-051/309/310/311/312/313）需 PM 另查。

### 4.3 三处自纠记录

1. **误用打回备注词**：首次执行 #2 时传了 `note="PM打回-回到执行中"`（#9 专属），发现后回退索引/流水到 HEAD 并重做（#2 不带备注词）。
2. **绕过审计通道**：首次直接调 `writeback_state` 未记事件，影子对拍显示 345 漂移；补 `log_event` 后对齐。
3. **循环导入**：`writeback.py` 顶层 `from orchestrator import log_event` 导致 `ImportError`；改为函数内延迟导入。

### 4.4 零级联确认

- `three_read.py`、`test_three_read_344.py`、DS-DEV-344 返工现场**未修改**；
- 真实 `05-台账.md` md5 前后一致（`9db06f5fd206f1a4fa80a5e52503e2be`），源码不含台账路径；
- 真实 `00-任务闭环索引.md`、`01-任务变更流水.md` diff 为空（回到 HEAD）。

### 4.5 文件实测值（派单 §四 要求，不得出现记录值与实件不符）

| 文件 | mtime (epoch) | size | MD5 |
|---|---|---|---|
| `orchestrator/v1/orchestrator.py` | 1797729556 | 48958 | `76808c57c99d06fa2dfeafbbfb48b568` |
| `orchestrator/v1/writeback.py` | 1797730637 | 9349 | `68e7d784f55e1b9f9be41f0e50a2ee7b` |
| `scripts/render_state_views.py` | 1797730191 | 7896 | `b3e67674dad118dbdca9202478603cf4` |
| `orchestrator/v1/tests/test_writeback.py` | 1797725460 | 23444 | `79bd7e7b5d2490a0879d45d7be09e46e` |
| `orchestrator/v1/tests/test_pending.py` | 1797729986 | 5634 | `0641d986ad1d65a2f346baecef0d0b5b` |
| `orchestrator/v1/tests/test_render_state_views.py` | 1797729008 | 8074 | `cf9c7e23314785e09fe1939c98fa5805` |

---

## §五 派单 §三 对账输出

`read_ledger("DS-DEV-345")` 返回键集（不含 `ok`/`index_level`/`drift`）：
`evidence_level, judged_rounds, last_judged_round, peak_level, rounds_mentioning, source, subject_rounds, tid`

---

*开发（本会话） · 2026-12-20 · DS-DEV-345 交付 · 转 DS-QA-323 独立复核（R11）*
