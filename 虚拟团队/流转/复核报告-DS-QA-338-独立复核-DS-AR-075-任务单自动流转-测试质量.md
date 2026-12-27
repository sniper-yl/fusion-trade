# 复核报告｜DS-QA-338 · 独立复核 DS-AR-075（任务单自动流转 9 项架构裁定）

> **产出会话**：测试/质量（独立 R11，非子代理；非 PM/架构/数据工程/开发代跑）
> **被复核单**：DS-AR-075（#691，索引「待复核」；基线 HEAD `16f8049`；裁定件 `流转/裁定-DS-AR-075-任务单自动流转-架构.md` 26,922B / mtime 2026-12-23 06:41）
> **复核单**：`流转/复核单-DS-QA-338-独立复核-DS-AR-075-任务单自动流转-测试质量.md`（#692，PM-1554）
> **复核性质**：纯文档复核（不写库、不改码）；对象 = 裁定件**一致性**，不重做架构决策、不改裁定结论。
> **总评**：**PASS_WITH_CAVEAT**（C1/C2/C5/C6/C7/C8/C9 成立；**C3 不成立**：7 处 `file:line` 落点偏差，其中 2 处函数/模块级；**C4 部分不成立**：2 处阈值引用/消解偏差。裁定结论 9 项与 E1–E6 映射可靠，偏差均属**实现指引精度**问题，不影响结论采纳，登记遗留项交 PM 转架构补正）

---

## §〇 三必答声明（R11 独立性）

| 必答 | 声明 |
|---|---|
| 独立产出 | 本报告由测试/质量角色独立会话产出，未采信架构自述、未采信 PM 粗评（PM-1554 PASS）作为判定依据 |
| 数据口径声明 | 本单为纯文档裁定一致性复核，仅核 `file:line` 代码落点，**未引用任何行情/财务数据**；未触碰 `data/store_str_minute_history.db`；未写库、未建表、未改码。 |
| 不采信自述 | 裁定件 §〇「逐文件实测」「file:line 可复核」的宣称**经独立复跑不成立**（见 C3）；本报告所有落点以 HEAD 现码实测为准 |
| 可复跑 | 全部判据命令与输出见 §一 C1–C9，可逐条复跑 |

**数据口径**：本单为纯文档裁定一致性复核，引用代码事实仅作 `file:line` 落点核验，**未引用任何行情/财务数据**；未触碰 `data/store_str_minute_history.db`；未写库、未建表、未改码。
**指标来源声明**：无（本单无指标判定；C4 阈值比对对象为需求分解 §八/§九 文本与 `agents.yaml`/`wakeup.py`/`zcode_oneshot.py` 常量，非行情指标）。
**未成交声明**：本单复核裁定件，不涉及任何交易/成交数据；无未成交项。

---

## §E 证据矩阵（E1–E5，七列，机检 `validate_evidence_matrix`）

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 读裁定件 §一~§九 四段式结构（`sed`/`cat`） | 9 项四段（①问题/②候选/③裁定/④依据与落点）齐全，无只写「建议」 | 虚拟团队/流转/裁定-DS-AR-075-任务单自动流转-架构.md | 2026-12-23 06:41:05 | 26922 | `7934e1f5368d7604684eb8075874a786` |
| E2 | `python3 -I` 调用 `orchestrator/v1/three_read.py` `r11_exempt` 对 #691 | `r11_exempt`=(True,'命中免复核关键词「核对闭环」')；`R11_EXEMPT_KEYWORDS`=('不派 R11','不派R11','核对即闭环','核对闭环','纯文档','取代','裁定终止','裁定终结') | 命令内联，无落盘产物 | — | — | — |
| E3 | 逐文件 `grep`/`sed` 核 `file:line` 与 HEAD `16f8049` 现码 | 16/16 核心语义命中（dev/qa 链、ADAPTER_TYPES、UnimplementedAdapter、MAX_RUNTIME、_pid_alive、pointer_message、PENDING 写入、DONE 时间戳/done_landed、STATE_TO_WORD、alarm/hold）；6 处行号漂移登记 | `/tmp/dsqa338/c3_citation_audit.txt` | 2026-12-23 09:24:06 | 2673 | `5e47c9da3b5ead26d0d3c2a582513c8f` |
| E4 | 比对阈值：需求分解 §八/§九 vs `agents.yaml`/`wakeup.py`/`zcode_oneshot.py` 常量 | 900×2ⁿ/max_wakes=3/upgrade_after_min=45/MAX_RUNTIME_S=7200 全一致，无凭空造数 | 命令内联，无落盘产物 | — | — | — |
| E5 | `git diff 16f8049..HEAD -- 纲领/01`；`ls state/claims state/heartbeat` | 纲领/01 diff 空（未擅改制度）；`state/claims`、`state/heartbeat` 未建（零越权）；零 commit | 命令内联，无落盘产物 | — | — | — |

