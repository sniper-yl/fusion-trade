# 派单：DS-DEV-360 · 自流转维护批次二（M2–M6 + C-12/C-13/C-14/C-15）· 开发

> **单号**：DS-DEV-360｜**索引**：#704｜**派发回合**：PM-1594｜**派发角色**：PM（系统线）
> **承接角色**：开发｜**性质**：代码 + 脚本维护（不改纲领正文、不动 `data/`）
> **基线**：commit `e135dd5`（**注意：工作区另有 #701 的未提交改动 `orchestrator/v1/wakeup.py`，见 §三**）
> **R11**：交付后另出 **DS-QA-344（#705）**
> **来源**：原 DS-DEV-359 的 M2–M6（#701 已切片为只做 M1）+ PM-1579（C-12/C-13）+ PM-1588（C-14）+ PM-1592 彩排（C-15、M5 实证）

---

## §一 维护项总表

| # | 代号 | 内容 | 优先级 | 判据来源 |
|---|---|---|---|---|
| M2 | data 副本清理 | 新增 `scripts/data_copy_sweep.py` | P1 | PM-1577 根因 |
| M3 | C-11 阶段映射 | **选 B**：收取回执时接受「本卡曾处阶段」 | P1 | 连续三单踩坑 |
| M4 | K-1 禁改路径 | `seal` 已有实现 → **核验 + 补测试**，不重写 | P2 | PM-1582 K-1 |
| M5 | K-2 租约校验 | `queue_ticket.py expire` 未到期必须拒绝 | P1 | PM-1592 彩排实证 |
| M6 | K-3 流水 | `queue_monitor` 的 `timed_out` 单独落流水行 | P3 | PM-1582 K-3 |
| C-12 | 证据矩阵表头 | `validate_evidence_matrix` 表头只认一套字面 → 放宽 | **P1** | PM-1579 / PM-1591 |
| C-13 | preclose 找件 | `preclose_integrity_gate` 硬找 `交付-*` | **P1** | PM-1579 |
| C-14 | 首行校验 | `validate_deliverable_head` 硬要 `# 交付：` | **P1** | PM-1588 |
| C-15 | monitor 参数 | `queue_monitor` 缺 `repo_root` 应 fail-fast | **P1** | PM-1592 彩排 |

---

## §二 逐项要求与验收

### M2 · `scripts/data_copy_sweep.py`（P1）

**背景**：`data/` 从 321G 涨回 540G，根因是**不同前缀/子目录**使「保留最新 N 份」轮转失效。

**必须实现的四项（缺一即不合格）**：
1. **保留 N=2**：同一目录 + 同一前缀（`<base>_<YYYYMMDD>[_<suffix>]` 归一后）只留最新 2 份，按 mtime 排序；
2. **只删超期**：早于 `--keep-days`（默认 7）的才进候选；
3. **未被引用**：候选件文件名在 `虚拟团队/流转/` + `虚拟团队/05-台账.md` 中 `grep` 零命中才删（被引用 → 跳过并打印）；
4. **dry-run 默认**：不带 `--apply` 只打印计划，不删任何文件。

**红线**：
- 顶层主库（`data/fusiontrader.db`、`data/store_str_minute_history.db` 及 `data/` 下**直接**存放的 `.db`）**绝不进候选**；
- 不递归进 `.git`；不跟随符号链接；
- 只删**文件与目录**，不 `PRAGMA`、不 `VACUUM`、不压缩。

**验收**：沙箱 `/tmp/` 造 5 个假副本（含 1 个被台账引用）→ dry-run 打印「保留 2 / 删 2 / 跳过 1（被引用）」→ `--apply` 后实删 2、被引用件仍在、顶层假主库仍在。E 项贴命令与输出。

### M3 · C-11 阶段映射（选 B）

**要求**：`v1bridge` 收 DONE 时，若回执 `stage` 等于本卡**曾经**处过的阶段（有 `tasks/archive/` 或 `state/history.jsonl` 记录可证），视同合法，**不判 `stage_mismatch`**；仍拒绝**从未处过**的阶段（如卡在 dev 却写 `test`）。

**验收**：①卡在 dev、回执写 `check`（本卡曾在 check）→ 收取成功；②卡在 dev、回执写 `test`（从未处过）→ 仍拒收并落 `tasks/rejected`；③既有正常用例（stage 一致）不回归。

### M4 · K-1 禁改路径（核验 + 补测试，不重写）

`scripts/queue_ticket.py` 的 `seal` 已有「禁改路径 grep（K-1）」检查（PM-1592 彩排实测输出 `✅ 禁改路径 grep（K-1）：零命中`）。
**要求**：只补单测——①patch 含 `data/` 路径 → 检查不过；②含 `SL-*` → 不过；③含 `纲领/0[0-8]-` → 不过；④干净 patch → 过。**不得改实现**。

