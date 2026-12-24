# 结案评审：DS-DEV-360（#704）+ DS-QA-344（#705）· 自流转维护批次二 · PM

> **单**：DS-DEV-360（#704）｜**R11**：DS-QA-344（#705）
> **R11 报告**：`复核报告-DS-QA-344-独立复核-DS-DEV-360维护批次二-测试质量.md`（17,290B / 21:29，结论 **PASS_WITH_CAVEAT**，7 列 Evidence Matrix；`validate_evidence_matrix` → `(True, [])`）
> **R11 回执**：`sessions/qa/DONE_DS-QA-344.md`（`stage: test`、`status: done`）
> **结论**：**PASS_WITH_CAVEAT 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #704 暂缓（停投）｜#705 待复核 |
| 台账 | DEV-113 交付 → PM-1599 粗评PASS_WITH_CAVEAT → PM-1601 放行 R11 → 本回合结案 |
| 交付件 | 交付件 10,859B/`5da6672afb90`；patch 56,496B/`48a9574d61d8`（7 文件）；R11 报告 17,290B；回执 1,532B |

## §二 PM 抽样亲核（自己重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| 1 | 取件指纹 | 交付件/patch MD5 与派单头一致；7 个 patch 文件全部已入 HEAD；`git apply -R --check` rc=0 |
| 2 | 回归 | `orchestrator/v1` 全量 **602 passed / 91 subtests（79.99s，PM 亲跑）**；R11 的「485/491 + 6 红」为不同 runner（unittest）结果，6 红均为环境预置（5 个 zcode_adapters 宿主不可用 + 1 缺 pytest），非本 patch 引入 |
| 3 | C-12 同义词（R7 更正后判据） | 真实 QA-342 报告 → `(False, ['证据矩阵表头缺列：命令、输出摘要、产物路径、mtime、size、MD5'])`；七列样例 → `(True, [])`；缺 MD5 → `(False, [...MD5])` |
| 4 | C2 标签硬编码 | `scripts/data_copy_sweep.py:208` `print(f"跳过（未超期 {KEEP_DAYS_DEFAULT} 天）：…")`——确认硬编码默认标签，与删除决策 `ctx.keep_days` 不同源（**仅显示**，不影响删除行为） |
| 5 | C4 交付描述 | `git show e135dd5:scripts/queue_ticket.py | grep -c _forbidden_domain_refs` = **0**；当前 HEAD = **2** → 该函数确为本 patch 新增，交付件 §二/§五「已有守卫→只补测」表述不实（**已 R7 更正**，见 §三） |
| 6 | C6 判据路径 | `state/poll_events.jsonl` 不存在（`ls` 无文件）；实际流水落点 `<queue_root>/_log/<date>.jsonl`（`queue_monitor.py:447/533/658`）——判据路径措辞修正 |

## §三 CAVEAT 处置

- **C2（display 标签）**：`print_plan` 硬编码 `KEEP_DAYS_DEFAULT` 标签，删除决策用 `ctx.keep_days` → 仅显示不一致，不影响删除集合/大小/跳过集。**接受为 CAVEAT**，登记为候选 **C-17**（下一维护批次把标签改为 `ctx.keep_days`）。
- **C4（交付描述不实）**：`_forbidden_domain_refs` 为本 patch 新增而非「已有守卫」。**已在交付件 §六 追加 R7（PM-1604）更正表述**（同 AR-134「补口径走 R7 追加同件」先例）；功能与测试不受影响。
- **C6（判据路径措辞）**：派单 C6 写的 `state/poll_events.jsonl` 与实际落点 `<queue_root>/_log/<date>.jsonl` 不一致；R11 已在判据内修正（「判据路径口误」），**不返工**。
- **C11（环境红）**：全量 6 红为宿主/runner 环境预置（zcode_adapters 宿主不可用 + 缺 pytest），PM 亲跑 pytest 全量 602 passed 零红 → 非本 patch 引入，**接受**。

## §四 结案动作

- 索引 #705 待复核 → **结案**；#704 暂缓 → **结案**；两卡 → **done**（QA 卡走 sync 收口）。
- **360 全链闭环**：派单 PM-1594 → 假交付判废 PM-1595 → 交付 DEV-113 → 粗评 PASS_WITH_CAVEAT PM-1599 → R11 PASS_WITH_CAVEAT DS-QA-344 → 结案 PM-1604/1605。
- **放行 361**（#706）：硬前置 #704 结案已满足 → 索引 暂缓 → 已派发 + 建卡 + advance 至 check。

*PM · 2026-12-24 · PM-1604/1605 · 结案评审 360+344*