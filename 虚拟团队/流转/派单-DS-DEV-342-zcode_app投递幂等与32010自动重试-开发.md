# 派单：DS-DEV-342 · zcode_app 投递可靠性收尾（-32010 自动重试 + 发送端幂等去重）

> **单号**：DS-DEV-342
> **索引**：#668
> **台账回合**：PM-1448
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-17　**优先级**：P1（自动闭环投递可靠性收尾；不修则 QA/test 阶段偶发 -32010 静默转文件队列、重复投递，闭环不稳）
> **来源**：DS-DEV-341 闭环取证暴露两处宿主投递缺陷（PM-1445 台账 + PM-1447 提交 message 均留档）
> **R11 适用**：是（zcode_app 投递路由代码 + 回归测试）→ **R11 预取 DS-QA-319**
> **📌 提示词见会话正文**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-17 |
| 读索引实行 | 系统线最高 #667 DS-DEV-341 已结案；#668 为新建行，无同主题在办单 | PM / 2026-12-17 |
| 读台账最新回合 | PM-1447（单读重构入库）为最新；本单起 PM-1448 | PM / 2026-12-17 |
| 读交付件 mtime | 新单无交付件；病灶 `orchestrator/v1/adapters/zcode_app.py` 已在 PM-1447 入库（HEAD 0deb2ab） | PM / 2026-12-17 |
| pre_dispatch_check | 已通过（人工确认三源一致，2026-12-17 15:50） | PM / 2026-12-17 |

---

## §一 故障定位（PM 实测证据，逐条给行号/输出）

### 缺陷①：`session/send` 返 -32010 时无自动重试

- **现象**：DS-DEV-341 test 阶段投递 QA 会话时，`session/send` 返回
  `-32010: A prompt is already running for this session`（QA 会话有在途回合），
  适配器仅记 `retryable=True` 后降级到下一适配器（fs_queue 文件队列），**未尝试
  lifecycle restart + 重投一次**，致该次 wakeup 投递「看似成功（转文件队列）实则未
  真实唤醒」，QA 需靠重复 input 二次 promoted 才推进（见缺陷②）。
- **根因**：`orchestrator/v1/adapters/zcode_app.py` `_deliver_via_host` 的
  `session/send` 分支（约 L774–L807）：`client.request("session/send", ...)` 抛
  `_ProtocolError` 时，`_is_session_not_found(err)` 为 False → 落入通用 except，
  返回 `DeliveryResult(ok=False, retryable=True, turn_state="pending")`，**无 -32010
  专门分支、无 lifecycle restart 重试**。
- **判据**：wakeup.jsonl / sessions 投递日志中 341 test 阶段 3 次 -32010（PM-1444
  台账留档）。

### 缺陷②：同 input 二次 promoted 致重复投递

- **现象**：QA 会话 `~/.zcode/cli/db` 的 `session_input` 表中同一 340 content 的
  input 被 promoted 两次（promoted_sequence 1 与 3），导致 QA 拿到重复 prompt、
  自完成一次 R11 后又被重复 340 content 触发（341 test 阶段「执行」实为 340
  重复 input 触发，非 341 自身 test 投递，PM-1444 留档）。
- **根因**：zcode 服务端行为（同 input 二次 promoted）在仓库外，**本仓不修服务端**；
  本单只修**发送端幂等**——同一 `(role, task_id, content 指纹)` 已成功投递后，
  再次投递相同 content 应跳过（返回 `ok=True, skipped_duplicate=True`），避免重复
  触发同一 prompt。
- **判据**：`~/.zcode/cli/db/db.sqlite` `session_input` 表 340 两条 promoted 记录
  （PM-1444 留档）。

---

## §二 修复要求（dev 按此实现，禁放宽 gate）

1. **缺陷① -32010 自动重试**：`_deliver_via_host` 的 `session/send` 捕获
   `_ProtocolError`，若错误码为 -32010（prompt already running），执行一次
   `session/lifecycle/restart` 后**重投一次** `session/send`；仍失败才降级
   `retryable=True` → fs_queue。**禁置假 accepted / 禁放宽 fail-closed gate**。
   重试有界（最多 1 次），避免无限循环。
2. **缺陷② 发送端幂等**：投递前按 `(role, task_id, sha256(content))` 查最近成功
   投递指纹；命中相同指纹 → 返回 `DeliveryResult(ok=True, skipped_duplicate=True,
   detail=...)`，**不再发 session/send**。指纹存储走只读可持久的小状态文件（禁写生产库、
   禁全表扫分钟线库）。
3. 两处改动**各自可独立测试**；新增回归测试覆盖：① -32010 → restart+重投成功 /
   重试后仍失败降级；② 同 content 二次投递 skipped_duplicate、不同 content 正常投。

---

## §三 交付物（dev 亲落，禁 PM 代写）

1. 交付件：`流转/交付-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.md`（含
   `## Evidence Matrix` 七列 E1–E5，E 项列只放裸标号 `E1`…说明移命令/输出摘要列）。
2. patch：`流转/patch-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.patch`
   （附 MD5 + SHA256）。
3. 落 `## 回合 DEV-xxx` 台账交付回合。

---

## §四 提示词（派单时按 `纲领/05-公共条款.md` §一 五要素附会话正文）

> PM 不得代写 QA 报告或 DONE；R11 预取 DS-QA-319，test 阶段 QA 会话自落复核报告 +
> DONE，PM 零代写。dev 每回合产出后等用户点名，不自行派单/判 gate/改台账索引。
