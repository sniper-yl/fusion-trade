# 派单 · DS-DEV-083 · v1 骨架免 R11 单闭环通道（sign r11 豁免直进 test-review）

- **单号**：DS-DEV-083（系统线·开发段）｜**索引**：#599｜**立单回合**：PM-1163｜**结案预取**：PM-1164｜**R11 预取**：DS-QA-244
- **归属线**：协调线（PM 派发）→ 开发承接
- **性质**：骨架代码改动（sign 通道）——按 05 §四 表第一行「有代码改动必派 R11」，本单**走全链复核**，验证修复本身
- **依据**：用户 2026-12-08 裁决（item「DS-DEV-082」轮内）：「立骨架小单修通道，082 随后借新通道闭环。复用 read③ 已有的 r11_exempt 关键词判定，命中即从签字直进待结案、不投 QA。验收用端到端判据……修骨架这单按 05 §四 走全链复核」；缺口实证：DS-DEV-082 停 pm-review/r11 子步（sign r11 强制投 QA PENDING、close 只认 test-review 态、05 §四 禁免复核单出复核件，两头堵死）

## §一 修法方向（用户裁定口径，实现细节归你）

在 `orchestrator.py` cmd_sign 的 r11 分支（现 L503 起）入口加豁免判定：

1. **判定复用**：`three_read.r11_exempt(idx, tid)`（read③ 已在用的同一函数，判据=单号段 DS-AR- 前缀 或 索引备注命中免复核关键词）；`idx` 用 `three_read.read_index(task["index_row"], tid)` 取——**不新造判据、不新增关键词**
2. **命中路径**：卡片直接 `move_task(tid, "test-review", ...)`（事件名自定，如 `pm_r11_exempt`），`set_fields={"pm_step": None}`；**不**生成 `state/todo/R11_*.md`、**不** `ensure_pending`（零 QA PENDING）；打印明示「免复核命中（依据）→ test-review，可签 close」
3. **未命中路径**：现行为一字不改（todo 卡 + 转 test + 投 QA PENDING）
4. 零触碰：accept/review/close 分支、advance 状态机、三读、read③ 豁免逻辑本身、sign_gate

## §二 判据（E2E 为主，全部机械可验）

| # | 判据 | 验证 |
|---|---|---|
| J1 | **E2E 正向（用户裁定主判据）**：测试样例单（`--index-override`/`--ledger-override`/`--flow-override` 或沙箱副本）备注带免复核关键词（如「不派 R11」），走真入口 sign accept → review → r11：r11 后卡片态=**test-review**、无 `R11_*.md` todo、无 QA PENDING 文件；随后 sign close → done=结案 | 全程零 `复核单-*`/`复核报告-*` 件、零 QA PENDING |
| J2 | **E2E 负向（现行为不回归）**：备注无免复核关键词的样例单，sign r11 后仍走老路（todo 卡生成、转 test、投 QA PENDING） | 与修复前行为逐字段一致 |
| J3 | **红绿双向**：HEAD 版（修复前）跑 J1 场景必翻红（卡片停 test 等 QA DONE / close 被拒「不在闸门态」）；修复版全绿 | 两份日志在取证目录 |
| J4 | **真单借道**：修复入库后（PM 操作，你不用做）DS-DEV-082 能 sign close——你的 E2E 用样例单等价覆盖即可，**不得**动实盘 082 | 实盘 tasks/ 零写入（测试用 override） |
| J5 | **零越权**：diff 面 = orchestrator.py r11 分支 + 新增测试文件；`git diff --stat` 无其他文件；未 commit/push | diff 核 |

## §三 边界（越界即 FAIL）

1. 只动 `orchestrator/v1/orchestrator.py`（r11 分支）+ 新增测试文件（建议 `tests/test_r11_exempt_channel_083.py`）+ 本单交付件；sign_gate/three_read/advance 零改动
2. 不动实盘任务卡/状态目录（E2E 一律样例单或沙箱副本）；DS-DEV-082 冻结不动
3. 不顺手修：QA DONE 收集窗口缺口、board hold 陈旧显示等已知挂账不属本单
4. 仓库内可跑 v1 单测（沙箱禁令已解除）；回归须含 079/081/082 相关既有测试套（现全量约 100+ 测）
5. 不 commit/push（PM 结案后合并提交）

## §四 交付物

- `交付-DS-DEV-083-v1骨架免R11单闭环通道-开发.md` 落 `虚拟团队/流转/`，三必答齐全（`validate_deliverable(role='DE')=(True,[])`）；正文含 J1~J5 落点与红绿双向日志摘录
- 取证 `data/dsdev083/`（不入 git）
- DONE：等 PM 推卡投 PENDING 后由你的会话自落 `sessions/dev/DONE_DS-DEV-083.md`（front-matter `task_id: DS-DEV-083 / stage: dev / role: dev`）——照 081/082 流程，不在 check 态抢落

## §五 角色提示词（PM-032 强制附）

你是 FusionTrader 的开发，工作区 = 仓库根 `/home/super/workbuddy/fusion-trade`，所有路径相对仓库根，禁止到仓库外读写。本单是骨架 sign 通道的最小改动：判据见 §二（E2E 双向为主），边界见 §三（实盘零触碰），越界即返工。改完不 commit，DONE 等 PENDING。

---

*项目经理（PM） · 2026-12-08 · PM-1163 · DS-DEV-083 立单派发（免 R11 闭环通道，全链复核验证修复本身）*
