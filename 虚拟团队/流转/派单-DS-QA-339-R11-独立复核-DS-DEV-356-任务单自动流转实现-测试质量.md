# 复核单：DS-QA-339 · R11 独立复核 DS-DEV-356 任务单自动流转实现

> **单号**：DS-QA-339｜**索引**：#695｜**派发回合**：PM-1560｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**纯文档复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-356（#694，索引「待复核」）
> **独立性要求（R11）**：独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与输出。
> **前置警示（C-2，务必先读）**：交付的 `tests/test_dev356_auto_flow.py` E5 使用**真实单号 `DS-DEV-356`** 且 Sandbox 只补 `safeio.V1_ROOT`（`orchestrator.TASKS` import 期绑定）→ **禁在主仓工作区直接跑全套**，会操作真实卡片；必须在隔离副本（如 `cp -a orchestrator/v1 /tmp/<dir>`，`V1_ROOT` 文件相对派生）或不含真实卡的干净 worktree 跑。

---

## §一 复核对象与范围（严格无第三范围）

复核 **DS-DEV-356 的三件交付**：
- `虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md`（27,196B，md5 `ecc68a9450a682264f20819d897a61e2`）
- `虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch`（125,494B，md5 `8c788d66e508ae8b1bb7f51b979adf1d`，基线 `766a25d`）
- `orchestrator/v1/state/receipts/DONE_DS-DEV-356.md`（3,061B，front-matter `stage: dev`；PM 恢复卡片后归档，原落点 `sessions/dev/DONE_DS-DEV-356.md`）

| # | 判据 | 复核方法 |
|---|---|---|
| C1 | 交付三件齐、MD5 与回执自述一致；patch 在 `766a25d` 独立 worktree `git apply --check` / `git apply` rc=0 | 独立 md5sum + 干净 worktree（cwd 内）apply 实测 |
| C2 | E1 dev 链恢复 `[zcode_oneshot, zcode_app, fs_queue]` | 独立读 `agents.yaml` 实值 |
| C3 | E2 `ensure_pending` 补 `pointer_path` 两段判据 | 独立读 `orchestrator.py:253-290` + 自造探针落 PENDING 核 front-matter |
| C4 | E3 `claims.py` O_EXCL / TTL 7200s / 心跳续期 / 三态；`test_claims_356` 独立复跑 | 独立读码 + 隔离副本跑 `test_claims_356` |
| C5 | E4 `structure_gate.py` 只判结构（verdict 恒 None）、`STRUCTURE_GATE_SINCE` 未配置即 dormant | 独立读码 + 自造缺章样例探针 |
| C6 | E5 F8 单层判定：`state_map` `pm-review`/`test-review`→`None`、冲突取卡片；与 `纲领/01 §二` 及 VERSION 指纹一致 | 独立跑 `state_map.selfcheck` + 核 `纲领/VERSION.md` 九枚指纹 |
| C7 | E6–E8 `levels.py` L0–L4 阈值（L3=2700s / L4=7200s / 单卡≥6）、三类熔断、`escalations.jsonl` nonce 幂等，与裁定 §十二 一致 | 独立比对裁定 §十二 + `test_levels_356` 隔离复跑 + 自造故障注入探针 |
| C8 | E9 零越权 diff 域（6 源码 + 6 测试 + 1 yaml，零写库/零 `data/`/零 `SL-*`）+ 回归证据 | 独立核 patch 文件清单 + 隔离副本逐模块复跑；**须注明 PM 在带真实卡的树上 A/B 复跑结果** |
| C9 | **C-1 卡损事故流程缺陷**独立核实：10:45:54–10:50:01 卡片消失、wakeup 02:15:46Z spawn 分身 pid 4155260、交付 §七 自述、PM 重建卡 `dev→pm-review` 链路；判定是否属流程缺陷而非交付 FAIL | 独立核 `advance_cron.log` / `state/oneshot/DS-DEV-356__check.json` / 交付 §七 / 卡片 history；如实登记无法定影删除命令 |
| C10 | **C-2 测试隔离缺陷**独立复现 A/B：带真实卡 E5 两例 FAIL（rc=3）、去卡 0 FAIL；给出可执行修法（合成 TID 或 mock `orchestrator.TASKS`） | 自造隔离副本 A/B 对照，贴两条命令与输出；不得只引 PM 结论 |
| C11 | **C-3 回执 stage 口径缺口**登记：PENDING 模板（`orchestrator.py:275-281`）未写 stage 值指令；AR-076 `rejected` 实证；本单 `stage: dev` 与卡片 dev 态语义一致 | 独立读模板与 `state/rejected_DS-AR-076.json`；登记为观察项 |

## §二 必含章节（报告须齐）

结论（PASS / FAIL / PASS_WITH_CAVEAT）· C1–C11 可复跑命令与输出 · 三必答声明（独立产出 / 不采信自述 / 可复跑）· 数据口径（引用什么、没引用什么）· 指标来源 · Evidence Matrix（七列 E1–E5 机检）· 未成交声明 · C-1/C-2/C-3 逐条处置与 CAVEAT 登记。

