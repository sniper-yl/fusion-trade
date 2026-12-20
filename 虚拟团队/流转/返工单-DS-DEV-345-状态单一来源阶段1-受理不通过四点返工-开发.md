# 返工单：DS-DEV-345 · 状态单一来源阶段 1（受理不通过四点返工，原单继续，不新立单号）

> **单号**：DS-DEV-345　**索引**：#672（状态保持「已派发」，PM 维护不改）　**台账回合**：PM-1474（受理不通过打回）
> **派发角色**：PM　**承接角色**：开发（回边表第 1 行，原承接角色继续走全链，R11 必派，预取 DS-QA-323 保留未消耗）
> **依据**：`纲领/01` §三 打回回边表第 1 行「派单方打回（受理检查不过、粗评不过）→ dev / 执行中 / 备注 `PM打回-回到执行中`」；台账 PM-1474 全量亲核记录。
> **性质**：返工令，不改状态词、不改索引行号、不新派单号；骨架卡现处 `check`（hold=drift，03:35Z 由 drift 监视器挂起，本单已打回，卡回 dev 续作）。

---

## 一、不要推翻的部分（亲核通过项）

1. **代码方向正确**：`writeback_state` 泛化（受控六词 + 回边表四种必写备注 + SL 行拒写 + 审计事件先行 + 索引/流水原子写 + 失败零改动）、`render_state_views.py`（derive_from_history 读 `writeback_state[<词>]`/`sync_from_index[<词>]` 投影 + `--check` 只读对拍 + 无参生成视图）、`orchestrator.py pending` 子命令（手工投递登记），三件均在位、单测覆盖。
2. **无生产污染风险**：`writeback_close` 生产路径（`orchestrator.py:794` 调用）**未被改动**；`writeback_state` 未接进 `cmd_sign`/`cmd_advance` 等任何生产触发路径，仅测试调用 → 生产链路不会误写。
3. **§四 4.1 冲突已正确处置**：dev 发现「§一.1 要求索引状态列写回」与「§四 末尾不改 #672 状态列（PM 维护）」直接冲突，按硬规矩优先级未越权解锁真实 #672，并在交付件 §四 4.1 上抛 PM/守门人裁定——**方向正确，采纳**。
4. **A1–A6/B1–B5 骨架方向**：验收骨架（writeback 幂等、render 对拍、pending 登记）设计与派单 §一 对齐，返工仅需补齐下述缺陷，不推翻。

---

## 二、必须返工项（受理不通过四点，按优先级）

### 2.1 【红线 · 最高优先级】测试把 120 条假事件写进权威事件日志 `state/history.jsonl`

`orchestrator/v1/state/history.jsonl` 是权威事件日志。**HEAD 中 `writeback_state[…]` 事件 0 条**；dev 测试运行后工作区出现 **120 条假事件**，全部来自测试泄漏：

| 任务 | 事件分布 | 归属 |
|---|---|---|
| `DS-DEV-321`（**真实已结案任务**，被 `test_writeback.py` 复用为 fixture TID） | 114 条（待复核 57 / 执行中 38 / 复核通过 19） | 泄漏 |
| `DS-DEV-345` 自身 | 6 条（执行中 2 / 复核通过 2 / 待复核 2） | 泄漏 |

- 时间戳全部为测试运行批（01:22–01:39、03:31–03:38），**无一条属真实生产事件**。
- **根因**：`writeback.py:157` `writeback_state` 无条件 `from orchestrator import log_event` 写**真实** `history.jsonl`；`test_writeback.py` 只 `mock.patch.object(mod, "V1_ROOT", tmp)` 重定向了 index/flow 路径，**未重定向事件日志**。`log_event` 内部用模块级捕获的真实 STATE 路径，不受 `V1_ROOT` 覆盖。

**返工要求（三项全做，缺一即不受理）**：

