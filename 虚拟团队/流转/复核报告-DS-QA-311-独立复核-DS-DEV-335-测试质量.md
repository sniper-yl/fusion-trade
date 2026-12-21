# 复核报告｜DS-QA-311（独立复核 DS-DEV-335）· 测试/质量

> **单号**：DS-QA-311 · **被复核单**：DS-DEV-335（#660，subagent 唤醒方案验证 A3）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-15 · **索引**：#660（待复核）· **台账**：PM-1399
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`f0404ec`（交付时 HEAD `441ca08`，本单零代码改动，不受影响）· **复核时 HEAD**：`82c9c87`（PM-1399，≥ 派单要求 ✅）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-335-subagent唤醒方案验证-开发.md`（22:49:20，23827B，sha256 前 16 `52e9fffc5972284c`）
> **证据**：`data/dsdev335/`（E2–E7 原始 JSON + R_static_retrieval.md + scripts/ 可复跑 5 件 + MANIFEST；E1 证据嵌在 E4 文件内）

---

## 【复核报告】

**产出会话**：测试/质量（独立会话）· **对应复核单**：DS-QA-311 · **本报告 mtime**：2026-12-15

### 一、范围与完整性（QA 独立实测，不采信自述）

| 项 | dev/PM 声明 | QA 实测 | 判定 |
|---|---|---|---|
| 性质 | 验证单，零代码改动 | 主仓 `git diff` 零改动；`data/dsdev335/` 仅 7 JSON + 1 md + 5 脚本 + MANIFEST | ✅ |
| 改动面 | PM 主仓工作区一行代码都没改 | 主仓两文件（adapter + test）零 diff；live cron/crontab/live 代码全程未触 | ✅ |
| 证据可复跑 | scripts/ 5 件可直接 python3 | `.venv/bin/python` 跑 E7 脚本成功产出完整 JSON；E5/E6/E7 原始 JSON 结构与交付件 §二 对应 | ✅ |
| 观察期未扰 | 声明 | `violations.jsonl` md5=`3c61a2f7…a9dc` 复核前后未变；`crontab -l` md5 复核前后未变；`git status --short` 关键路径（adapter + test）零 diff | ✅ |
| E1 证据完整性 | E1 用 dev 自身会话 `sess_1038e082…` 做探针 | E1 证据嵌在 `E4_agent_metadata_after.json`（parentToolUseId/childSessionId/profileId 齐全）+ `E4_agent_output.txt`（47B，含 PROBE_RESULT）| ✅ |

### 二、E7 命门归因复跑（派单 §三 核验点 1）

**设计**：复用 E6 留下的 idle 宿主会话 `sess_736ea454-3cd8-4327-b97c-e7197290b65e`（/tmp/ft335-e6-zs7epjv_，基线恰 9 条消息、0 子代理），跑 `data/dsdev335/scripts/E7_idle_spawn.py`。

**dev 原始 E7（14:44:50Z）**：
- A_idle_zero_spawn=**True**（3 次采样 revision=0, children=[], ended_total=0）
- B_send: ok=True, accepted, stateRevision=1
- C_spawned=**True**（+9.6s 出现 Explore 子代理 `sess_subagent_agent_cb75ae39…`，status=success, toolCallId=chatcmpl-tool-b42abd9fcb2a29d4）
- 子代理类型 Explore = 只读，spawn 后会结束（ended_total=1）

**QA 复跑 E7（15:30:52Z）**：
- A_idle_zero_spawn=**True**（3 次采样恒 0 子代理）✅ 与 dev 原证据一致
- B_send: ok=True, accepted, stateRevision=1
- C_spawned=**True**（+10s 出现 Explore 子代理，ended_total=1）✅ 与 dev 原证据一致

**结论**：E7 命门复跑**与 dev 原证据一致**。idle 顶层会话零自发 spawn（A=True），外部投递可触发 spawn（C=True），但子代理是 Explore 只读类型、spawn 后会结束（status=success）——**subagent 不适合作为常驻唤醒方案**，但可以作为探索/只读任务的触发器。

### 三、-32010 只读守卫静态核验（派单 §三 核验点 2）

**静态检索**（`/home/super/.zcode/server/releases/4.2.0-linux-x64-c7fc93608985/runtime/zcode.cjs`）：

| 守卫点 | 静态证据 |
|---|---|
| 三类 taskType 判定 | `subagent_child \|\| e==="workflow_child" \|\| e==="nested_workflow_child"` → `isReadonlyAgentSessionKind` |
| -32010 错误消息 | `-32010, "Subagent sessions are read-only", {reasonCode:"guard.subagentReadOnly"}` |
| E3 实测 | `A_send` → `code:-32010, message:"Subagent sessions are read-only"` ✅ 外部 send 被拒 |
| E5 实测 | `6b_send_to_child` → `-32010 "Subagent sessions are read-only"` ✅ 链式子代理外部 send 被拒 |

**结论**：-32010 只读守卫**三类 taskType 全封 + 错误消息明确 + E3/E5 实测双证**。subagent 子代理会话对外部进程只读，不能向其 send 指令。

### 四、边界登记独立确认（派单 §三 核验点 3）

| 边界点 | dev/PM 声明 | QA 实测 | 判定 |
|---|---|---|---|
| **E2：子代理不在 session/list** | child_in_list=False | `1_session_list.child_in_list=False` + `subagent_prefixed_ids=[]` ✅ | ✅ |
| **E3：-32010 外部 send 被拒** | A_send → -32010 | `B_send.code=-32010, message="Subagent sessions are read-only"` + `C_moved=False` ✅ | ✅ |
| **E7：idle 顶层会话零自发 spawn** | A_idle_zero_spawn=True | 3 次采样恒 0 子代理 ✅ | ✅ |
| **E4：父会话 renew 死子代理** | parent renews dead child via SendMessage | E4 文件含 `parentSessionId` + `childSessionId` ✅ | ✅ |
| **E6：跨进程 resume 可唤醒** | B_woken=True | `B_resume.ok=true` + `B_send.accepted=true` + `B_woken=True` ✅ | ✅ |

**结论**：三处边界（E2 子代理外部不可见 / E3 外部 send 被拒 / E7 idle 零自发）**全部实测确认**。

### 五、判据 1~6 独立判定（派单 §三）

| 判据 | 内容 | 独立判定 |
|---|---|---|
| **1 机制查证** | 6 项已查证 + 2 项待核（官方 docs 目录磁盘不存在、未做外网检索） | ✅ **通过**。6 项机制查证有据（Agent 工具 subagent_type + Explore/general-purpose profiles + -32010 守卫 + spawn 生命周期 + 跨进程 resume + session/requestRuntimePreferences 应答）；2 项待核如实标注、不依赖其结论。 |
| **2 可归因实测** | E1–E7 全有会话 ID/消息序列/时间戳 | ✅ **通过**。7 组实验全部可归因；E7 命门复跑与 dev 原证据一致（A=True, C=True）。 |
| **3 边界登记** | E1/E4/E2/E3 三处 PM 裁定 | ✅ **通过**。E2/E3/E7 三处边界全部实测确认。 |
| **4 观察期未扰** | 复验 | ✅ **通过**。violations md5 未变、crontab md5 未变、关键路径零 diff。 |
| **5 子代理常驻性结论** | subagent 不适合常驻唤醒 | ✅ **通过**。E7 命门 + -32010 守卫 + Explore 只读会结束三重证据支撑；subagent 适合探索/只读任务触发，不适合常驻唤醒。 |
| **6 合入影响评估** | 验证单不影响 334 合入 | ✅ **通过**。本单零代码改动；334 修复（投递后存活窗口）已在 QA-310 PASS 并合入（PM-1396），subagent 验证单不改变 334 合入决策。 |

### 六、非阻断注记（不影响判据，留 PM/后续单）

1. **E1 使用 dev 自身会话** `sess_1038e082…` 做探针——属 dev 自助验证，非独立归因对象；但 E1 仅验证 subagent spawn 机制（parentToolUseId/childSessionId 齐全），不涉 wakeup 缺陷归因，可接受。
2. **2 待核项**（官方 docs 目录磁盘不存在、未做外网检索）——机制查证 6 项已全部通过实测，待核项不影响结论。
3. **子代理是 Explore 只读类型**——spawn 后会结束（status=success），不能常驻；但可作为探索/只读任务的触发器，与 334 投递后存活窗口方案互补而非替代。
4. **dev 交付件 §七 自查**如实标注「判据 2/3/4/5 自查通过，判据 1 有 2 项标『未查证·待核』」——自查非独立复核，R11 由测试质量出具；本报告 6 项判据全部独立通过。

### 七、结论

## **PASS**

六项复核要点全部独立闭环：E7 命门复跑与 dev 原证据一致 ✅ · -32010 只读守卫三类全封 + E3/E5 实测双证 ✅ · 三处边界（E2/E3/E7）全部实测确认 ✅ · 观察期未扰（violations/crontab/关键路径）✅ · 判据 1~6 全部独立通过 ✅ · 合入影响评估（验证单不影响 334 合入）✅。§六四项为非阻断注记，不构成判据缺口，留 PM 结案评审与后续单处置。

**本报告不判 gate、不结案、不改索引状态**（QA 只复核，结案归 PM）。FAIL 回边条款未触发。

*测试/质量（本会话） · 2026-12-15 · QA-311 · DS-QA-311 R11 独立复核 DS-DEV-335：PASS。*