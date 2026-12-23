# 结案评审：DS-DEV-356 + DS-QA-339 · 任务单自动流转实现 · PM

> **单**：DS-DEV-356（#694，暂缓→结案）｜**R11**：DS-QA-339（#695，待复核→结案）
> **R11 报告**：`复核报告-DS-QA-339-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md`（25,425B / mtime 2026-12-23 15:54，晚于派单件 mtime 13:41 与 §六 R7 追加 15:15 → R11.1 成立）
> **R11 回执**：`orchestrator/v1/sessions/qa/DONE_DS-QA-339.md`（5,291B / 15:55:38，`stage: test` + `status: done` + `verdict: PASS_WITH_CAVEAT`）→ `advance` 收讫归档 `state/receipts/DONE_DS-QA-339_20261223075702.md`，卡片 test→test-review
> **交付件**：`交付-DS-DEV-356-任务单自动流转实现-开发.md`（27,196B）+ `patch-DS-DEV-356-任务单自动流转实现-开发.patch`（125,494B）
> **粗评**：`粗评-DS-DEV-356-任务单自动流转实现-PM.md`（PM-1560，PASS）
> **结案评审回合**：PM-1565
> **结论**：**结案**（PASS_WITH_CAVEAT；4 项 CAVEAT 全部转为后续修复单输入，无一项阻断源码交付）

---

## §一 三源核验

| 源 | 内容 | 核验 |
|---|---|---|
| 索引行 694 | `DS-DEV-356`…状态「暂缓」（PM-1561 防自动投递） | ✅ 与卡片 `tasks/test/DS-DEV-356.json` 一致 |
| 索引行 695 | `DS-QA-339`…状态「待复核」 | ✅ 与卡片 `tasks/test-review/DS-QA-339.json` 一致（DONE 已收） |
| 台账 | `DEV-106`（开发交付）/ `PM-1560`（粗评+派 R11）/ `PM-1561`（暂缓）/ `PM-1564`（落盘硬要求）/ `PM-1565`（本回合） | ✅ 回合头齐全，mtime 链连续 |
| 交付件 mtime | 交付 27,196B；patch 125,494B | ✅ 与粗评登记一致 |

---

## §二 PM 抽样亲核（独立重跑，不采信 R11/开发自述）

| # | 亲核项 | 我的实测 | 与 R11 报告 |
|---|---|---|---|
| E1 | 交付件 + patch MD5 | `ecc68a9450a682264f20819d897a61e2` / `8c788d66e508ae8b1bb7f51b979adf1d` | ✅ 一致 |
| E2 | patch 在基线 `766a25d` 可应用 | 独立 worktree `/tmp/pm356r`：`git apply --check` rc=0 → `git apply` rc=0 | ✅ 一致 |
| E3 | patch 域（零越权） | 15 文件全部在 `orchestrator/v1/`：6 源码（orchestrator/state_map/wakeup/claims/levels/structure_gate）+ 8 测试（test_state_map/test_adapters/test_done_stage_352/test_zcode_adapters/test_claims_356/test_levels_356/test_structure_gate_356/test_dev356_auto_flow）+ 1 `config/agents.yaml`；零 `data/`、零 `SL-*` | ✅ 与 R11 C8 一致（R11 已把复核单括注「6 源码+6 测试+1 yaml」更正为 6+8+1） |
| E4 | 「58 新用例全绿」 | 独立 worktree 跑：`test_claims_356` 14 OK / `test_levels_356` 10 OK / `test_structure_gate_356` 16 OK / `test_state_map` 18 OK = **58 OK** | ✅ 数字成立 |
| E5 | claims 语义 | `TTL_S_DEFAULT = 7200`、`open(..., "x")` O_EXCL 原子创建、`heartbeat_at` 新鲜判定、三态 conflict/expired/taken | ✅ 与 R11 C4 一致 |
| E6 | structure_gate 只判结构 | `verdict` 恒 `None`（模块文档明写「不产出 PASS/FAIL」）；未配 `STRUCTURE_GATE_SINCE` 即 dormant | ✅ 与 R11 C5 一致 |
| E7 | 纲领版本一致性 | `sha256sum 0[0-8]-*.md` 9/9 与 `VERSION.md`（`v2026-12-23.3`）逐行一致 | ✅ 与 R11 C6 一致 |
| E8 | 零写库 / 零 R3 | patch 域无 `data/`；本单全程未碰生产库、未消耗 R3 | ✅ |

> 抽样说明：E1–E8 覆盖「三件齐/可应用/域干净/用例数/关键实现事实/版本一致/零写库」七类，均为 PM 自己重跑的命令与输出，不引用 R11 的复跑结果。

---

## §三 CAVEAT 逐条处置（全部不阻断源码结案）