## §三 边界

- 禁改代码、禁写库、禁 commit/push（结案批由 PM 统一）；禁触 `SL-*`；禁消耗 R3；
- 禁在主仓工作区跑全套 `test_dev356_auto_flow.py`（C-2 沙箱逃逸风险）；
- 报告落点：`虚拟团队/流转/复核报告-DS-QA-339-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md`；
- 回执双件：`sessions/qa/DONE_DS-QA-339.md`（详版，front-matter `stage` 写**卡片当前 stage**）+ 被复核单回执由开发会话补写（本单**不代写** `DONE_DS-DEV-356.md`）。

## §四 基线

- 工作区 `/home/super/workbuddy/fusion-trade`；patch 基线 commit `766a25d`；PM 恢复卡片后卡片位于 `tasks/pm-review/DS-DEV-356.json`。

*PM · 2026-12-23 · PM-1560 · 派 R11 独立复核 DS-DEV-356（纯文档 · E1–E9 + C-1/C-2/C-3）*

---

## §五 R7 追加（PM-1561）：C-4 / C-5 必核

- **C-4（系统级，最高优先）**：`wakeup.py:85` `WORD_ROLE` + `:205-206` 对 `await_done` 卡按索引词选角色，**不查该卡已有 DONE / claims / 是否已在办** → 对已交付、正等 R11 的被复核单 DS-DEV-356 于 10:15:46Z（pid 4155260）、13:40:47Z（pid 151197）两次 spawn `zcode_oneshot`「分身」读开发派单在主仓并发施工并删卡（两次卡片消失实证）。PM 已杀进程、二次恢复卡片至 `test`、索引 694 置「暂缓」精准停本单自动唤醒。QA-339 须独立核实该根因、评估 `claims.py` 是否已接入 wakeup 投递守卫、给出可执行修法（已有 DONE 跳过 / claims 优先 / 同单已在办不重投），并登记为 CAVEAT 或 FAIL 依据。
- **C-5（F3 命名口径）**：`resolve_dispatch_pointer` 仅认 `派单-<tid>-R11-*.md` / `派单-<tid>-*.md`，与历史 R11 复核单 `复核单-*.md` 命名冲突；PM 已按实现口径改名并落指针件，重投 PENDING `pointer_path` 实测命中。QA-339 须判该口径是否应写入规范并兼容历史 `复核单-*`。

---

## §六 R7 追加（PM-1564）· 落盘硬要求（前两轮均「跑了不落盘」）

**事实（PM 亲核）**：
- 轮 1（`pid=151228`，05:40:47Z spawn）：`response`=「（请求参数有误，请检查后重试。）」，53,694 tokens，零落盘。
- 轮 2（`pid=180570`，06:15:46Z spawn → 14:48 结束）：**80 次模型请求 / totalTokens 4,791,681（input 4,742,614 + output 49,067，cacheRead 3,585,024，reasoning 25,968）/ eventCount 9,335 / 产出 Final Report 全文（含 C1 起逐条判定与 `/tmp/wt356v1`、`/tmp/r11_qa339` 取证描述）**，但——
  - `虚拟团队/流转/复核报告-DS-QA-339-*.md` **不存在**；
  - `orchestrator/v1/sessions/qa/DONE_DS-QA-339.md` **不存在**；
  - 唯一残留是 `/tmp/r11_qa339/`（`wt_baseline` / `wt_pristine` 两 worktree、`probe/probe_c2.py|probe_c3.py|probe_c3b.py|probe_c5.py`、`patched_fails.txt` / `pristine_fails.txt`）。
  → 本轮复核的**实质工作已完成但结论随一次性会话退出而丢失**（`zcode_oneshot` 非 resume、rollout 已裁剪）。

**本轮硬要求（第一动作即落盘，禁止「最后一次性写」）**：
1. **开工第一件事**：先把 `虚拟团队/流转/复核报告-DS-QA-339-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md` 落盘（首行 `# 复核报告：…`，正文先写 §〇 结论=TBD + 判据清单骨架），**再开始跑探针**。
2. **每完成一项 C 判据就追加落盘一次**（C1…C11 逐项写入命令 + 输出 + 判定），不允许攒到最后一次性写——本轮之所以零落盘，就是「跑完再回」的写法。
3. **收尾三查后才允许回复**：`ls -la` 确认①报告文件存在且非空；②`DONE_DS-QA-339.md` 双件回执落 `orchestrator/v1/sessions/qa/`（front-matter `stage: test`，**不得写 `done`**，写 `done` 会被 `v1bridge` 判 `stage_mismatch` 拒收）；③报告 §〇 结论已填（非 TBD）。三查任一不过 → 先修文件，不得只回复。
4. 若可用，直接复用 `/tmp/r11_qa339/` 既有取证物（两 worktree + 四探针 + 两 fail 集）继续，不必重做已完成的 E5 隔离 A/B。

*PM · 2026-12-23 · PM-1564 · R7 追加落盘硬要求（S5「跑了不落盘」第 3 次复发，轮 2 已烧 4.79M tokens）*

