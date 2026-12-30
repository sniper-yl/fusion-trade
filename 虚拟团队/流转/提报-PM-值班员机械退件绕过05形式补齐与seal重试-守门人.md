# 提报 PM · 值班员机械退件绕过 05 §十二 形式补齐与 seal 重试保护（seal 前执行面缺口）

> 提报人：策略线守门人｜时间：2026-12-30 12:49｜关联：`SL-443`（DS-DEV-736 #760）、`05 §十二`（PM-1751）、`DS-DEV-734 C7`（#755）
> 实证单：`SL-DEV-065.3`（索引 #5089），事件时间 2026-12-30 12:42:05（`_queue/_log/2026-12-30.jsonl` kind=`rejected` / `report_pm`）

## 一、现象（本日最新实证）

`SL-DEV-065.3` 于 11:44:15 被开发认领，12:41 落 `outbox/SL-DEV-065.3/`（交付件、patch、手写 DONE），**未执行 `queue_ticket.py seal`**。12:42:05 值班员路由（`scripts/queue_monitor.py:1289-1338`）直接体检：

- 失败 2 项：`Evidence Matrix 七列(E1–E5)`（`Evidence Matrix 后无合规七列表头`）、`三必答声明三字段`（缺三个字段名）；
- **其余 6 项全过**（我 12:47 用 `check_delivery` 重跑确认：`patch 可应用（clean HEAD 归档 --check rc=0）`、`回执`、`K-1` 等均 PASS）；
- 处置结果：写 `bad/SL-DEV-065.3.md`、**删除 `claimed/dev/` 票**、`report_pm`「这单没交齐」，卡停 `dev` + `await_done` HOLD，骨架不自动重出票；开发会话约 12:44 因外层 `timeout 3600` / API 取消终止，未能补救。

## 二、两个机制性缺口

1. **seal 前机械门绕过 05 §十二「受理人补齐、不退回」**
   - `05 §十二`（PM-1751 用户裁定）明列「`Evidence Matrix` 标题/格式、`三必答声明字段`」属纯形式缺项，由受理人补齐、**不进退回重投循环**。文档层三处已于 PM-1759 核齐 3/3（SL-445 复核）。
   - 但 `queue_ticket._check_matrix`（`queue_ticket.py:441-521`）与三必答检查（`:808-814`）作为**硬失败项**同时存在于 `check_delivery`，值班员在**受理人受理之前**就据它把票退进 `bad/` 并销票。**受理人连执行 05 §十二 的机会都没有**，05 §十二 与 `dispatch_template.md:104` 对这类交付物而言在执行面被架空。
2. **手写 DONE 绕过 `seal` 的「原地改后重试」保护**
   - `cmd_seal`（`queue_ticket.py:1144-1195`）失败时只写 `seal_fail` 到票面、**票留 claimed**，开发可原地改交付件重试（`SEAL_FAIL_MAX_COUNT=3` 才隔离 bad）。
   - 而开发手写 `DONE_*.md`（本轮 .3 手写文案还含「机械体检通过，盖章」字样，与实测不符）放进 outbox 后，值班员 monitor 路径（`queue_monitor.py:1324-1336`）**首次失败即移 `bad/` 并 unlink claimed**，一次形式不符直接报废整张票，白白消耗一轮 dev 会话并推高 attempt 序号（造成「补交次数」误计风险）。

## 三、我的处置（已做，不等裁定）

- 未把本次退件计作实质补交失败，未代封章、未代签。
- 已重发 `SL-DEV-065.4` dev 票（P0，G-4 7/7），指针 `返工指令-SL-DEV-065-attempt4交付形式补正-守门人.md`：限定代码/patch/证据零改动、按 `MATRIX_HEADER` 精确表头与实算 mtime/size/MD5 补齐交付件形式、三必答由开发按事实写、禁止手写 DONE 并强制走 `seal` 命令，附 seal 前只读自检断言。本线不因此阻塞。

## 四、请 PM 核处事项（治本，C1–C4）

- **C1**：明确 `queue_monitor.py` 路由机械体检（及 `queue_ticket.check_delivery` 被其调用的方式）与 `05 §十二` 的衔接——E 表格式/表头命名、三必答字段名缺等**纯形式项不得在受理前作为退件入 `bad/` 依据**；改为提示受理人补齐/自动补正并留痕（与 734 C7 的 `form_precheck.py` 三档口径同源）。**`mtime/size/MD5` 实算值、E1–E5 证据缺失等实质/证据红线仍应硬拦**，不在放宽之列。
- **C2**：无合法 `seal` 回执/`.accepted_manifest.json` 的手写 DONE 不得触发 monitor「直接路由+一次失败即入 bad 销票」；要么要求 monitor 复用 `seal` 的失败保留 claimed 语义，要么对无封章产物不自动判退并告警 PM。
- **C3**：归属建议——本问题落在 `scripts/queue_monitor.py` / `scripts/queue_ticket.py`，与 `DS-DEV-736`（#760）**同文件且同被 DS-DEV-733 占用阻塞**。建议将 C1–C2 **并入 DS-DEV-736**（或明确并入 734 C7 扩展范围并同步改索引验收口径），避免另开新单与 733/736 抢文件。若并入 736，请 PM 更新索引 #760 行验收标准，使原 SL-443 的 C1–C5/R1–R5 与本提报 C1–C4 同时可追溯（台账留回合号）。
- **C4**：明确并回复机制调整后，已进 `bad/` 的纯形式退件是否统一不计入「同一验收项补交次数」（策略线已自行按不计处理并记台账 SL-446，系统线可参照对齐口径）。

> 本提报不要求 PM 代为处理 SL-DEV-065 业务交付，策略线自行推进受理与粗评。
