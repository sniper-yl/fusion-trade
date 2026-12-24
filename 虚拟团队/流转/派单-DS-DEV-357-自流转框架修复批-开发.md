# 派单：DS-DEV-357 · 自流转框架修复批（C-2/C-3/C-4/C-5/C-6/C-7）· 开发

> **单号**：DS-DEV-357｜**索引**：#696｜**派发回合**：PM-1567｜**派发角色**：PM（系统线）
> **承接角色**：开发｜**性质**：代码 + 模板修复（**不含**纲领正文变更）
> **设计基线**：commit `689d8be`（DS-DEV-356 已结案，代码 15 文件已入主仓）
> **R11**：本单必派（另出 DS-QA-340，索引 #697）
> **触发**：DS-DEV-356 R11（DS-QA-339）5 项 CAVEAT + 结案评审 PM-1565/PM-1566 两处框架缺陷（C-8/C-9 见 §二）

---

## §一 修复项总表（源出处逐条可追）

| # | 代号 | 来源 | 一句话 | 优先级 |
|---|---|---|---|---|
| D1 | **C-2** | R11 DS-QA-339 CAVEAT 1（阻断级·测试件） | `orchestrator/v1/tests/test_dev356_auto_flow.py` 沙箱只补 `safeio.V1_ROOT`、用真实单号 `DS-DEV-356` → 在带真实卡的树跑会**改写/删除真实卡**（E5 两例 rc=3） | P1 |
| D2 | **C-3** | R11 DS-QA-339 CAVEAT 3 + PM-1566 | 回执 `stage` 口径未写进 PENDING 模板；执行方按直觉写 `done` 被 `v1bridge` 判 `stage_mismatch` 拒收；QA-337 返工版报告在案却无回执 → 卡片无法推进 | P1 |
| D3 | **C-4** | R11 DS-QA-339 CAVEAT 2（系统级根因） | `wakeup` 盲投：不查该卡已有 DONE / claims 在办 / 索引「暂缓」，对已交付/待复核单反复 spawn 分身（#694 两次删卡实证） | P1 |
| D4 | **C-5** | R11 DS-QA-339 CAVEAT 5 | `resolve_dispatch_pointer` 只认 `派单-<tid>-*.md`，不认历史 `复核单-*.md` → `pointer_path` 为空 | P2 |
| D5 | **C-6** | PM-1564（S5 反复零落盘） | 收 DONE 前无「交付件非空」机检；`zcode_oneshot` 跑完只在 response 回（#695 轮 2 烧 4,791,681 tokens 零落盘） | P1 |
| D6 | **C-7** | R11 DS-QA-339 §〇 + 台账观察项 | `levels.escalate` 写 `state/escalations.jsonl` 但**无外发消费者**（`alarm_notify.py` 只读 `alarm.jsonl`）→ L3/L4 告警静默 | P2 |
| D7 | **C-8** | PM-1565/PM-1566（2 次实例：#695/#689） | `accept_prefixes("QA")=('交付-',)` 与 `three_read.ARTIFACT_GLOBS` 不认 `复核报告-*` → QA 卡读③/close 闸门把「指针件」当交付件（报「缺 Evidence Matrix」）或判「交付件缺失」 | P1 |
| D8 | **C-9** | PM-1566 补记 | `scripts/close_release.py` 的 `new_src` 硬失败是**全工作区**扫描 → 命中他线未提交脚本（`scripts/slde143_*`、`scripts/sldev060_*`）使本单 close 被拒（假阳性） | P2 |

> **本批不做**：纲领正文（00–08）任何改动；`EVIDENCE_GATE_SINCE` 阈值再调整；`state_map` 六词映射；R1/R3/R11 语义。

---

## §二 逐项要求与验收判据

### D1 · C-2 测试隔离（测试件缺陷，P1）

