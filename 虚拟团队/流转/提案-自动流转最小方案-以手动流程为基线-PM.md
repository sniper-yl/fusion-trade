# 提案｜自动流转改造 · 最小方案（以手动流程为基线）

> **提案方**：项目经理（本会话，2026-12-22/23）｜**裁定方**：架构
> **前提（用户 2026-12-22 定调）**：**手动模式已能保证任务单从派单走到结案**（当日 8 张卡全走通，六词/R11/三读/裁定均无需改动）。自动流转的唯一目标 = **把「人推下一步」换成「机器推下一步」**，不重做流程、不改判定、不简化制度。
> **用户 2026-12-23 追加要求**：动手前把每个细节想清楚，避免「遇到问题再打补丁」。本方案据此把所有交互细节定死。

---

## 一、基线：手动模式每一步是谁在做

| 步骤 | 现在谁做 | 自动流转后谁做 | 变/不变 |
|---|---|---|---|
| 1 派单 | PM（`create`+派单+提示词） | PM | 不变 |
| 2 触发下游开工 | **人**（角色窗口输入「去读新任务并执行」） | **骨架唤醒 + 角色自取** | **唯一要改的一步** |
| 3 下游执行 | 下游角色 | 下游角色 | 不变 |
| 4 落 DONE | 下游角色自己 | 下游角色 | 不变 |
| 5 收 DONE 推卡 | 骨架 `advance` cron | 骨架 `advance` cron | 不变（已自动） |
| 6 实质判定 | 下游角色（QA 复评/PM 粗评） | 下游角色 | 不变（不外包） |
| 7 结构退回 | 下游角色（`sign --back-to`） | 下游角色 | 不变 |
| 8 结案评审 | PM（写裁定、推索引结案） | PM | 不变 |

**结论：只有第 2 步靠人。其余 7 步全部已自动或本就归角色。**

## 二、现状机制盘点（已有什么 · 不动什么）

| 机制 | 位置 | 现状 | 本方案处置 |
|---|---|---|---|
| 卡片状态机 | `tasks/<stage>/<tid>.json` | 唯一事实源，`advance` 推卡 | **不动** |
| PENDING 队列 | `sessions/<role>/PENDING_<tid>.md` | 骨架写；含 task_id/stage/role/created_at，**无派单路径** | **补 dispatch 字段** |
| DONE 回执 | `sessions/<role>/DONE_<tid>.md` | 角色写；`done_receipt` 复合键判定 | **不动** |
| `advance` 收卡 | cron 每 5 min | 收 DONE → 推卡 → 写下阶段 PENDING → hold 检测 | **不动**（仅去掉投递调用） |
| `pending_at` 登记 | task json | 记 PENDING 何时写 | **不动** |
| `sign --back-to` | 闸门 | 下游判不合格 → 退回 | **不动** |
| 常驻通道 | `zcode_app`（resident host + JSON-RPC `session/send`） | 能往活会话推内容；历史有 `resident_deactivated` | **用作唤醒通道** |
| `cmd_pending` | orchestrator | 手工登记 PENDING（幂等） | **复用为自取登记** |

## 三、完整设计（逐细节定死）

### 3.1 任务发现：角色去哪找活

**定死**：角色会话**只扫自己的 `sessions/<role>/PENDING_*.md`**，不扫流转目录。
- 理由：PENDING 是骨架维护的权威「你有活」标记；流转目录的派单文件有历史残留、跨角色、已结案件，扫它会误取。
- PENDING 与派单的关联：PENDING front-matter **新增 `dispatch:` 字段**（派单文件路径），由 `ensure_pending` 写入。骨架按命名约定 `派单-<TID>-*.md` 在流转目录解析；解析不到则记 `dispatch: 待补` 并报警（不阻塞投递）。

### 3.2 认领与防抢

**定死**：`state/claims/<ROLE>__<TID>.json` 原子创建（`O_CREAT|O_EXCL`）。
- 内容：`{role, task_id, stage, session_id, claimed_at, dispatch_path}`。
- **已存在且未过期**（`now - claimed_at < 2h`）→ 跳过取下一张；**已过期** → 可被抢占（抢占时追加一条 `claim_preempted` 事件留痕，不静默覆盖）。
- **销 claim 时机**：DONE 落盘即视为完成，claim 由 `advance` 收取时删除；角色也可显式 `release`。
- **为什么不用索引状态做认领**：索引状态列按 `纲领/08` 是 PM/守门人专属写入权，骨架与角色不得写；认领必须用独立机制。

### 3.3 角色自取协议（逐步定死）

角色会话收到「取任务」触发后，按此协议执行：