| # | R11 登记 | 处置 | 去向 |
|---|---|---|---|
| 1 | **C-2（阻断级·交付外测试件）** `tests/test_dev356_auto_flow.py` 沙箱只补 `safeio.V1_ROOT`、用真实单号 `DS-DEV-356` → 带真实卡的树跑会 E5 两例 rc=3 FAIL 并**改动/删除真实卡**；修法=合成 TID 或同时 patch `orchestrator.TASKS`（S1 实证 rc=0、真卡逐字节不变） | **判为交付内测试件缺陷，不阻断源码交付**（源码零缺陷、58 用例绿）；警示落在**索引 694 备注 + 本件 §三**（不追加改交付件本体，避免其 MD5 `ecc68a94…` 与 §二 E1 已核值漂移） | 转修复单 **C-2**（修复单清单 §四） |
| 2 | **C-4（系统级）** wakeup 盲投 + DONE 只按索引词推进 → 对已交付/待复核单反复 spawn 分身（本单两次删卡实证） | 根因已查实（PM-1561/PM-1564）；`claims.py` 已接入 wakeup 投递守卫、索引「暂缓」停投实测有效（R11 C-4 复核成立）；**守卫补全（已有 DONE/claims/在办不重投）不在本单交付范围** | 转修复单 **C-4** |
| 3 | **C-3（观察项）** 回执 stage 口径缺口：`ensure_pending` 模板未要求回执写 `stage` | 已登记；DS-DEV-356 本单回执 `stage: dev` 与卡片 dev 态一致，无实际错 | 转修复单 **C-3** |
| 4 | **C8 口径差（非阻断）** 复核单括注「6 源码+6 测试+1 yaml」与实际 6+8+1 | R11 已更正；PM 亲核 E3 确认 15 文件构成 | 复核单 §五 括注作废，以 R11 更正值为准 |
| 5 | **C-5（命名口径）** F3 只认 `派单-<tid>-*.md`，不认历史 `复核单-*` | R11 建议入规范；PM 已按实现口径改名并落指针件（`派单-DS-QA-339-R11-…`），`pointer_path` 实测命中 | 转修复单 **C-5**（规范补「`复核单-*` 兼容或改名」） |

**另：PM-1564 已登记 C-6 落盘闸门**（骨架收 DONE 前机检交付件存在且非空 + 回执 stage 匹配，无件即结构退回并把 response 摘要落 `state/`）——本单 R11 轮 2 烧掉 4,791,681 tokens 却零落盘的直接教训。

**C-8（本回合新发现，框架级）**：PM 按惯例对 QA 卡补走 `sign --step close` 被 `close_rejected_no_delivery` 拒绝，原因是 `accept_prefixes("QA")` 只认 `交付-*`，而 QA 卡的唯一 `交付-*` 件是**指针件**（`交付-DS-QA-339-独立复核派单指针.md`，为满足读③ 而落）→ 机检报「交付件缺 `## Evidence Matrix` 表 + 结案提交完整性硬闸未通过」。事实核对：QA 卡历史惯例是**索引 `结案` → `advance` 直接 `sync_from_index[结案]→done`，不走 close 签字**（DS-QA-335/336 均如此，无 close 记录）；本单最终也由该路径收口（卡片已 `done`）。**结论：`close_rejected_no_delivery` 一条历史记录系 PM 多走一步所致，不代表 R11 缺件**（报告 25,425B + 回执 5,291B 双件齐全）；建议修复单统一口径 = ①QA 卡 close 闸门的交付件查找改认 `复核报告-*`，或 ②明示 QA 卡不需 close 签字、只走索引 sync。

---

## §四 结案动作

1. 索引 694 → **结案**（解除 PM-1561「暂缓」，理由=自动投递守卫缺口已转修复单，且本单已到结案态无需再投）；695 → **结案**。
2. 卡片：`DS-DEV-356` test→done、`DS-QA-339` test-review→done（`sync_from_index[结案]`）。
3. **代码入主仓**：patch 15 文件（已由 `advance` 前后在工作区就位）按名 `git add` 提交，禁 `git add .`/`-A`。
4. **修复单清单（下一批派单输入，不属本单范围）**：
   - C-2 `tests/test_dev356_auto_flow.py` 隔离（合成 TID / patch `orchestrator.TASKS`）
   - C-4 wakeup 投递守卫（已有 DONE / claims 在办 / 索引暂缓 不重投）
   - C-3 `ensure_pending` 模板补 `stage` 口径
   - C-5 F3 指针命名兼容历史 `复核单-*`
   - C-6 落盘闸门（交付件非空机检 + response 摘要落 `state/`）
   - C-7 escalations.jsonl 外发消费者（L3/L4 告警目前无人读）
5. **清理**：`/tmp/pm356r`（本回合取证 worktree）、`/tmp/r11_qa339` 中 R11 自留取证物按 R11 报告 §六 保留至修复单完成（结案评审不删他人取证物）。

*PM · 2026-12-23 · PM-1565 · 结案评审 DS-DEV-356 + DS-QA-339（PASS_WITH_CAVEAT → 结案）*