- **现状**：`tests/test_dev356_auto_flow.py` 的 `Sandbox.setUp` 只 `mock.patch.object(safeio, "V1_ROOT", self.root)`；`orchestrator.TASKS/SESSIONS` 在 import 期绑定真实根，且 `TID = "DS-DEV-356"` 用**真实单号**。
- **要求**（二选一或叠加，须写死）：① 测试单号改**合成 TID**（如 `DS-TEST-356`，前缀须满足 `state_map.TASK_ID_RE` 且 `role_segment` 语义不误导）；② 沙箱**同时 rebind** `orchestrator.TASKS` / `orchestrator.SESSIONS`（含 `STATE`、`done_inbox` 等模块级常量）到沙箱根。**不得**只改单号而不 rebind。
- **验收**：A/B 两轮，命令与输出入交付件 —
  - A（交付式沙箱 + 树上有真实卡）：必须 **rc=0** 且真实卡**逐字节不变**（`sha256sum` 前后同）；
  - B（沙箱 rebind）：同上；
  - 全量套件 `unittest discover` 在**主仓**跑（这是本项唯一允许在主仓跑的例外，因已修好隔离）→ 真实卡 `tasks/**` mtime/sha 不变。
- **禁**：用 `@skip` 或删用例绕过。

### D2 · C-3 回执 stage 口径 + 「报告在案无回执」（P1）

- **现状**：`ensure_pending` 模板正文只写「front-matter 必含 `task_id` / `role`」；`v1bridge` 要求 `stage == 卡片当前 stage`。
- **要求**：
  1. PENDING 模板正文写死「front-matter **必含** `stage: {当前阶段}`（**禁写 done**；`status: done` 另行）」——即模板里渲染真实 stage 值；
  2. `dispatch_template.md` 与 `06-协议格式.md` 的**回执示例**同步补该行（后者只改示例、不改规则正文，改动前先在派单/交付件里登记「属示例补全、非规则变更」）；
  3. `v1bridge.collect` 对「**报告/交付件在案但无 DONE**」的卡：`wakeup` 侧**不再按普通未响应重投**（见 D3 守卫），并记 `state/history.jsonl` 一条 `no_receipt_but_artifact` 事实行（只留痕、不推进、不伪造）。
- **验收**：自造探针 3 例 — ①模板渲染含 `stage: test`/`stage: dev` 实际值；②回执写 `done` → 仍 `stage_mismatch` 拒收（口径未放松）；③产物在案无回执 → 命中新事实行且**不推进**。

### D3 · C-4 wakeup 投递守卫（系统级，P1）

- **现状**：`wakeup.py` 对 `await_done` 卡按索引词选角色直接投，不看：该卡是否**已有 DONE**（任意 stage）/ `state/claims/` 是否有在办认领 / 索引是否「暂缓」。
- **要求**（三条守卫，任一命中即 `skipped: guard`，不 spawn）：
  1. **已有 DONE 守卫**：`sessions/<role>/DONE_<tid>.md` 或 `state/receipts/DONE_<tid>*.md` 存在且 mtime **晚于** 当前阶段 `pending_at` → 跳过（语义：执行方已交付，等 advance 收）；
  2. **claims 在办守卫**：`state/claims/<ROLE>__<TID>.json` 心跳新鲜（`now - heartbeat_at < ttl_s`）→ 跳过；
  3. **索引暂缓守卫**：索引状态词 =「暂缓」→ 跳过（当前靠 `WORD_ROLE` 无该词间接实现，改为**显式**判断，防将来词表变更）。
- **跨阶段 DONE 语义**（R11 建议）：`v1bridge.done_landed` 增判定 —— 若某 DONE 的 `stage` 是**本卡更早阶段**且该阶段已推进过（历史有 `stage_done[earlier]`），视为「已交付过」→ 不重投、不重复收。
- **验收**：故障注入探针 4 例 — ①已有 DONE 且 mtime 新 → `skipped: guard` 零 spawn；②claim 心跳新鲜 → 跳过；③索引暂缓 → 跳过；④无上述三者 → 正常投递（**不得把正常路径也挡掉**）。贴 `wakeup.jsonl` 前后行对比。

### D4 · C-5 指针命名兼容（P2）

