# 复核单：DS-QA-345 · R11 独立复核 DS-DEV-361 自流转 v2 实施（常驻轮询唤醒）

> **单号**：DS-QA-345｜**索引**：#707｜**派发回合**：PM-1608｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**纯文档/只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-361（#706）｜**交付件**：`交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（MD5 `e640e7072e57`）+ `patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（MD5 `e977632b386734`，12 文件）
> **基线**：patch 基线 = `9201611`（**注意**：HEAD 已含 #704 的 C-15/M5/M6，patch 含其改动 → 在 HEAD 上 `apply --check` **预期失败**，须按 §二 C1/C9 判法处理）
> **独立性要求（R11）**：独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。

> ### ⚠️ 落盘硬要求
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-345-独立复核-DS-DEV-361自流转v2-测试质量.md`（首行 `# 复核报告：…`，`## §〇 结论` 写 `TBD`），**再开始跑探针**；
> 2. **每完成一项 C 判据就追加落盘一次**，禁止攒到最后一次性写；
> 3. **收尾三查后才允许回复**：①报告文件存在且非空；②`orchestrator/v1/sessions/qa/DONE_DS-QA-345.md` 已落（front-matter `stage: test`、`status: done`，**禁把 `done` 写到 `stage`**）；③§〇 结论已填（非 TBD）。
> 4. 报告必含 `## Evidence Matrix` 七列表格（E 项/命令/输出摘要/产物路径/mtime/size/MD5，**E1–E5 行首恰为 E1…E5**）；缺任一语义列机检即判不过。**行号引用写成 `文件:行号`，不要写裸 `L<n>`**（闸门 E3 会把裸行号当报告正文行号误判）。

> ### 取件自检（五要素，缺一即停手回报）
> ① 派单件 = 本文件（`派单-DS-QA-345-…-测试质量.md`）；② 被复核交付件 = `交付-DS-DEV-361-…-开发.md`（MD5 须 = `e640e7072e57`）；③ 被复核 patch = `patch-DS-DEV-361-…-开发.patch`（MD5 须 = `e977632b386734`）；④ 判据条数 = 本文件 §二 的 C1–C11；⑤ 报告落点名 = 本文件头「落盘硬要求」第 1 条。**任一指纹指向邻单（343/344/345 之外）即判错单，停手回报 PM。**

---

## §一 复核范围

- **只复核** DS-DEV-361 的 **T1–T4**（T5 按派单移出，`wakeup.py` 应零改动）。
- 复核对象：交付件 + patch 解出物 + 工作区代码 + 定向/全量回归。

## §二 判据（C1–C11，逐项独立探针）

| # | 判据 | 独立探针要求 |
|---|---|---|
| C1 | 三件齐 + MD5 + 可应用 | 交付件/patch 存在且 MD5 与派单头一致；干净 worktree @ **`9201611`** `apply --check`/`apply` rc=0；解出物 12 文件与工作区逐字节相同（`md5sum` 全 SAME） |
| C2 | **T1 去 spawn 改投轮询** | `queue_monitor.py`：`def spawn_role` 不存在；无票不投 / 成功记 `poll_sent` / 失败 `poll_failed` 且**不计 attempt** / 同角色冷却 `poll_cooldown` / 消息**不带单号**——逐条独立构造沙箱验证 |
| C3 | **T2 seal → advance 接缝** | `queue_ticket.py` seal 同步写 `sessions/<role>/DONE_<tid>.md`，front-matter `stage` 取卡（或票）当前阶段、`status: done`；沙箱实测 seal 后 advance 能收取 |
| C4 | **T3 advance_cron 去 wakeup** | `advance_cron.sh` **非注释行无 wakeup 调用**；`cron_queue_monitor.sh.example` 无 `ZCODE_BIN` 硬前置 |
| C5 | **T4 角色文档 7/7** | `虚拟团队/agents/*.md` 7 份全部含「待办盘」领取条 |
| C6 | **T5 边界** | `git diff HEAD -- orchestrator/v1/wakeup.py` 为空；patch 文件头不含 `wakeup.py` |
| C7 | 零越权 | patch 12 文件域内（5 代码/配置/测试 + 7 agents）；未碰 `data/`、未写库、未消耗 R3、未改 `orchestrator.py` |
| C8 | 回归 | `scripts/test_dev361_unit.py` 直跑 13 OK；`test_dev360_fixes.py` 30 passed；`orchestrator/v1` 全量零回归（独立重跑附输出） |
| C9 | **C-1 基线复核（关键）** | patch 基线 = `9201611`，**含 #704 改动**（`queue_ticket.py` 的 `lease_unknown`、`queue_monitor.py` 的 C-15 fail-fast）→ 在 HEAD 上 `apply --check` 失败是**预期**；须独立证明 ①patch@9201611 == 工作区（12/12）；②在 HEAD 上失败是 **fail-closed（报错不写盘）**，不会静默回滚 #704；③工作区代码确含 #704 的 C-15/M5（不因 361 丢失） |
| C10 | 骨架接缝实测 | 沙箱内：票 seal → `sessions/<role>/DONE_<tid>.md` 落盘 → `advance` 收取后卡片推进（不依赖 PM 手工修复） |
| C11 | 报告规范 | 本报告 Evidence Matrix 七列（E1–E5），行号引用写 `文件:行号` |

## §三 输出

- 报告：`虚拟团队/流转/复核报告-DS-QA-345-独立复核-DS-DEV-361自流转v2-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-QA-345.md`（`stage: test`、`status: done`）
- 结论：PASS / PASS_WITH_CAVEAT / FAIL（附 CAVEAT 逐条）

*PM · 2026-12-25 · PM-1608 · DS-QA-345 派单（R11）*
---

