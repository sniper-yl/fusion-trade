# 派单：DS-DEV-302 · 证据闸门硬校验（sign_gate / close 纳入证据矩阵校验）

> **单号**：DS-DEV-302｜**索引**：#626｜**立单回合**：PM-1329｜**结案预取**：PM-1330
> **派发角色**：PM｜**承接角色**：测试质量
> **任务性质**：结构约束立单（非 UI 单），沿用已固化六条默认派单约束｜**优先级**：P1｜**立单时间**：2026-12-12
> **上游来源**：草案-六条默认派单约束固化-2026-12-12-PM.md §四（立项建议），试点 DS-DEV-300/301 已验证机制有效。

## §零 前置状态核实（PM 实查）
- 主仓 HEAD：`32dc6e68`（gitea master 已同步，DS-DEV-301 结案批已提交）。
- 索引末行 #625 DS-DEV-301=结案；#624/#620/#621/#622=结案；#409=暂缓（唯一未结案）；无已派发/执行中开发单。
- DS-DEV 最大=302 → 本单取 #626；系统线索引最大行=#625 → 本单取 #626；R11 预取 **DS-QA-276**；结案预取 **PM-1330**。
- 现状实查（代码/库，非口述）：
  - `orchestrator/v1/orchestrator.py` L436 `validate_deliverable_head` 已存在，L145 `sign_gate` 有注释提到“证据在场由其它闸门处理”但未实现校验逻辑。
  - `orchestrator/v1/sign_gate.py` 现有签字路径，无证据矩阵校验。
  - `data/fusiontrader.db` 表 `selection_results` 467 行、`daily_market_cap` 14,280,227 行、`stock_daily` 14,321,856 行，均为只读模式。
  - 试点 DS-DEV-300/301 六条默认约束已落盘（派单/交付/粗评/复核报告/索引/流水/台账），且已提交 gitea master。
- 冲突判定：#620/#621/#622/#624/#625 均已结案入库，无并行在途；本单仅涉及 orchestrator/v1 两个文件 + 交付/流转文档，不触达前端视图、data/ 库文件、orchestrator scripts/。

## §一 目标（用户可见）
- 立骨架单 DS-DEV-302 / #626，目标是把「必须自己跑」从靠自觉升级为不可绕过的闸门——交付件/复核报告缺「可复跑证据块」→ close/签字闸门结构上拒绝，不再靠人工判断是否真跑。

## §二 范围（白名单 / 禁止项）
**允许改动（仅此 3 个文件 + 交付/流转证据）：**
1. `orchestrator/v1/orchestrator.py` — 新增 `validate_evidence_matrix(path) → (bool, list)`，与既有 `validate_deliverable_head`（L436）并列；在 `cmd_close`（L585-587 区）调用。
2. `orchestrator/v1/sign_gate.py` — 签字/结案路径纳入证据校验（承接 L145 注释的缺口），在 `sign_gate` 签字前插入 `validate_evidence_matrix` 调用，返回 `blocking`。
3. 交付件/复核报告模板更新（见 §三）。

**禁止：**
- 修改 `find_deliverable` 返回语义（L456，DS-DEV-299 已定，不可动）；
- 修改 `validate_deliverable_head` 既有首行语义；改 `cmd_sign --step accept` 的交付件 glob 只认 `交付-*.md` 架构线 `裁定-*.md` 必被拒（由 DS-DEV-079 承接）；
- `git add .` / `git add -A` / commit / push（仅 PM 逐文件 `git add` 并提交）；
- 开发/QA 不 commit/push，不 `git add .`/`-A`；仅 PM 逐文件 `git add` 并提交；
- 新增依赖、采集脚本、schema 变更、写库语句；
- 修改 `state/`、`tasks/`、`sessions/` 等运行态目录。

## §三 交付要求（含交付面硬要求）
1. 交付件：`虚拟团队/流转/交付-DS-DEV-302-证据闸门硬校验-开发.md`（**必须落 PM 主仓 `虚拟团队/流转/`**）。首行必须 `# 交付：DS-DEV-302`。
2. 三必答齐全：数据口径声明 / 指标来源声明 / 未成交未执行记录（含「本单仅读 orchestrator/v1 源码，不写库/不改 DB/空态诚实」）。
3. 取证（原始证据）：`validate_evidence_matrix` 校验逻辑伪码 + 单测例（`tests/` 下对应测试文件）原始输出；改动文件 `git diff --stat` 与关键 hunk；evidence 文件路径 + mtime + size + MD5。
4. 回归底线：不破坏 `find_deliverable` 返回语义（DS-DEV-299 已定）；不让存量已结案单变红（只对新单/未结单生效，按 mtime 或单号阈值豁免历史）；`mode=ro`+`query_only` 未被破坏；diff 仅命中声明文件；R-C1 未破；其他已结 D1 区域未被改动。
5. 自检：确认未触达禁止目录/文件；确认无写库语句；确认空态诚实；确认 `mode=ro`+`query_only`。
6. **硬要求（2026-12-12 业主裁定）**：开发/QA 产出（代码 patch/交付件/复核报告/取证）须同批导出到 PM 可读落点（PM 主仓 `虚拟团队/流转/`）；**未导出=未交付，PM 未读到原件不得粗评/签字/close/入库**。QA PASS ≠ PM 粗评 ≠ 入库。开发/QA 不 commit/push，不 `git add .`/`-A`；仅 PM 逐文件 `git add` 并提交。

## §四 验收口径（E1-E5，开发自检+QA复核均须对照）
- **E1**：`validate_evidence_matrix` 校验逻辑（伪码/单测）可复现；缺证据块 → `blocking=True`（沙箱复现）。
- **E2**：有合规证据块 → 放行。
- **E3**：证据块引用不存在的行号/符号 → `blocking`。
- **E4**：存量已结案单批量重跑 → 零变红（回归保护，按 mtime 或单号阈值豁免）。
- **E5**：orchestrator 全量单测绿（沙箱，不在仓库内跑）。

## §五 影响面与冲突核对
- **#620 DS-DEV-296（结案）**：DashboardView sectorQuad；与本单无文件交集（本单仅 orchestrator/v1/orchestrator.py + sign_gate.py）。
- **#621 DS-DEV-297（结案）**：DashboardView 动量表；无交集。
- **#622 DS-DEV-298（结案）**：WatchView 因子表现表；无交集。
- **#624 DS-DEV-300（结案）**：WatchView cmp 区批次对比；无交集。
- **#625 DS-DEV-301（结案）**：WatchView top 区量比/换手；无交集。
- **#409 SL-AR-006-OOS-FULL-R（暂缓）**：策略线/架构判定窗口，无代码文件交集。
- 其他：索引无已派发/执行中开发单。本单与 D1-E/F/G/H 无文件交集。

## §六 PM 交付（回执给我/业主）
- 新单号 + 派单文件路径
- 影响面清单与冲突核对结论
- 试点约束、验收口径已写入任务单（逐条对勾）
- R11 适用预取 DS-QA-276；结案预取 PM-1330

## §七 派单默认约束对勾（逐条）
- [x] 约束 1：影响面声明已写入派单 §二 + 交付件开头
- [x] 约束 2：交付件首行 `# 交付：DS-DEV-302` 合规，diff 可定位
- [x] 约束 3：粗评 PM 实跑出证据
- [x] 约束 4：独立复核 DS-QA-276，命令+输出落盘留证
- [x] 约束 5：证据链齐全（5件+索引/流水/台账，R11 时序满足）
- [x] 约束 6：CAVEAT 如实登记（线上未验保留项不得纯 PASS）