- **现状**：`resolve_dispatch_pointer` 仅匹配 `派单-<tid>-R11-*.md` / `派单-<tid>-*.md`；历史 R11 复核单用 `复核单-<tid>-*.md` → 返回 `None`。
- **要求**：在 `派单-*` 匹配**之后**追加 `复核单-<tid>-*.md` 兜底（仍按文件名序取最后），并在函数 docstring 写清优先级；**不**改任何历史文件。
- **验收**：自造探针 3 例（只有 `复核单-*`、只有 `派单-*`、两者并存）→ 返回值符合优先级；既有 `test_*` 全绿。

### D5 · C-6 落盘闸门（P1）

- **现状**：`advance` 收 DONE 只校验收取与 `stage`，不校验「交付件是否存在且非空」；`zcode_oneshot` 会话退出后 response 不落盘即永久丢失（#695 轮 2 实证）。
- **要求**：
  1. `v1bridge.collect` 通过前增加**交付件机检**：按 `accept_prefixes(role)` 找 `交付-<tid>*.md`（QA 角色见 D7 放宽），文件必须存在且 `size > 200B`，否则 `rejected_no_artifact`（结构化退回、不判 PASS/FAIL）；
  2. `adapters/zcode_oneshot.py` 会话结束时把 `response` 摘要（前 4KB）落 `state/oneshot/<tid>__<stage>.resp.md`（**只作诊断留痕**，不进流转区、不替代交付件）；日志已写全的路径不重复。
- **验收**：①无交付件但 DONE 在 → `rejected_no_artifact` 且卡片不动；②交付件 <200B（占位件）→ 同拒；③正常交付 → 收；④oneshot 退出后 `state/oneshot/*.resp.md` 存在且首行含单号/阶段。

### D6 · C-7 escalations 外发消费者（P2）

- **现状**：`levels.escalate` 写 `state/escalations.jsonl`（`level: L3/L4`），外发件 `alarm_notify.py` 只读 `alarm.jsonl` → 分级告警无人读。
- **要求**：新增**只读**消费者（独立脚本 `scripts/escalations_notify.py`，或 `alarm_notify.py` 增读 escalations 的兼容分支，**二选一并说明理由**）：把 `escalations.jsonl` 中 `level∈{L3,L4}` 且未发过的行转写为 `alarm.jsonl` 一条（幂等：按 `nonce` 去重，已发记 `state/escalations_seen.json`）；**禁**改 `escalate()` 语义、**禁**改 `state/alarm.jsonl` 已有行。
- **验收**：故障注入探针 3 例 — ①L3 行 → 产生 1 条 alarm；②重复跑 → 幂等 0 新增；③L0–L2 行 → 不外发。

### D7 · C-8 QA 卡交付件查找（P1）

- **现状**：`accept_prefixes("QA") = ('交付-',)`；`three_read.ARTIFACT_GLOBS = ("交付-*.md","裁定-*.md","架构判定-*.md")`；QA 卡真实产物是 `复核报告-*.md` → 读③ 判「交付件缺失」、close 闸门把 `交付-…指针.md` 当交付件报「缺 Evidence Matrix」（#695/#689 两次实例）。
- **要求**（**两处都要改**，缺一不可）：
  1. `accept_prefixes`：角色段 `QA` → `('交付-','复核报告-')`（`复核报告-` 优先于 `交付-`；`find_deliverable` 的 sorted 语义要显式实现优先级，不能靠文件名序）；
  2. `three_read.ARTIFACT_GLOBS`：增 `复核报告-*.md`（只用于**读③存在性**，`reports` 的 R11 配对逻辑不变）；
  3. `structure_gate.check_review_report` / `validate_evidence_matrix`：对 `复核报告-*` 作为交付件时，Evidence Matrix 校验**沿用同一套七列规则**（不放宽）。
- **验收**：①`DS-QA-339`/`DS-QA-337` 两张已结案卡**重放**（只读沙箱，不改真实卡）：close 闸门能找到 `复核报告-*` 且 Evidence Matrix 通过；②指针件单独存在（无报告）→ 仍判缺件（**不得**因放宽而放过占位件）；③既有测试全绿 + 新增用例数 ≥3。

### D8 · C-9 close_release new_src 假阳性（P2）