## §一 判据逐条独立核验（C1–C9）

### C1 · 9 项裁定逐项四段式 —— **PASS**

- **方法**：通读裁定件，逐项核 §一~§九 是否含 ①问题/②候选/③裁定/④依据与落点 四段。
- **结果**：9 项（裁定 1 F2 通道选型 / 裁定 2 F4 claims 抢占协议 / 裁定 3 F3 `dispatch:` 解析约定 / 裁定 4 F6/F7 心跳与超时 / 裁定 5 F8 单层判定合一 / 裁定 6 「pending 无动作」告警等级 / 裁定 7 同键唯一+done_receipt 复合键 / 裁定 8 「提醒感知」唯一结论 / 裁定 9 幂等与时钟）**每项四段齐全**，无一项只写「建议」；§〇 为前置代码事实核准（非裁定项）；§十 E1–E6；§十一 落点汇总；§十二 阈值锁定；§十三 移交/拍板。
- 复核单 C1 判据（「无一项只写建议」）成立。

### C2 · E1–E6 验收逐条有落点（映射不悬空） —— **PASS**

- **方法**：读 §十 E1–E6 表，核每行「本件对应」是否指向裁定件内具体小节。
- **结果**：E1→裁定 1③+裁定 8③；E2→§〇+各裁定④落点+§十一汇总；E3→裁定 3③样例（`pointer_path`）；E4→裁定 4③（`heartbeat.stall` vs `max_runtime`/`task.hang` 两条不同触发）；E5→裁定 5③④；E6→裁定 6+§十二+裁定 7。**6 行全部有落点，无悬空**。
- 附注：E3 样例 `pointer_path: 虚拟团队/流转/派单-DS-AR-075-任务单自动流转-架构裁定-架构.md` 实测存在（10,481B）；`PENDING_DS-AR-075.md` 现仅含 `task_id/stage/role/created_at`（无 `pointer_path`，与裁定 3① 问题描述一致）。

### C3 · `file:line` 落点与 HEAD 现码一致 —— **不成立（7 处偏差）**

- **基线核验**：现 HEAD `d510019`；代码文件在 `16f8049↔d510019` 间 **零 diff**（`git diff --stat 16f8049 d510019 -- orchestrator/ src/` 空），故裁定件基线 `16f8049` 的代码侧与现 HEAD 相同，可核。
- **工作区注意**：`orchestrator/v1/adapters/zcode_oneshot.py` 与 `orchestrator/v1/tests/test_zcode_oneshot.py` 有**未提交修改**（`M` 态），diff 在 `:171` 后（`_resolve_binary` 字面二进制回落，DS-TEST-5 修复），**不触及**本报告核验的引用行号（均在 `:171` 前）；不属本单（DS-AR-075 架构裁定）所为，不影响 C3 判定，但使「工作区=HEAD」不严格成立。
- **逐条实测（HEAD 现码）**：

