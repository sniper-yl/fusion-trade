# 派单：DS-QA-318 · R11 独立复核 DS-DEV-341（wakeup QA 阶段投递指针按 stage 选择）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-318（R11 预取；复核对象 DS-DEV-341，索引 #667）
**R11 类型**：R11 独立复核（投递路由代码 + 回归测试）
**上游**：DS-DEV-341 dev 阶段 14:10:20 自动投递 → 14:22 DONE 自动落盘 → 14:25 advance 自动收取 → PM 受理/粗评通过（PM-1442）

## 一、复核对象与 PM 自查结论

- 交付件：`虚拟团队/流转/交付-DS-DEV-341-QA阶段投递指针按stage选择-开发.md`（含 `## Evidence Matrix` 七列 E1–E5）
- patch：`虚拟团队/流转/patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch`（MD5 `2f21340e5156f884ac7a72f1463de6b9`，SHA256 `ac45675cbce74635971a9b9fad3b978a96ed95d890e895d2a403f252e4d0a0b0`）
- 基线 commit：`cb58091`
- PM 粗评：PASS。独立临时 worktree `/tmp/d341-pm` 应用 patch（`git apply --check` rc=0）后 `test_wakeup_pointer_stage.py + test_wakeup.py` = **27 passed**；改动面仅 `pointer_for()` 签名/函数体与调用点传 `stage` + 新测试文件，未碰 `STATE_ROLE` / `resolve_role` / `HOLD_TYPES` / `PUSH_TYPES` / 退避参数。

## 二、判据（必须逐条亲自取证，禁照抄 PM 结论）

- **E1** patch 完整性：交付件声明 MD5/SHA256 与实测一致；`git apply --check` 在干净 cb58091 worktree 通过。
- **E2** `pointer_for(task_id, stage="test")` 在存在 `虚拟团队/流转/派单-DS-DEV-341-R11-*.md` 时排序末项命中该文件；`stage=None` 与 `stage="dev"` 行为与基线一致（不回归 dev 投递）。
- **E3** 回归测试：新增 `orchestrator/v1/tests/test_wakeup_pointer_stage.py` 至少覆盖「test 命中 R11 件」「无 R11 件回退通用 glob」「dev 阶段不误选」，且红→绿有效（HEAD 基线下新测试失败、应用 patch 后通过）。
- **E4** 全量测试：`orchestrator/v1/tests` 全量跑，零新增红；既有 ambient 红须列明并证明 pre-341 同现。
- **E5** 边界：禁改 `STATE_ROLE`/`resolve_role`/`HOLD_TYPES`/`PUSH_TYPES`/退避参数；若有改动判 FAIL。
- **E6** 证据矩阵：交付件 `## Evidence Matrix` 七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）实测值与磁盘一致。

## 三、交付物（必须由 QA 会话亲自落盘）

1. 复核报告：`虚拟团队/流转/复核报告-DS-QA-318-独立复核-DS-DEV-341-测试质量.md`
   - 开头写明「复核人角色：测试/质量」「产出会话：QA 独立会话（session/send 自动投递）」
   - 结论 `PASS` 或 `FAIL`；每条判据 E1–E6 附命令 + 输出摘要 + 产物路径。
2. DONE 回执：`orchestrator/v1/sessions/qa/DONE_DS-DEV-341.md`
   - frontmatter 必含：`task_id: DS-DEV-341`、`role: qa`、`stage: test`、`line: DS`、`index_row: 667`、`status: delivered`、`r11: applicable`、`pending_epoch`（取 `orchestrator/v1/tasks/test/DS-DEV-341.json` 的 `pending_at.test`）、`patch_md5`/`patch_sha256`（同交付件）、`tests`（实测摘要）。
   - 正文写明复核报告路径与 PASS/FAIL 结论。

## 四、硬约束

- **PM 不得代写**复核报告或 DONE 回执；本单要证成的正是 QA 会话经 wakeup 自动投递后自行完成复核。PM 代写即视为闭环造假，判 FAIL。
- 只读生产库；临时验证 worktree 放 `/tmp`，结案前清理（不删 PM 主仓文件）。
- 禁 `git add .` / `git add -A`；禁改台账/索引状态列（由 PM 走 `sign` 统一推进）。
- 不复制生产库；如需数据库只读 URI。
- 遇事先检索后裁决，结论附证据链；查不到标「未查证·待核」并升级。

## 五、会话提示词（派单状态：DS-QA-318 · 承接角色 测试质量 · 提示词已附）

```
你是 FusionTrader 的 <测试质量>。
工作区 = 仓库根 /home/super/workbuddy/fusion-trade，所有路径相对仓库根，禁止到仓库外读写（临时验证 worktree 只放 /tmp）。
开工第一件事，按顺序读完再答，这些是唯一权威、本提示词只是索引：
  1. AGENTS.md（正文末尾 R7 更正注记口径优先于正文）
  2. 虚拟团队/纲领/00-术语表.md
  3. 虚拟团队/纲领/01-状态与流程定义.md
  4. 虚拟团队/纲领/05-公共条款.md
  5. 虚拟团队/agents/测试质量.md（你的完整角色定义）
  6. 虚拟团队/流转/00-任务闭环索引.md 两块任务表，只读、只改本线
  7. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读）
  8. 校验纲领版本：cd 虚拟团队/纲领 && sha256sum *.md，与 VERSION.md 指纹清单逐行比对
本单任务：按 `虚拟团队/流转/派单-DS-DEV-341-R11-独立复核-测试质量.md` §二 逐条独立取证，亲自落 §三 两件交付物；PM 不得代写。每回合产出后等用户点名，不自行派单/判 gate/改台账索引。
```

---
> **派发时间**：2026-12-17 14:30　**台账回合**：PM-1442　**派发状态**：已派发（wakeup stage=test 自动投递本件）