- **现状**：`scripts/close_release.py` 第 ~197–204 行：工作区**全量**未 tracked 源码不在本单声明集 → `problems` 硬失败（PM-1566 实测被 `scripts/slde143_*`、`scripts/sldev060_*` 他线在途文件拦住）。
- **要求**（二选一，须在交付件写明选择与理由）：① `new_src` 命中文件若**不属于本单声明域**（既不在 patch、也不在交付链、也不是本单号前缀）→ 降级为**警告**（与上一段 `unaccounted` 同款处理）；② 增 `--declare-foreign <path[,path]>` 显式白名单参数（默认空 = 现行为），由调用方/PM 传他线文件。
- **验收**：①构造「工作区含他线未提交源码」场景 → 本单 close **通过**且警告列出该文件；②构造「本单 patch 声明的文件漏 add」场景 → **仍硬失败**（343 型保护不破）。

---

## §三 边界与红线（违反即返工）

1. **禁改纲领正文 00–08**；`06-协议格式.md` 只允许补「回执示例 stage 行」（D2-2），改前在交付件登记「示例补全、非规则变更」。
2. 禁 `data/` 任何写；禁 `git add .` / `-A`（已跟踪 `git add -u`，未跟踪逐个点名）；禁碰 `SL-*`；禁改 `state_map` 六词映射；禁 R3。
3. 改动域 = `orchestrator/v1/**` + `scripts/close_release.py` + `scripts/escalations_notify.py`（新增）+ `scripts/dispatch_template.md` + `纲领/06`（仅示例行）；域外改动须在交付件逐条说明理由。
4. **测试隔离**：本单自身的新测试**不得**再犯 C-2（合成 TID + rebind 模块级常量）；**禁在主仓工作区跑会写真实卡的套件**（D1 修好前，`test_dev356_auto_flow.py` 仍受此禁约束）。
5. 不判 gate、不写复核报告、不改索引/台账既有结论、不代签。

---

## §四 交付契约

- **交付件**：`虚拟团队/流转/交付-DS-DEV-357-自流转框架修复批-开发.md`（首行 `# 交付：DS-DEV-357 …`）
  - 必含：`## Evidence Matrix`（**七列表格**：E 项/命令/输出摘要/产物路径/mtime/size/MD5；E1–E5 逐项在位）；
  - 三必答声明（数据口径 / 指标来源 / 未成交·未执行记录）；
  - 逐项 D1–D8「现状 → 改动 → 命令 → 输出 → 判据」。