| # | 裁定件引用 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | `agents.yaml:51`（引 `repeat_sec=900`） | `repeat_sec` 在 **`:65`**（`:51` 是 de 链 `zcode_app` 行） | ✗ 行号偏 |
| 2 | `agents.yaml:52-54`（引 `max_wakes=3`/`upgrade_after_min=45`） | 两值在 **`:67`/`:68`**（`:52-54` 是 `fs_queue` 链 + `guardian:` 头） | ✗ 行号偏 |
| 3 | `agents.yaml:54`（引 `upgrade_after_min=45`） | 实际 **`:68`**（`:54` 是 `adapters:`） | ✗ 行号偏 |
| 4 | `fs_queue.py:31-44`（引「`_atomic_write` 语义」） | `_atomic_write` **不在 `fs_queue.py`**；实际在 **`writeback.py:79`**；`fs_queue.py` **无 `O_EXCL` 用法**；`:31-44` 是 `_parse_front` | ✗ 函数/模块级 |
| 5 | `done_receipt.py:52`（引「`_candidates`」） | **无 `_candidates` 函数**；实际 `candidate_dirs`(**`:85`**)/`iter_done_files`(**`:94`**)；`:52` 是 `_read_frontmatter` | ✗ 函数级 |
| 6 | `zcode_oneshot.py:67-69`（引「`state/oneshot/<task>__<stage>.json`」） | 复合名在 `_oneshot_dir`(**`:75-76`**)/`_state_path`(**`:80`**) | ✗ 行号偏 |
| 7 | `zcode_oneshot.py:50`（引「oneshot 可靠唤醒」） | `:50` 是注释（「PM-1463 实测：guarded + --prompt」）；语义在 `:9-13`（docstring 去常驻）/`:232`（`start_new_session`） | ✗ 行号偏 |

- 其余引用**实测成立**：`agents.yaml:15-19/26-34/40-43`（pm 观察期回滚注释 / dev 链 / qa 链）、`wakeup.py:66`（`DONE_TIMEOUT_S=3600`）/`:69`（`PARKED_REDELIVER_S=3600`）/`:209-227`（`pointer_for`）/`:516-523`（`deliver_chain`）/`:523`（`adapter.deliver`）、`zcode_oneshot.py:53`（`DEFAULT_MAX_RUNTIME_S=7200`）/`:99`（`_pid_alive`）/`:16-19`（存活守卫）/`:227`（`--prompt`）、`zcode_cli.py:38-42`（`pointer_message`）/`:40`、`orchestrator.py:66-72`（`log_event`→`history.jsonl`）/`:195-207`（alarm）/`:224-237`（`ensure_pending`）/`:269-271`（`cmd_create` 拒重复）/`:315`（advance 漂移）/`:348`（索引对齐）/`:384`（`receipt_rejected`）/`:404`（`await_done`）、`done_receipt.py:46`（归档名 `DONE_<task>_<stamp>.md`）/`:125-148`（`done_landed`）、`state_map.py:10/27-41/68-69`、`loader.py:38-44`（`ADAPTER_TYPES`）/`:89`、`zcode_app.py:23`（`session/send` accepted）/`:122`（`_pid_alive`）/`:328-348`/`:357`、`agents_runtime.json`（ar 已绑 `zcode_app: sess_b78d7ac2…`）。
- **定性**：#4/#5 为**函数/模块级错误**（被引符号在被引位置不存在，DS-DEV-356 落码照引会卡住/读错行）；#1/#2/#3/#6/#7 为行号偏移（值/语义正确存在）。裁定结论本身不受影响，但**实现指引精度不足**，须架构补正。

### C4 · 阈值与需求分解 §八/§九 一致 —— **部分不成立（2 处）**