## §六 R7（PM-1609 · 2026-12-25）：本单转「暂缓」，复核对象改为 361 返工版

1. **状态**：#707 待复核 → **暂缓**。原因：被复核单 #706 已退回返工，交付件与 patch 的 MD5 将变更，现版复核无意义。恢复时机 = 361 返工交付过 PM 粗评后，本单重新置「已派发」并以**新指纹**取件。
2. **复核对象更正**：以返工版交付件/patch 的**新 MD5** 为准（派单件 §十二 R7 列的 M1 修复 + V1–V6）。原 §二 C1–C11 中凡引用旧 MD5（`e640e7072e57` / `e977632b386734`）处，取件前先按新交付件重取，不得沿用。
3. **新增必核项 C12（阻断级，真跑非 mock）**：在 `FT_ZCODE_MODE=host` 且 qa inbox 有票的条件下真实执行 `scripts/queue_monitor.py --repo-root <repo> --json`，要求 `polled[0].ok=true` 且 `_queue/_log` 出现 `poll_sent`；并核对 `poll_role` 传给 `ZcodeAppAdapter` 的 `session` 来自 `state/agents_runtime.json`（非硬编码、非空）。
   - **判 FAIL 的情形**：仅凭单测绿（`test_dev361_unit.py` 第 63/69/80/98 行把 `poll_role` 整体 mock）、或仅凭「poll 符号存在 / spawn 计数为 0」即判 T1/T2 通过 —— 属取证不足，按 R11 独立性要求判 FAIL。
   - 同角色 30 分钟冷却（V3）与无票不投（V2）也须真跑，贴原始输出。
4. **流程侧留痕**：本轮彩排暴露的粗评取证不足已由 PM 在粗评件 R7 自登记 C-20；复核若另见骨架/文档失真（如 `cron_queue_monitor.sh.example:15` 的 `FT_QUEUE_POLL_COOLDOWN_S` 全仓 0 处读取，登记为 C-19），单列 CAVEAT 报 PM，不自行改纲领。

---

## §七 R7-2（PM-1611 · 2026-12-25）：本单继续暂缓——M2 版不作复核对象，待 M3

> **本单维持暂缓**（§六 R7 不解除）。DEV-119 交的 M2 版：随用随建通道 PM 已实测可用，但该版在**全量 v1 回归引入 2 处新红灯**（`tests/test_done_stage_352.py:249`、`tests/test_zcode_adapters.py::test_e7_real_config_file`，均因 `ar` 链首改 oneshot 未同步断言），已退回 M3 → 复核对象改为 **M3 版**，下列判据与 W1–W6 届时一并适用，取件前先按 M3 新 MD5 重取。

- **复核对象（新）**：交付件 `交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md` §八（32,697B / MD5 `8a0cba447692e084892aed802464604e`）+ patch（27,661B / MD5 `305c9d2fc253be56d878967041ffe279`，**5 文件**：`scripts/queue_monitor.py`、`scripts/test_dev361_unit.py`、`orchestrator/v1/config/agents.yaml`、`orchestrator/v1/tests/test_adapters.py`、`orchestrator/v1/tests/test_dev357_fixes.py`）；基线 `bea276d`。
- **作废**：旧交付件 `e640e7072e57…` / 旧 patch `e977632b386734…`（首轮）与返工一版 `87889882ec8e…` / `45d27467a2aa…`（仅 M1）——凡报告引用这些 MD5 视为取错件。
- **判据**：原 §二 C1–C11 继续有效，另加 **W1–W6**（派单件 §十三 R7 表）与 **C12（端到端真跑）**：
  - C12-1 缺省 env（**不 source `wakeup_env.sh`、不设 `FT_ZCODE_MODE`**，仅给 `ZCODE_BIN`）+ inbox 有票 → 一轮 `queue_monitor.py --json` 返回 `polled[].ok=true` 且 `channel` 为 oneshot 类，`_log` 落 `poll_sent`；
  - C12-2 冷却：同角色紧接第二轮 → `poll_cooldown`，不重复投；
  - C12-3 无票不投：inbox 空 → `polled` 空、无 `poll_*` 行；
  - C12-4 **真会话回执**：被建起的一次性会话确实执行了 `queue_ticket.py claim`（日志/回执可辨），证明「进程起来」不等于「没干活」；
  - C12-5 零越权：`wakeup.py`、`orchestrator.py`、`data/`、纲领零 diff；`grep -c sess_ scripts/queue_monitor.py` = 0。
- **必查风险点（不许只看自述）**：M2 把 `ar` 角色链首从 `zcode_app` 改成 `zcode_oneshot` 并顺带改了两处测试断言（`test_adapters.py`/`test_dev357_fixes.py`）——超出 §十三 W6 字面白名单，PM 已按 CAVEAT 记账（断言级连带，同 359 C-1 同族）。你须独立判断：`ar` 链改动是否影响 DS-DEV-357 D9 的既有语义、以及 `guardian/supervisor` 是否被顺手动过。
- **取件自检（开工先跑，任一不符即停手报 PM，禁按邻单写报告）**：① 交付件 MD5 = `8a0cba44…`；② patch MD5 = `305c9d2f…` 且文件数 = 5；③ 本单判据条数 = C1–C11 + W1–W6 + C12；④ 产物目录前缀 `/tmp/345r/`；⑤ 引用行号一律写 `文件:行号`，禁裸 `L<n>`（`validate_evidence_matrix` 会误判）。
- **落盘硬要求**：先落报告骨架（首行 `# 复核报告：DS-QA-345 …`、`## §〇 结论` 先写 TBD）→ 每完成一条 C 追加一次 → 收尾三查（文件存在 / MD5 复算 / `## Evidence Matrix` 七列字面表头）。
