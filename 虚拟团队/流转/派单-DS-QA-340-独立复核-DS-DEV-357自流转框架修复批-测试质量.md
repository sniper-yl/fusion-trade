# 复核单：DS-QA-340 · R11 独立复核 DS-DEV-357 自流转框架修复批

> **单号**：DS-QA-340｜**索引**：#697｜**派发回合**：PM-1567｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**纯文档/只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-357（#696）｜**交付件**：`交付-DS-DEV-357-自流转框架修复批-开发.md` + `patch-DS-DEV-357-…patch`
> **独立性要求（R11）**：独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。

> ### ⚠️ 落盘硬要求（PM-1564 教训，自本单起写进派单头）
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md`（首行 `# 复核报告：…`，`## §〇 结论` 写 `TBD`），**再开始跑探针**；
> 2. **每完成一项 C 判据就追加落盘一次**，禁止攒到最后一次性写；
> 3. **收尾三查后才允许回复**：①报告文件存在且非空；②`orchestrator/v1/sessions/qa/DONE_DS-QA-340.md` 已落（front-matter `stage: test`、`status: done`，**禁写 `done` 到 `stage`**）；③§〇 结论已填（非 TBD）。
> 4. 复核单为**唯一判据源**，报告必含 `## Evidence Matrix` 七列表格（E 项/命令/输出摘要/产物路径/mtime/size/MD5）。

---

## §一 复核对象与范围

| 项 | 内容 |
|---|---|
| 被复核单 | DS-DEV-357（自流转框架修复批 D1–D8） |
| 交付件 | `交付-DS-DEV-357-自流转框架修复批-开发.md`（MD5 由报告独立重算） |
| patch | `patch-DS-DEV-357-自流转框架修复批-开发.patch`，基线 `689d8be` |
| 回执 | `sessions/dev/DONE_DS-DEV-357.md`（`stage: dev`） |

## §二 判据 C1–C10

| # | 判据 | 复核方法（须独立执行） |
|---|---|---|
| C1 | 交付三件齐、MD5 与回执自述一致；patch 在 `689d8be` 干净 worktree `git apply --check` / `apply` rc=0 | 独立 `md5sum` + 独立 worktree（cwd 内执行） |
| C2 | **D1/C-2 隔离修复**：`tests/test_dev356_auto_flow.py` 已改合成 TID 或 rebind `orchestrator.TASKS/SESSIONS`；A/B 两轮真实卡 `sha256` **前后不变**、套件 rc=0 | 独立跑 A/B；**禁在主仓直接跑该套件**（除交付方声明已在主仓跑过且给出真实卡 sha 对比） |
| C3 | **D2/C-3 回执口径**：PENDING 模板渲染真实 `stage`；回执写 `done` 仍被 `stage_mismatch` 拒（口径未放松）；「报告在案无回执」只留痕不推进 | 自造探针 3 例 + 读模板实值 |
| C4 | **D3/C-4 守卫**：已有 DONE / claims 心跳新鲜 / 索引「暂缓」三守卫均 `skipped: guard` 零 spawn；正常路径不受影响 | 故障注入 4 例 + `state/wakeup.jsonl` 前后行 |
| C5 | **D4/C-5 指针兼容**：`复核单-<tid>-*.md` 兜底生效且优先级正确 | 自造探针 3 例（仅复核单/仅派单/并存） |
| C6 | **D5/C-6 落盘闸门**：无交付件或 <200B → `rejected_no_artifact` 且卡片不动；正常交付照收；oneshot 退出后 `state/oneshot/<tid>__<stage>.resp.md` 存在 | 探针 4 例 + 文件实测 |
| C7 | **D6/C-7 告警外发**：L3/L4 行转 alarm 一条、幂等 0 新增、L0–L2 不外发；`escalate()` 语义未改 | 探针 3 例 + `diff` 只读参照 `levels.py` |
| C8 | **D7/C-8 QA 交付件**：`accept_prefixes("QA")` 含 `复核报告-` 且优先；`ARTIFACT_GLOBS` 含 `复核报告-*`；指针件无报告仍判缺件；Evidence Matrix 校验未放宽 | 只读沙箱重放 #695/#689 两卡 + 占位件反例 |
| C9 | **D8/C-9 new_src**：他线未提交源码不阻断 close（警告）；本单漏 add 的 patch 文件仍硬失败 | 两条反例探针 |
| C10 | **零越权**：diff 域在 `orchestrator/v1/**` + `scripts/close_release.py` + `scripts/escalations_notify.py` + `scripts/dispatch_template.md` + `纲领/06`（仅示例行）；零 `data/` 写、零 `SL-*`、零纲领正文改、六词映射未动 | 独立核 patch 文件清单 + `git diff --stat`；对照 `纲领/VERSION.md` 指纹（`06` 只应因示例行变化，须给出前后 `sha256` 与「仅示例」证据） |

## §三 必含章节（报告须齐）

结论（PASS / FAIL / PASS_WITH_CAVEAT）· C1–C10 可复跑命令与输出 · 三必答声明（数据口径 / 指标来源 / 未成交·未执行记录）· `## Evidence Matrix` 七列（E1–E5 在位）· 未成交声明 · C1–C10 逐条 CAVEAT 登记与阻断性判定。

## §四 边界

- 禁改代码、禁写库、禁 `git add`/commit/push；禁碰 `SL-*`；禁消耗 R3；禁改索引/台账/交付件正文；
- **禁在主仓工作区跑会写真实卡的套件**（C2 须用隔离 worktree；D1 修好后仍要核真实卡 sha 不变）；
- 报告落点：`虚拟团队/流转/复核报告-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md`；
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-QA-340.md`（`stage: test`）；**不代写** `DONE_DS-DEV-357.md`。

## §五 基线

- 工作区 `/home/super/workbuddy/fusion-trade`；基线 commit `689d8be`（若交付方以更新 commit 为基线，报告须写实并说明）；
- 取证物建议落 `/tmp/qa340r/`。

*PM · 2026-12-23 · PM-1567 · 派 R11 独立复核 DS-DEV-357（C1–C10，含落盘硬要求）*