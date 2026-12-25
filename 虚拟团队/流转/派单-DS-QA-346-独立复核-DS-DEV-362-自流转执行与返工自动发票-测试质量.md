# 复核单：DS-QA-346 · R11 独立复核 DS-DEV-362 自流转执行与返工自动发票

> **单号**：DS-QA-346｜**索引**：#709｜**派发回合**：PM-1615｜**派发角色**：PM（系统线）
> **承接角色**：测试/质量（QA）｜**性质**：R11 独立复核（**纯只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-362（#708）｜**交付件**：`交付-DS-DEV-362-自流转执行与返工自动发票-开发.md`（MD5 `866b2330f914d6365b5f7add5b58f9a8`，8,499 B）+ `patch-DS-DEV-362-自流转执行与返工自动发票-开发.patch`（MD5 `f9004b90e928ab64cab3531c1cdf2739`，49,102 B，4 文件）+ 回执 `DONE_DS-DEV-362.md`（`stage: check`、`status: done`）+ 台账 DEV 回合
> **基线**：patch 基线 = `099031379a98e4678d9bceb30e460d1a7b63593e`（master HEAD，PM 粗评已独立 `git apply --check`/`git apply` rc=0）
> **粗评结论**：PASS（PM-1614，`粗评-DS-DEV-362-自流转执行与返工自动发票-PM.md`）；**R11 须独立重跑，不得采信 PM/开发自述**

> ### ⚠️ 落盘硬要求
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-346-独立复核-DS-DEV-362-自流转执行与返工自动发票-测试质量.md`（首行 `# 复核报告：…`，`## §〇 结论` 写 `TBD`），**再开始跑探针**；
> 2. **每完成一项 C 判据就追加落盘一次**，禁止攒到最后一次性写；
> 3. **收尾三查后才允许回复**：①报告文件存在且非空；②`orchestrator/v1/sessions/qa/DONE_DS-QA-346.md`（`stage: test`、`status: done`）；③台账 QA 段有本回合。任一缺失 → 不得回复「复核完成」；
> 4. **回执 stage 必须写卡片当前阶段实值（`test`），禁写 `done`**（写 `done` 会被 v1bridge 判 `stage_mismatch` 拒收）；
> 5. ** Evidence Matrix 机检严格性**：行首须字面 `## Evidence Matrix`，E 单元为裸 `E1`…；MD5/size 落报告后须复算，禁占位符。

## §一 R11 判据（11 项）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 交付四件齐全 + MD5 | 交付件 8,499 B / `866b2330f914d6365b5f7add5b58f9a8`；patch 49,102 B / `f9004b90e928ab64cab3531c1cdf2739`；回执 `DONE_DS-DEV-362.md`；台账 DEV 回合——与交付件登记值逐项一致 |
| C2 | patch 可应用性 | 基线 `0990313`：`git apply --check` rc=0；`git apply` rc=0；解出物 4 文件与工作区逐字节相同（PM 粗评已跑，R11 须独立重跑） |
| C3 | K-1 禁改域 | 交付件与 patch 全文 grep：`data/` 0、`SL-*` 0、`虚拟团队/纲领/*.md` 0 |
| C4 | 三必答 | `数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 三字面串均在位 |
| C5 | Evidence Matrix | `## Evidence Matrix` 段 + 七列表头 `E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5`，E1–E5 行首恰为 E1…E5 |
| C6 | 首行 | `# 交付：DS-DEV-362 · 自流转执行与返工自动发票` |
| C7 | E1–E5 + N1–N4 | 独立重跑 `test_dev362_auto_issue.py`（15 例）+ 独立探针 E4（真 `queue_monitor --dry-run` + 真 `queue_ticket claim` 串起时间链，不 mock 发票/claim） |
| C8 | 全量回归 | clean baseline + patch：`tests/` 全量，0 新增失败；与 PM 粗评 526 passed 对拍 |
| C9 | 越权 / 范围 | 最终 patch 仅 4 许可文件；工作区中段越界改动未入交付；`wakeup.py`/通道/配置/测试未被 362 改动；`data/` 未写；R3 未消耗；策略线零触碰 |
| C10 | outbox 一致性 | PM 主仓交付件/patch 与 `_queue/outbox/DS-DEV-362.1/` 同字节（cmp） |
| C11 | 受理闸门 | 卡 `pm-review`、`pm_step=review`（`sign accept` 已过）；三读一核（索引行 #708 / 台账 PM-1614 / 交付件 mtime）一致 |

## §二 执行约束

- 纯只读复核：不写库、不改码、不 commit、不派单、不判 gate。
- 独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。
- 独立 worktree / 独立票盘；不使用开发的工作区或已 claim 的票。
- `data/` 禁全表扫；库只读 URI。
- 临时目录限仓内或 `/tmp`，结案同批清理。

## §三 交付 / 台账

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-346-独立复核-DS-DEV-362-自流转执行与返工自动发票-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-QA-346.md`（`stage: test`、`status: done`）
- 台账：QA 段最新水位 +1（按 `台账回合编号规则.md`，写前查重）
- R11 完成后 PM 结案评审；**不**自动推进 #706 / #707。

## §四 依据

- PM 粗评件 `粗评-DS-DEV-362-自流转执行与返工自动发票-PM.md`（PM-1614，PASS）
- 派单件 `派单-DS-DEV-362-自流转执行与返工自动发票-开发.md`（§三 E1–E5 / N1–N4、§五、§六）
- `纲领/01` §二 状态六词；`纲领/05` §四 R11 / §十 单号归属；`纲领/03` §六 提交归属
- `fusiontrade-r11-redlines` 记忆：复核错单识别法、证据矩阵机检严格性、探针堆积根因

*PM · 2026-12-25 · PM-1615 派发 R11*