- **patch**：`虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch`（基线 `689d8be`，`git apply --check` rc=0）。
- **诊断产物**：探针脚本 + 原始 stdout（`/tmp/dsdev357/` 或 `data/dsdev357/` 任选，交付件列明路径与 MD5）。
- **回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-357.md`，front-matter **`stage: dev`**（**禁写 done**）、`status: done`、`role: dev`。
- **台账**：追加 `DEV-107` 回合（自述交付清单 + 用例数 + 探针结果）。

## §五 验收汇总（E 项）

| E | 内容 | 判据 |
|---|---|---|
| E1 | 三件齐 + MD5 + patch apply | 交付件 / patch / 回执；`689d8be` 干净 worktree `--check` rc=0 |
| E2 | D1 隔离 A/B | 真实卡 sha256 不变、套件 rc=0 |
| E3 | D2 模板/回执 | 探针 3 例 |
| E4 | D3 守卫 | 探针 4 例 + `wakeup.jsonl` 对比 |
| E5 | D4 指针 | 探针 3 例 |
| E6 | D5 落盘闸门 | 探针 4 例 + `.resp.md` 存在 |
| E7 | D6 告警外发 | 探针 3 例 + 幂等 |
| E8 | D7 QA 交付件 | 两卡重放 + 占位件仍拒 + 新增用例 ≥3 |
| E9 | D8 new_src | 他线文件放行 + 漏 add 仍拦 |
| E10 | 零越权 | diff 域清单；零 `data/`、零 `SL-*`、零纲领正文（06 仅示例行） |

## §六 基线与坐标

- 基线 commit `689d8be`（工作区 `master`）；`orchestrator/v1` 当前含 DS-DEV-356 全部改动（claims/levels/structure_gate 等）。
- 相关文件：`wakeup.py`（D3）、`orchestrator.py::ensure_pending/resolve_dispatch_pointer/accept_prefixes/find_deliverable`（D2/D4/D7）、`three_read.py::ARTIFACT_GLOBS`（D7）、`v1bridge.py::collect/done_landed`（D2-3/D5）、`adapters/zcode_oneshot.py`（D5-2）、`levels.py::escalate`（只读参照，D6 不改语义）、`scripts/close_release.py`（D8）、`tests/test_dev356_auto_flow.py`（D1）。
- 台账回合：本单交付回合预取 **DEV-107**；PM 侧结案预取 **≥PM-1568**；R11 号 **DS-QA-340（#697）** 由本单结案后 PM 派发消耗。

*PM · 2026-12-23 · PM-1567 · 派 DS-DEV-357（自流转框架修复批 8 项 D1–D8，P1 为主）*

---

## §七 R7 追加（PM-1569）· D9「常驻角色会话不能唤醒」根治（用户 2026-12-23 点名）

> **用户问题**：「常驻角色会话不能唤醒的问题解决了吗」→ PM 实测回答：**未解决，且原 8 项未覆盖**，本回合追加 D9。

**实测事实（PM 只读统计 `state/wakeup.jsonl` 全量）**：
- `channel=zcode_app`（常驻/GUI 会话）累计：**turn_killed 725 次**（dev 291 / de 168 / pm 148 / ar 112 / qa 6）vs **delivered 仅 51 次**（dev 27 / pm 11 / qa 9 / de 3 / ar 1）→ 成功率 ≈ **6.6%**；
- **2026-12-23 当日**：11 次 `turn_killed` 全部 `role=ar` + `channel=zcode_app` + `-32004: Session runtime is not ready`；当日 `zcode_app` **0 次成功**，成功投递全部走 `zcode_oneshot`（qa 7 / pm 3 / dev 2）或 `fs_queue`（dev 1）；
- `ar` 链 = `[zcode_app, fs_queue]`，**无 oneshot**（裁定 8 选定的可靠通道在 ar/guardian/supervisor 三条链上不存在）→ 常驻不可用即彻底拉不起来。

**代码根因（已定位，未修）**：
1. `adapters/zcode_app.py:928` 先 `session/resume`，失败分支 `retryable=True` 但**不重建会话**；`_NOT_FOUND_HINTS=("sessionnotfound","session not found")` **不含** `Session runtime is not ready` → 该错误走通用 `_ProtocolError` 分支，且「send 被受理但 turn 被宿主 kill」路径返回 **`ok=True` + `turn_state="killed"`** → `wakeup.deliver_chain` 见 `ok=True` **立即停止**，不再尝试后续适配器（`wakeup.py:795-807` 记 `turn_killed` 后 `continue`）。
2. `_escalate_turn_killed` 只写 escalations（且 escalations 无外发消费者 = D6/C-7）→ 告警静默。

**D9 要求（三项全做，缺一即不合格）**：
1. **-32004 两类分治**：`Session runtime is not ready`（瞬时）→ 有界自愈（`session/resume` 重试 + 短退避，最多 2 次）；`Session not found`（会话已销毁）→ **重建会话**（`session/new` + 角色/工作区绑定）后重投一次；两条路径都要留痕（`state/history.jsonl` 事件 `app_resume_retry` / `app_session_rebuilt`）。
2. **链式降级**：上述仍失败时返回 **`ok=False, retryable=True`**（**禁止**用 `ok=True + killed` 掩盖），使 `deliver_chain` 继续下一适配器；`turn_killed` 事件保留（不计 delivered），并新增 `downgraded` 尝试明细（`attempts` 已含链序，只需在 `wakeup.jsonl` 记 `event=downgraded, from=<adapter>, to=<next>`）。
3. **ar/guardian/supervisor 链尾补 `zcode_oneshot`**（依据 = **裁定 8 可靠通道 = oneshot detached spawn**；`zcode_oneshot` 非 resume、无常驻运行时依赖）→ `config/agents.yaml` 三条链改为 `[zcode_app, zcode_oneshot, fs_queue]`（顺序：常驻优先、oneshot 兜底、fs_queue 留痕）；交付件写明理由与**回滚口径**（删该行即回原链，零代码改动）。

**D9 验收（E11）**：
| 例 | 注入 | 期望 |
|---|---|---|
| ① | mock `runtime not ready` 后恢复 | 有界重试成功；`app_resume_retry` 留痕；**零 spawn 新会话**（正常情况下不换通道） |
| ② | mock `Session not found` | 重建会话后投递成功；`app_session_rebuilt` 留痕 |
| ③ | 两者都失败 | `deliver_chain` 继续下一适配器；`wakeup.jsonl` 记 `downgraded`；卡片**不因常驻失败而空转** |
| ④ | ar 链在 zcode_app 全灭（沙箱 mock） | 落到 `zcode_oneshot` 且**真 spawn**（隔离沙箱，不碰真实 ar 会话）；`agents.yaml` 含该行 |
| ⑤ | 回归 | `test_zcode_adapters` / `test_adapters` / `test_dev356_auto_flow` 全绿；`-32010` 既有自愈（`_send_with_32010_retry`）不被破坏 |

**D9 边界**：禁改 `zcode_oneshot` 非 resume 语义；禁把 `turn_killed` 计入 delivered；禁在生产 `state/` 手工伪造事件；`agents.yaml` 改动只限上述三条链。

*PM · 2026-12-23 · PM-1569 · R7 追加 D9（常驻会话唤醒根治：-32004 分治 + 链式降级 + ar 链补 oneshot）*


---

## §八 R7 追加（PM-1579）· R11（DS-QA-340）FAIL → 返工要求（单号不变，仅修 D3）

**R11 结论**：`复核报告-DS-QA-340-…-测试质量.md`（17,489B / MD5 `0f61c2fb6a305c562e15539bccf75560`）判 **FAIL（C4 阻断）**；其余 C1/C3/C5–C10 PASS，C2/C8 带注通过。

**缺陷（已由 R11 + PM 双重复现）**：
- 生产端 `orchestrator.py:295` 写 `pending_at[stage] = time.time()` → 卡片里是 **epoch float**（实测 `DS-DEV-358.json`: `{"check": 1798067018.6435943}`）；
- 守卫读取端 `wakeup.py:446/490` 用 `parse_iso(str(pending_at))` → **只认 ISO8601，浮点串返回 None** → `done` 守卫与 `no_receipt_but_artifact` 守卫**在真实数据上恒不命中（空转）**，只有 claim/paused 两条有效；
- 影响：执行方已交付、advance 尚未收卡的窗口内仍会重复 spawn（C-4 病原样存在）。

**返工要求（只改这一处口径，禁扩围）**：
1. **二选一并写死**（不得引入第三套时间口径）：①守卫读取端兼容 epoch float（`float()` 解析成功即视为有效时间戳，`parse_iso` 失败时回落）②写入端统一改 ISO 并做存量兼容读取；
2. **补生产格式用例**：`done` 与 `no_receipt_but_artifact` 两条守卫各至少 1 例，输入用**真实卡格式**（epoch float）驱动，断言命中；再各补 1 例 ISO 对照，断言同样命中（防回归成"只认新格式"）；
3. **不改** D3 之外的任何逻辑；`claims`/`paused` 两条守卫语义不动；
4. 交付件在原文末尾追加「§R7 返工记录」：缺陷定位、改动位置、两条守卫新旧对照、复跑命令与输出；patch 另出（基线 = 当前 HEAD `6f59ac5` 之后的 PM 提交，交付件写明实际基线 commit）。

**验收**：E1 真实格式两条守卫命中；E2 ISO 对照命中；E3 回归 `orchestrator/v1` unittest 全绿（≥91）+ `test_dev357_fixes` 全绿；E4 零扩围（diff 仅 wakeup.py + 测试文件）；E5 回执 `stage: dev`。

*PM · 2026-12-24 · PM-1579 · R7 返工要求（D3 格式兼容）*