- **方法**：独立比对裁定件 §四/§六/§十二 阈值与需求分解 §九 9.1/9.2/9.3 + §八 异常处置矩阵 8.4/8.6/8.8。
- **数值对齐项（成立）**：L0 退避 `900s×2ⁿ` 最多 3 次（§九9.1 L0 ↔ 裁定 6③）；L3 连续 3 次未成 或 45min 无进展（§九9.1 L3 ↔ 裁定 6③）；L4 同(单号,阶段)累计 ≥6 次失败 或 单卡故障 >2h（§九9.1 L4 ↔ 裁定 4③(b) `DEFAULT_MAX_RUNTIME_S=7200`）；DONE 墙钟 `3600s`（§八8.6 ↔ 裁定 4③）；任务级心跳每 ≤TTL/2=900s（裁定 4③(b) ↔ `agents.yaml` `repeat_sec` 值 900）；三类熔断与恢复（§九9.2 单卡 ≥6/角色连续 3 卡/全局 5min≥5 卡 ↔ §十二）；告警渠道 `escalations.jsonl` + 待转发（§九9.3 ↔ §十二）。
- **偏差 1（L2 语义引述不实）**：裁定 6③ 引「依 **§九9.1 L2 定义**『重试后同环节二次失败→hold 停本卡+告警』」——但 **§九 9.1 L2 原文为「结构退回：回上游补齐，不判 PASS/FAIL（结构门/证据格式门，自动判定结构、人工补）」**。裁定件把「pending 无动作」定为 L2=hold+alarm，与 §九 的 L2（结构退回）**语义不同**，且引述的「§九 L2 定义」在 §九 原文不存在。
- **偏差 2（§八8.4 vs §九 L4 矛盾未消解）**：需求分解 **§八8.4** 对同一故障（`MAX_RUNTIME` 到点 killpg）写「**不计 delivered，按失败重投；同卡累计 ≥2 次即 L3**（说明任务粒度太大）」；裁定 4③(b) 引「同 **§九9.1 L4『>2h』**」未采用 §八8.4 的「≥2 次即 L3」。§八 与 §九 在需求分解内部即不一致，裁定件选 §九 但**未登记该矛盾、未说明取舍理由**。
- **定性**：阈值数值与 §九 对齐；但 L2 语义引述不实 + §八8.4 与 §九 矛盾未消解，属「阈值口径说明缺陷」，不改变「数值待架构裁定」的授权，但须登记。

### C5 · 裁定 8 唯一结论 —— **PASS**

- §八③ 明写「**唯一结论，按角色链首分类，不留悬置**」，分角色唯一对应：oneshot 链首（pm/qa/de）= spawn 交付（主）；zcode_app 链首（ar/guardian/supervisor）= `session/send` 推入已绑定活会话（`accepted:true ≠ 开工`，§八8.2 假 running）；dev = 人工读 PENDING（用户裁定 fs_queue）；fs_queue = 兜底。无多选、无悬置。

### C6 · 裁定 5 未擅改制度 —— **PASS**

- `git diff -- 虚拟团队/纲领/01-状态与流程定义.md | wc -l` = **0**（空）；`git status --porcelain -- 虚拟团队/纲领/` 无条目。
- 裁定 5④ 明列「`纲领/01`（改动对象，**待拍板**）」+ ⑤ 依据与落点；§五④ 两项待拍板（①是否写入 `纲领/01`；②拍板后 DS-DEV-356 调整 `advance` drift 语义 `orchestrator.py:315`，不改受控六词、不改索引状态列写入分权）。

### C7 · 零越权 —— **PASS**

- 裁定件 `git log --oneline --all -- 虚拟团队/流转/裁定-DS-AR-075-任务单自动流转-架构.md` = **空**（从未提交，untracked）；未建表（无 `.db` 改动）、未写库、未改代码、未改 `agents.yaml`（`git status` 无 agents.yaml 条目）、未 commit 本单产物。
- 工作区 `zcode_oneshot.py`/`test_zcode_oneshot.py` 的 `M` 态为 **DS-TEST-5** 字面二进制回落修复（`_resolve_binary` 增加 `Path(raw).is_file()+os.access(X_OK)` 守卫，`:171` 后），**非本单所为**，不构成裁定件越权。

### C8 · 回执缺口登记 —— **PASS**（PM 已登记）

- `ls orchestrator/v1/sessions/ar/DONE_DS-AR-075.md` = 不存在；卡片在 `tasks/check/DS-AR-075.json`（check 阶段待复核）+ `sessions/ar/PENDING_DS-AR-075.md`（01:09）未清。与 #691 索引行「回执待补：`sessions/ar/DONE_DS-AR-075.md` 未落」一致。