### M5 · K-2 `expire` 租约校验（P1，已实证缺陷）

**实证（PM-1592）**：`claim` 后租约 `15:48` 到期，13:48 `expire --tid` **直接回盘**且 attempt 累加，连做即逼近 `3→bad`。cron 若按单号 expire，正在干活的票会被回盘 → 重复 spawn 分身。

**要求**：`cmd_expire` 先读票头 `lease_until`：
- 未到期 → **拒绝**，打印剩余时长，`exit≠0`，**不动票**；
- 到期 / `lease_until` 缺失或坏值 → 按现有行为回盘（缺失/坏值仍要留痕，不得静默）；
- 新增 `--force` 供 PM 手工强回盘（留痕 `force_expire`）。

**验收**：①刚 claim → expire 拒绝 rc≠0、票仍在 claimed；②`--force` → 回盘成功；③坏 `lease_until`（如 `not-a-date`）→ 回盘并落流水。

### M6 · K-3 `timed_out` 流水行（P3）

`queue_monitor` 因租约超时回盘时，流水 `_log` 落 `kind=timed_out`（现只有 `expire`），含 `tid/role/attempt/lease_until/now`。**验收**：造一张过期票 → 跑一轮 monitor → `_log` 有 `timed_out` 行且字段齐。

### C-12 · 证据矩阵表头放宽（P1，连续两单被拒）

**实证**：`DS-QA-340`、`DS-QA-342` 的 close 均被 `validate_evidence_matrix` 判「表头缺列：E 项、命令、输出摘要、产物路径、mtime、size、MD5」，卡片被打回 `test`，两次都只能靠索引 `sync` 兜底收口。

**要求**：`orchestrator/v1/orchestrator.py:610 validate_evidence_matrix`：
- 表头匹配改为**同义词集合**（如 `E 项|证据|E`、`命令|cmd`、`输出摘要|摘要|输出`、`产物路径|路径|产物`、`mtime|修改时间`、`size|大小|字节`、`MD5|md5|哈希`）；
- 仍要求 **E1–E5 五行在位**（行首单元格恰为 `E1`…`E5`，兼容 `E01`）与**单元格非占位符**；
- **放宽不降标**：缺任一语义列仍判不过。

**验收**：用 `复核报告-DS-QA-342-*.md`（真实在案件）跑 `validate_evidence_matrix` → **通过**；再造一份缺 `MD5` 列的报告 → **不过**。

### C-13 · `preclose_integrity_gate` 找件同源（P1）

`orchestrator.py:535` 硬找 `交付-<tid>-*.md`，D7 已把 `accept_prefixes` 扩到 QA 的 `复核报告-` 但**未同步到这里** → QA 卡 close 必被拒。
**要求**：改为调用同一份 `accept_prefixes(role)`（单一源），QA 卡认 `复核报告-*`。**验收**：QA 卡 + 只有 `复核报告-*` → gate 过；dev 卡 + 只有 `复核报告-*` → 不过。

### C-14 · 首行校验按角色分流（P1）

`orchestrator.py:568 validate_deliverable_head` 硬要 `# 交付：<tid>`；QA 交付件首行是 `# 复核报告：…` → `DS-QA-338` 被误判「首行非 # 交付」并**打回 dev**。
**要求**：按角色分流——QA 接受 `# 复核报告：<tid>` 或 `# 交付：<tid>`；其余角色仍只认 `# 交付：<tid>`（AR 另认 `# 裁定：`）。**验收**：三类各一例。

### C-15 · `queue_monitor` 缺 `repo_root` 必须 fail-fast（P1，彩排实证）

**实证（PM-1592）**：同一份印章已过的产物，`seal --repo-root` 判 `rc=0` 通过；`queue_monitor` 未给 `--repo-root` 就判「patch 不可应用」→ 票进 `bad/` + 发退回。**cron 漏一个参数即全票判死、自流转静默停摆。**

**要求**：`route_round` 需要校验 patch 时若 `repo_root is None` → **不判 failed**，改判 `skipped`（摘要里标「未提供 repo-root，patch 未校验」）**并且 monitor 进程 exit≠0 告警**；或直接在 `main()` 入口：`route` 需要校验而无 `repo_root` → 打印错误并 `exit 2`。**二者取一，须在交付件写明选了哪种及理由。**

---

## §三 出 patch 的硬约束（工作区有他单未提交改动）

`orchestrator/v1/wakeup.py` 当前工作区有 **#701（DS-DEV-359）未提交的 M1 改动**（`+86/−1`）。**本单严禁把它带走**：