1. **隔离**：`writeback_state`（及任何内部调 `log_event` 的函数）在测试下必须把事件日志写向临时目录——与 index/flow 同构，给 `log_event`/历史路径加可注入参数，或在测试侧 patch `log_event` 指向临时 history。禁止任何测试写真实 `history.jsonl`。
2. **清污**：清掉已泄漏的 120 条假 `writeback_state[` 事件（**只删 writeback_state[ 行**，其余 2000+ 条真实运行事件——hold_resolved/create/sync_from_index/pending_feed/hold——**一律不动**）。清完标准命令下 `git diff` 该文件须显示 writeback_state 行数 0 条新增。
3. **防复发**：补一条单测断言「调用 `writeback_state` 后，真实 `history.jsonl` 的 writeback_state 行数不变（=0）」，把「测试不污染权威日志」固化为可回归断言。

> **注**：清理权威事件日志属敏感动作。**PM 不代清**（已只读取证，未改未提交）。由 dev 返工时一并清，或 dev 明示后用户授权 PM 处理。返工交付时附「清污前后 writeback_state 行数实测」证据。

### 2.2 【阻塞缺陷】pytest 收集即 ERROR（标准命令跑不动）

`test_render_state_views.py:25` `import render_state_views as rsv` 在 `sys.path.insert(0, str(BASE/"scripts"))`（第 28 行）**之前**执行 → 标准 pytest 命令 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests` 下 `scripts/` 不在路径 → `ModuleNotFoundError: No module named 'render_state_views'`，**收集 1 error，整批跑不动**（PM 实跑复现）。

- dev 交付件自记 "351 passed" 依赖非标 `PYTHONPATH=…:scripts unittest` 命令，非标准入口。

**返工要求**：

- 修 `test_render_state_views.py`：把 `sys.path.insert(0, str(BASE/"scripts"))` 移到 `import render_state_views` **之前**（或在 conftest 注入 scripts 路径 / 改为相对导入），保证**标准 pytest 命令** `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` 全量收集、运行、零 error。
- 交付证据用标准命令的实跑输出（passed / failed 计数），不得再以非标 `PYTHONPATH` 命令的结果充数。

### 2.3 【交付不全】缺 DONE / patch / 新 DEV 交付回合

| 缺件 | 返工要求 |
|---|---|
| `sessions/dev/DONE_DS-DEV-345.md` | 补齐，mtime 晚于 PENDING 登记时刻（2026-12-19 23:50）|
| `虚拟团队/流转/patch-DS-DEV-345-*.patch` | 补齐，patch==工作区（`git apply --reverse --check` 在工作区 rc=0、基线副本正向 `--check` rc=0）|
| 台账新 DEV 交付回合（顺延 **DEV-094**） | 记录返工后的交付件清单 + MD5；不得只在已拒收的 DEV-093 追加更正段 |

### 2.4 【结论不实】§三 line85「无漂移」对 /tmp 副本测，非真实索引

交付件 §三 line85「DS-DEV-345 卡推='复核通过' = 索引='复核通过'，无漂移」——但**真实索引 #672 现为「已派发」**（§四 PM 维护，dev 未改）。dev 的 "无漂移" 是对 `/tmp/d345` 自改副本（索引/流水 HEAD 拷贝 + writeback 翻转 #672）测的；且「卡推=复核通过」本身来自 §2.1 污染事件（history 里 6 条假 `writeback_state[复核通过]`），非真实卡转移。真实索引上 `render_state_views.py --check` 实际输出 **drift**（卡片 `hold=drift` 已挂 03:35Z，正是该问题）。

**返工要求**：清污后对**真实** `state/history.jsonl` + 真实 `00-任务闭环索引.md` 跑 `--check`，给出真实 drift 结果（预期：DS-DEV-345 索引=已派发，卡推=已派发或按真实事件推导，如实报告，不得为「无漂移」制造假象）。

---

## 三、§四 4.1 冲突裁定（PM 已裁决，dev 按此执行）

dev 上抛的「§一.1 要求索引状态列写回 vs §四 不改 #672 状态列」冲突，PM 裁定如下：

- **阶段 1 的「补齐」= 能力补齐**：`writeback_state` 函数与单测就位，供阶段 2 切读路径时接入；**不主动写真实 #672 状态列**（真实写回留待阶段 2 由 PM 另单解锁）。
- dev 已按此处置（写回仅对副本/未解锁真实 #672），**方向正确，维持**。
- 返工仅修 §二 四点，**不改 #672 状态列、不改纲领、不动 DS-DEV-344 返工现场、不切读路径**。

---

## 四、返工验收口径（返工件须逐项给证据）

| 项 | 验收判据 |
|---|---|
| A1 标准 pytest 全绿 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` 收集零 error、全量 passed、0 失败（给出实测计数） |
| A2 测试不污染权威日志 | 跑全量测试后真实 `history.jsonl` 的 writeback_state 行数 = 0（git diff 证实），附断言单测 |
| A3 已泄漏事件清零 | 工作区 `history.jsonl` 现存 writeback_state 行数 = 0（清污后），附清污前后行数实测 |
| A4 render 对真实数据跑通 | `--check` 对真实 history + 真实索引跑，输出真实 drift 结果（如实，不为无漂移造假） |
| A5 writeback_close 生产路径未改 | `writeback.py` 中 `writeback_close`/`cmd_sign`/`cmd_advance` 调用点未变更（diff 证实） |
| B1 writeback_state 未接生产 | 生产触发路径（sign/advance/create 等）无 `writeback_state` 调用（grep 证实） |
| B2 §四 4.1 维持 | 不改 #672 状态列、不改纲领、不动 DS-DEV-344 返工现场 |

---

## 五、五要素提示词（§一.1 固定格式）

```
📌 提示词（给 开发，DS-DEV-345）：
① 身份：你是 FusionTrader 的 开发
② 文件：虚拟团队/流转/返工单-DS-DEV-345-状态单一来源阶段1-受理不通过四点返工-开发.md
③ 性质：返工
④ 必读：AGENTS.md（末尾 R7 更正注记口径优先于正文）、纲领/00-术语表.md、纲领/01-状态与流程定义.md（§三 打回回边表第 1 行）、纲领/05-公共条款.md §一、虚拟团队/agents/开发.md、虚拟团队/流转/00-任务闭环索引.md #672 行、虚拟团队/05-台账.md 回合 PM-1474 + DEV-093、派单文件 §一.1/§四、交付件 §三 line85 + §四 4.1、返工单 §二 四点
⑤ 交付：
   ⑤-1 工作区/分支/commit（基线）：PM 主仓工作区就地完成 · branch=master · 基线 commit=当前主仓 HEAD（结案签批前重算）；工作区含 DS-DEV-344 返工现场，绝对不动
   ⑤-2 PM 主仓落点：虚拟团队/流转/（权威；返工件名=交付-DS-DEV-345-状态单一来源阶段1-受理不通过四点返工-开发.md 或返工件；patch 名=patch-DS-DEV-345-*.patch；QA 复核=DS-QA-323 预取）
   ⑤-3 patch 路径 + MD5：有代码，必填；patch==工作区，附 MD5
   ⑤-4 「未导出到 PM 可读落点 = 未交付给 PM」
   ⑤-5 返工四点逐项给证据：A1 标准 pytest 全绿计数、A2 测试跑后真实 history writeback_state 行数=0、A3 清污后行数实测、A4 render --check 对真实数据真实 drift 结果、A5 writeback_close 未改、B1 writeback_state 未接生产、B2 未越界
   ⑤-6 台账新回合顺延 DEV-094（不得只在已拒收 DEV-093 追加更正段）；新 DONE_DS-DEV-345.md mtime 晚于 PENDING 登记时刻 2026-12-19 23:50
   ⑤-7 不覆盖旧件、不改索引/流水/纲领/data/、不动 DS-DEV-344 返工现场、不解锁 #672 状态列、不切读路径；禁 git add . / -A；代码入库待粗评成立 + R11 PASS
注：本提示词为执行凭据，对应正式返工单文件已落盘（台账 PM-1474）。执行范围以返工单 §二/§三/§四 为限，超出即停手报 PM。
```

---

**派单状态**：DS-DEV-345 · 承接角色=开发 · 返工令已附提示词 · 索引 #672 状态「已派发」不变（PM 维护）· R11 预取 DS-QA-323 保留 · 骨架卡回 dev 续作（drift hold 由 §2.1 清污后解除）。