### C9 · 遗留项登记（R11 口径不一致） —— **PASS**（本单已写明须登记）

- 裁定件 §一「**R11 不适用**（同 DS-AR-074 先例，PM 核对闭环）」+ 派单件 §零 同写，系**旧口径**。
- **独立实证 1**：`three_read.py:613-617` 明写「此前的 `tid.startswith("DS-AR-")` 整体豁免使 **DS-AR-074** 在无交付、无复核的情况下被推到结案」——裁定件引的「DS-AR-074 先例」恰是被 077 点名的**反面教材**，且 2026-12-11 用户裁决后**已删除单号段整体豁免**。
- **独立实证 2**（与 PM-1554 自述差异）：我独立调 `three_read.r11_exempt(idx, 'DS-AR-075')`（索引 #691 当前备注）→ **返回 `(True, '索引备注命中免复核关键词「核对闭环」')`**；PM-1554 自述「返回 False（备注未命中确定性关键词）」。差异源 = **索引备注文本已被 PM-1554 改写加入「核对闭环」「R11 必派」等词**，机械耦合翻转了 `r11_exempt` 结果。**无论 True/False**，本单按 R11 必派执行（宁严不宽）合规；但提示：若希望 #691 保持「R11 必派」的机械口径，索引备注不宜含「核对闭环」等豁免关键词。

---

## §二 结论

- **判定**：**PASS_WITH_CAVEAT**。
  - **PASS**：C1（9 项四段式齐）、C2（E1–E6 不悬空）、C5（裁定 8 唯一结论）、C6（未擅改制度）、C7（零越权）、C8（回执缺口已登记）、C9（遗留项登记成立）；裁定 9 项结论语义与 E1–E6 映射**可靠**。
  - **CAVEAT（登记遗留项，交 PM 转架构补正，供 DS-DEV-356 实施前引用）**：
    1. `fs_queue.py:31-44`「`_atomic_write` 语义」→ 应指 `writeback.py:79`（`fs_queue.py` 无此函数、无 `O_EXCL`）【C3-4】
    2. `done_receipt.py:52`「`_candidates`」→ 应指 `candidate_dirs`(`:85`)/`iter_done_files`(`:94`)【C3-5】
    3. `agents.yaml:51/52-54/54` 阈值行号 → 应指 `:65`(`repeat_sec`)/`:67`(`max_wakes`)/`:68`(`upgrade_after_min`)【C3-1/2/3】
    4. `zcode_oneshot.py:67-69` → 应指 `:75-80`（`_oneshot_dir`/`_state_path`）；`:50` → `:9-13`/`:232`【C3-6/7】
    5. 裁定 6③ 引「§九9.1 L2 定义」与 §九 9.1 L2 原文（结构退回）**不符**，须说明 L2 语义差异【C4-1】
    6. 裁定 4③(b) 与需求分解 **§八8.4「≥2 次即 L3」矛盾未消解**，须登记取舍理由【C4-2】
- **不阻塞**：裁定结论 9 项与 E1–E6 映射可靠，DS-AR-075 可作为 DS-DEV-356 设计基线（`file:line` 落点与 L2/L4 口径按上述遗留项补正后引用）。
- **遗留项登记（照 DS-AR-074/DS-QA-267 先例）**：派单件 §零 与裁定件 §一「R11 不适用」为历史口径，不删改；本单按 R11 必派执行，已在上文 C9 与 CAVEAT 第 6 条登记。

## §三 边界与越权声明

- 本单复核**未改**裁定件任何内容、未写库、未建表、未改代码、未改 `agents.yaml`、未改索引/台账（复核单与回执落盘为骨架投递产物，不属越权）；未 `git add`/`commit`/`push`（结案批由 PM 统一）。
- 复核对象 = 裁定件一致性，未重做架构决策、未替代裁定结论。

*测试/质量 · 2026-12-23 · DS-QA-338 · R11 独立复核 DS-AR-075*
