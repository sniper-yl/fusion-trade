# 粗评：DS-DEV-362 · 自流转执行与返工自动发票 · PM

> **单**：DS-DEV-362（#708，已派发→待复核）｜**回合**：PM-1614
> **交付**：`交付-DS-DEV-362-自流转执行与返工自动发票-开发.md`（8,499 B / MD5 `866b2330f914d6365b5f7add5b58f9a8`）+ `patch-DS-DEV-362-自流转执行与返工自动发票-开发.patch`（49,102 B / MD5 `f9004b90e928ab64cab3531c1cdf2739`，4 文件）+ 回执 `DONE_DS-DEV-362.md`（`stage: check`、`status: done`）+ 台账 DEV（取号见文末）+ PM 收件摘要
> **结论**：**PASS**（E1–E5 + N1–N4 全过；patch 可应用；K-1 零命中；全量回归零新增失败）
> **放行**：**DS-QA-346（#709）**；#708 索引置「待复核」

---

## A. 流程 / 交付面（PM 独立重跑，不采信自述）

| # | 核项 | 实测 |
|---|---|---|
| A1 | 受理闸门 | 卡 `pm-review`、`pm_step=review`（`sign accept` 已过：交付件齐全 + 首行/三必答） |
| A2 | 四件齐 + MD5 | 交付件 8,499 B / `866b2330f914d6365b5f7add5b58f9a8`；patch 49,102 B / `f9004b90e928ab64cab3531c1cdf2739`；回执 `DONE_DS-DEV-362.md`（`stage: check`、`status: done`）；PM 收件摘要 `DS-DEV-362`——与交付件登记值逐项一致 |
| A3 | patch 可应用性 | 基线 `0990313`：`git apply --check` rc=0；`git apply` rc=0；解出物 4 文件与工作区逐字节相同 |
| A4 | outbox 一致性 | PM 主仓 `交付-...md` / `patch-...patch` 与 `_queue/outbox/DS-DEV-362.1/` 同字节（cmp 通过） |
| A5 | K-1 禁改域 | 交付件与 patch 全文 grep：`data/` 0、`SL-*` 0、`虚拟团队/纲领/*.md` 0 |
| A6 | 三必答 | `数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 三字面串均在位 |
| A7 | Evidence Matrix | `## Evidence Matrix` 段 + 七列表头 `E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5`，E1–E5 行首恰为 E1…E5 |
| A8 | 首行 | `# 交付：DS-DEV-362 · 自流转执行与返工自动发票` |

---

## B. 独立复跑（PM 亲自执行，不采信自述）

| # | 项 | 命令 | 结果 |
|---|---|---|---|
| B1 | 新增测试 | `cd /tmp/accept362/orchestrator/v1 && python -m pytest -q tests/test_dev362_auto_issue.py` | **15 passed**（1.44s） |
| B2 | 受影响脚本/适配器回归 | `python -m pytest -q scripts/test_dev361_unit.py orchestrator/v1/tests/test_zcode_adapters.py` | **47 passed**（20.28s） |
| B3 | 全量 v1 回归 | `python -m pytest -q tests/`（clean baseline + patch） | **526 passed, 89 subtests**（72.12s），**0 新增失败** |
| B4 | patch 应用 | `git apply --check` / `git apply` @ `0990313` | rc=0 / rc=0 |
| B5 | 独立 claim 子进程 | 交付件 E4：骨架出票 → 真 `queue_monitor --dry-run` 检出 → 隔离进程真 `queue_ticket claim` 领到 `claimed/dev/DS-DEV-362.1.md`，时间链可复跑 | 通过（非 mock 发票/不 mock claim） |

---

## C. 判据对照（派单 §三 E1–E5 / N1–N4）

| # | 判据 | PM 判定 | 依据 |
|---|---|---|---|
| E1 | 首次进入自动生成待办票 + 漏票补齐 | PASS | B1（TestE1）+ 交付件 E1 证据 |
| E2 | 返工/恢复各只发 1 张，旧轮保留 | PASS | B1（TestE2）+ 交付件 E2 证据 |
| E3 | 并发幂等、中断恢复、不抢租约 | PASS | B1（TestE3）+ 交付件 E3 证据 |
| E4 | 隔离链真实 claim（非进程启动冒充） | PASS | B1（TestE4）+ B5 真 CLI 串起 |
| E5 | 全量回归零新增失败 + M2 兼容 | PASS | B3（526 passed，0 新失败） |
| N1 | 暂缓/未放行/QA/PM/结束态不投 | PASS | B1（TestN1） |
| N2 | 指针错/角色不符/三读阻断不投 | PASS | B1（TestN2） |
| N3 | 已 DONE/已领租约未过/死信不补发不抢 | PASS | B1（TestN3） |
| N4 | 已发未领时暂缓→恢复仅新轮可领 | PASS | B1（TestN4） |

---

## D. 越权 / 范围核验

- patch 文件域 = 4 个许可文件（`ticket_bridge.py` 新增、`orchestrator.py`、`queue_ticket.py`、`test_dev362_auto_issue.py` 新增），与派单 §二 一致。
- 工作区中段曾出现 `queue_monitor.py` / `agents.yaml` / `test_dev361_unit.py` 的改动，**最终 patch 已回退**，未入交付；PM 在受理时确认最终 patch 仅含 4 文件（B4 apply 通过）。
- `wakeup.py`、`orchestrator.py` 之外的通道文件未被 362 改动；`data/` 未写；R3 未消耗；策略线零触碰。

---

## E. PM 判定

**PASS** — 无 CAVEAT。交付件、patch、回执、MD5、可应用性、 forbidden domain refs、三必答、Evidence Matrix、全量回归均独立复跑通过；E1–E5 与 N1–N4 的隔离探针真实可复跑。

**放行 DS-QA-346（#709）** 作 R11 独立复核；#708 索引置「待复核」。

*PM · 2026-12-25 · PM-1614 · 粗评 PASS*