1. **扫队列**：列出 `sessions/<role>/PENDING_*.md`，按 `created_at` 升序。
2. **过滤**：跳过已有对应 `DONE_<tid>.md` 的（已完成）、跳过已被新鲜 claim 占的。
3. **认领**：对最旧一张未认领的，原子建 claim；失败（被抢）→ 取下一张。
4. **读派单**：从 claim 的 `dispatch_path` 读派单全文，按其 §一判据/§四交付要求执行。
5. **执行**：产出交付件 + 按派单要求落 `sessions/<role>/DONE_<tid>.md`（front-matter 必含 `task_id`/`role`）。
6. **销 claim**：DONE 落盘后删除 claim。
7. **回报**：向用户报「已取 <TID>，交付件 <路径>，DONE 已落」。
8. **无任务**：报「无待办，待命」，**不循环轮询**（待命即结束本回合）。

**关键**：协议是**一次性的**——取一张、做一张、报一张。不做成常驻死循环（常驻会话本就无法自触发，死循环无意义）。

### 3.4 触发机制（唤醒）——本方案唯一未定机制

**问题**：常驻会话是被动等消息的，队列里有活不会自己醒。

**候选方案**（待架构裁定，按推荐排序）：

| 方案 | 机制 | 优点 | 风险 |
|---|---|---|---|
| **A. 骨架经常驻通道推送（推荐）** | `wakeup` 检测到「有 PENDING 无活进程」→ 经 `zcode_app` 的 `session/send` 向角色常驻会话发「取任务」唤醒 | 复用现有常驻通道与 `agents.yaml` 的 `session:` 配置；spawn 族故障消失 | `resident_deactivated(-32004)` 历史问题；需兜底 |
| B. 常驻会话轮询待转发清单 | 会话内起后台 watcher 定期查队列 | 不依赖骨架推送 | ZCode 会话是回合制，后台进程喂不回模型，**不可行** |
| C. 复用 `fs_queue` 补消费者 | 给 `fs_queue` 写消费者 | 现成指针文件 | 需新建消费者机制，工作量大 |

**推荐 A**。配套兜底：`session/send` 返回 `sessionNotFound` 或 `resident_deactivated` → 降级回 `zcode_oneshot`（spawn）投一次，并登记观察项。即 **A 为主、oneshot 为降级备份**，不是二选一。

### 3.5 完成与推卡（不动，仅确认）

- 角色落 DONE → `advance` cron（5 min）收 DONE → 推卡到下一阶段（`NEXT_AFTER_DONE_RECEIPT`：check/dev→pm-review，test→test-review）→ 为下一阶段写新 PENDING。
- **本方案只删 `advance` 里的投递调用**（不再 spawn），收卡/推卡/hold 检测全保留。

### 3.6 判定与退回（不动）

- **实质判定**（数字对错、R11 结论、放行）归下游角色，机器不参与。
- **结构退回**：交付缺章节/缺件 → 下游角色 `sign --back-to` 退回上游补齐（骨架已有，`reject_back_to_dev`）。

### 3.7 异常处理（定死）

| 异常 | 处置 |
|---|---|
| 角色会话中途死 | claim 超 2h 过期 → 下一轮可被抢占重取（留 `claim_preempted` 痕） |
| 落了 DONE 但无交付件 | `advance` 收卡时结构校验（文件存在+mtime）→ 不合格退回（不自动放行） |
| 常驻会话被服务端杀 | `session/send` 失败 → 降级 oneshot 投一次 + 登记观察项 |
| 两个窗口同角色 | claims 互斥，后到的跳过 |
| PENDING 有但派单解析不到 | 记 `dispatch: 待补` + 报警，不阻塞；PM 补路径后重取 |

## 四、最小改动清单

| 改动 | 文件 | 量 |
|---|---|---|
| PENDING 增 `dispatch:` 字段 | `orchestrator.py` `ensure_pending` | 小 |
| 自取协议 + claims | 新增 `state/claims/` + 取任务命令（复用 `cmd_pending`） | 中 |
| `wakeup` spawn 分支 → 常驻推送 + 降级 | `wakeup.py` | 中 |
| `advance` 去投递调用 | `orchestrator.py` | 小 |
| 状态机/六词/R11/三读/`sign`/索引语义 | — | **零改动** |

## 五、验收判据

改造后跑一张**新单全链路**（派单 → 骨架唤醒 → 角色自取 → 交付 → DONE → advance 推卡 → 角色判定 → PM 结案），要求：
1. 全链路除「PM 派单」与「PM 结案评审」外**无人工触发**；
2. 卡片状态与索引状态全程一致（无 drift hold）；
3. 结构退回路径可用（交一份缺章节报告 → 被退回补齐）；
4. 常驻通道失败时能降级 oneshot 且登记观察项。

## 六、待架构裁定

| # | 事项 | 裁定方 |
|---|---|---|
| 1 | 触发机制选 A（常驻推送+oneshot 降级）还是 B/C | 架构 |
| 2 | claims 过期时间（建议 2h）与抢占留痕规则 | 架构 |
| 3 | PENDING 增 `dispatch:` 字段的派单路径解析约定 | 架构/PM |
| 4 | 本单是否收编观察项 ①~⑧ | 架构/PM |

---

*PM · 2026-12-23 · 提案（非裁定）· 供架构审议*