- patch 只允许用**显式路径白名单**生成，例如
  `git diff HEAD -- orchestrator/v1/orchestrator.py orchestrator/v1/sign_gate.py scripts/queue_ticket.py scripts/queue_monitor.py`，新文件（`scripts/data_copy_sweep.py`、测试文件）另行 `git add -N` 后再 diff；
- **禁止** `git diff HEAD` 全量、禁止 `git add .` / `git add -A`；
- 交付件 E 项须贴 `git diff --stat` 证明**不含 `wakeup.py`**。

---

## §四 交付四件套（缺一即未交付）

1. `虚拟团队/流转/交付-DS-DEV-360-自流转维护批次二-开发.md`
   - 首行 `# 交付：DS-DEV-360`
   - `## 三必答`：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 三行字面齐全
   - `## Evidence Matrix`：表头七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5），**行首单元格恰为 `E1`…`E5`**
   - 每项 M/C 一个小节，写「改了什么 / 怎么验的 / 输出」
2. `patch-DS-DEV-360-自流转维护批次二-开发.patch`（相对基线 `e135dd5`）
3. 回执 `orchestrator/v1/sessions/dev/DONE_DS-DEV-360.md`（**`stage: dev`**、`status: done`）
4. 台账回合 `DEV-113`（一单一行，标题勿含「独立复核/复核单/派 R11」等分级词）

**落盘顺序**：先写交付件骨架（`§〇 结论 TBD`）→ 逐项做一项追加一节 → 跑测试 → 回填结论与 E 项真实数字 → 出 patch → 写回执 → 追加台账回合。**任一步崩了前面的落盘也保得住。**

---

## §五 红线

- 不动 `data/`（M2 只在 `/tmp` 沙箱验，不得对真实 `data/` 跑 `--apply`）；
- 不动纲领正文；不动 `wakeup.py`（#701 在办）；
- 不写库、不消耗 R3；
- 禁 `git add .` / `git add -A`；
- 回执 `stage` 写 `dev`（写 `done`/`check` 会被 v1bridge 判 `stage_mismatch` 拒收）。

*PM · 2026-12-24 · PM-1594 · 派单 DS-DEV-360*

---

## §六 R7 追加（PM-1595）· 自动重投继续产骨架件（假交付）→ 判废并收口自动通道

**PM 亲核**：360 卡在 `check`，wakeup 按回合自动 spawn 了 dev 会话（check 阶段 → dev 角色），会话只写了 `交付-DS-DEV-360-自流转维护批次二-开发.md`（1,483B），内容 = 派单前段的复制（`结论：§〇 TBD`、三必答骨架、**Evidence Matrix 一行也无**）→ 又是**假交付件**，被 `no_receipt_but_artifact` 守卫永久挡住重投。

**结论**：对这两张单，**自动 oneshot 通道当前产不出真实交付**。模式是：会话拿到派单指针后，复制派单头部作为交付件骨架，随后会话因通道问题（历史上反复 400 / 45min 挂死）死亡 → 骨架留在盘上 → guard 卡死该单。

**因此**：
1. 本单交付件已 **PM 删除**（未跟踪，仅解除 guard）；
2. 重投第 N 次若再产骨架，重复本操作并登记；
3. **自动通道的可靠结论**：当前 headless oneshot 通道无法可靠产出多步骤代码任务（357 第 3 次成功只是偶然，359/360 均失败）；
4. **人工 GUI 会话是唯一可靠执行路径**——两张单（359 M1、360 批次二）都建议由用户在 GUI 会话手动执行，或等待通道层根治（DS-AR-077 / D9）。

*PM · 2026-12-24 · PM-1595 · 360 假交付判废 + 自动通道结论*


---

## §七 R7（PM-1598）：C-12 验收判据更正（原判据作废）

- **原判据**（§二 C-12）：「用真实 QA-342 报告 → `validate_evidence_matrix` 通过」——**不可满足**：该报告为 5 列结构（编号/验收项/方法/结果/证据），结构性缺 产物路径/mtime/size/MD5 四列。
- **PM 亲跑证据**：`validate_evidence_matrix(复核报告-DS-QA-342-*.md)` → `(False, ['证据矩阵表头缺列：命令、输出摘要、产物路径、mtime、size、MD5'])`；**七列样例** → `(True, [])`；**缺 MD5 样例** → `(False, ['证据矩阵表头缺列：MD5'])`。
- **更正后判据**：①七列样例 → 过；②缺任一语义列 → 拒；③**前瞻规则：新 R11 报告一律七列 Evidence Matrix（E1–E5 行首恰为 E1…E5）**。
- **定性**：**PM 判据更正（非交付缺陷）**，同 AR-134 先例；交付件 §L141 的自洽主张与实现一致，无虚假声称。

*PM · PM-1598 · R7 追加*
