# 派单：DS-QA-320 · R11 独立复核 DS-DEV-343（自动闭环投递全链路可靠性）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-320（R11 预取；复核对象 DS-DEV-343，索引 #669）
**R11 类型**：R11 独立复核（投递路由/完成契约/重试幂等代码 + 回归测试）
**上游**：DS-DEV-343 dev 阶段 19:51 自动投递 → 20:42 DONE 自动落盘 → PM 受理/粗评通过（PM-1452）

## 一、复核对象与 PM 自查结论

- 交付件：`虚拟团队/流转/交付-DS-DEV-343-自动闭环投递全链路可靠性-开发.md`（含 `## Evidence Matrix`，E 项列为裸标签 E1–E5）
- patch：`虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch`（1188 行 / 6 文件）
  - MD5 `f57b40ca5f7b0867c55405efb4d03aa1`
  - SHA256 `d20f4fff70305ab5aaa1ff20902acaccc37bda6453b4c8a615bbccc247765943`
- 基线 commit：`be206f2`
- **纳入的既有交付**：DS-DEV-342 dev 交付（`交付/patch-DS-DEV-342-...`、`DONE_DS-DEV-342.md`、台账 DEV-090）随本单统一交付面复核；342 原预取 DS-QA-319 作废。
- PM 粗评：**PASS**（PM-1452）。独立 worktree `/tmp/d343-pm` apply patch 后：
  - 红基线（HEAD 旧签名 + 新测试）：`test_wakeup_completion_contract.py` **8 failed / 7 ambient passed**（TestResolveRoleRouting / TestDoneFileCompletion / TestParkedExit / TestWallClockTimeout 全红）
  - patch 后：`test_wakeup_completion_contract.py + test_zcode_app_delivery_idempotency.py + test_wakeup.py + test_wakeup_pointer_stage.py` = **70 passed**，ambient 不增
  - 哈希实测与声明一致（MD5/SHA256）

## 二、复核要点（逐条独立取证，禁采信 dev/PM 自述）

1. **① 完成契约**：`wakeup.py` 中 DONE 文件是否为唯一完成判据；`turn_state` 是否降级为提示（不再用于完成判定）；墙钟超时 + DONE 轮询回收是否落地。重点：`accepted` 不得再被当成完成。
2. **② 投递路由**：`resolve_role` 映射是否与卡阶段目录对齐；DE-296 式误投（role=DE 投 dev）是否消除；各 stage→目录对应表是否正确。
3. **③ parked 出口**：`max_wakes` 升级后是否不再 `continue` 永久 parked；改墙钟重投是否与退避计数分离（DS-DEV-337 T2 语义保持）。
4. **④ 342 并入**：`_send_with_32010_retry` + dedup family 是否在统一交付面内；`skipped_duplicate` 回执是否正确（不误抑制合法补投）。
5. **fail-closed 不放宽**：`sign`/`three_read` 的 gate 不得因本单变松；DONE 判据是「加持久路径」不是「去门槛」。
6. **无第三套完成口径**：不得引入 `adj_factor`/`level_tag` 式的第三种状态机。

## 三、交付物（QA 自己落，PM 不代写）

1. `虚拟团队/流转/复核报告-DS-QA-320-R11独立复核DS-DEV-343-测试质量.md`（含 Evidence Matrix，E 项列裸标签）
2. `sessions/qa/DONE_DS-QA-320.md`（front-matter 必含 `task_id` / `role: qa`）

## 四、提示词（五要素，派单时附会话正文）

```
你是 FusionTrader 的测试质量（QA）。
工作区 = 仓库根 /home/super/workbuddy/fusion-trade，路径相对仓库根，禁止到仓库外读写。
开工第一件事，按顺序读完再答，这些是唯一权威、本提示词只是索引：
  1. AGENTS.md（正文末尾 R7 更正注记口径优先于正文）
  2. 虚拟团队/纲领/00-术语表.md
  3. 虚拟团队/纲领/01-状态与流程定义.md
  4. 虚拟团队/纲领/05-公共条款.md
  5. 虚拟团队/agents/qa.md（你的完整角色定义）
  6. 虚拟团队/流转/00-任务闭环索引.md 两块任务表（只读、只改本线）
  7. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读）
  8. 校验纲领版本：cd 虚拟团队/纲领 && sha256sum *.md，与 VERSION.md 指纹清单逐行比对
本单任务：按 `虚拟团队/流转/派单-DS-DEV-343-R11-独立复核-测试质量.md` §二 逐条独立取证，亲自落 §三 两件交付物；PM 不得代写。每回合产出后等用户点名，不自行派单/判 gate/改台账索引。
```

---
> **派发时间**：2026-12-17　**台账回合**：PM-1453　**派发状态**：已派发（wakeup stage=test 自动投递本件）
