# 派单：DS-QA-326 · DS-DEV-347 hold/_resolved 膨胀治理复评 · R11 独立复核

> **单号**：DS-QA-326　**复核对象**：DS-DEV-347（索引 #674，状态「已派发」→ 复评通过后 PM 写「待复核」）
> **派发角色**：PM（台账 PM-1490）　**承接角色**：测试/质量　**性质**：R11 独立复核
> **独立性要求**：独立会话产出，不采信 dev/PM 自述；所有数字/结论独立重跑或构造探针。

---

## §一 复核对象与基线

| 项 | 值 |
|---|---|
| 代码 | `orchestrator/v1/orchestrator.py`：`rename({ts}.md)` → `replace(_latest.md)`（+11/−3，仅 `write_hold` 归档分支；`hold_resolved` log_event 在位，advance/three_read/状态机零触达） |
| 清理脚本 | `scripts/hold_cleanup_347.py`（幂等合并，支持 `--dry-run`/`--dir`/`--no-summary`） |
| 测试 | `orchestrator/v1/tests/test_hold_cleanup_347.py`（5 例 / 25 subtests，沙箱 + monkeypatch） |
| patch | `patch-DS-DEV-347-hold-resolved膨胀治理-开发.patch`（MD5 `f24877e1a0a79302a5c8da396279d156`） |
| 交付件 | `交付-DS-DEV-347-hold-resolved膨胀治理-开发.md`（00:09:20，DEV-097） |
| 粗评 | `粗评-DS-DEV-347-hold-resolved膨胀治理-PM.md`（PM-1490） |
| 基线 | 签批时水位重算；patch 对 HEAD `71c4a18` 正向 check rc=0 |
| **未动** | advance 状态机/three_read/STAGE_ROLES/NEXT_AFTER_DONE_RECEIPT/STATE_ORDER；`history.jsonl`；纲领/索引/流水/台账/data |

## §二 复核判据（逐项独立重跑）

| # | 判据 |
|---|---|
| 1 | `env -i … pytest orchestrator/v1/tests -q` → **380 passed / 0 failed**（PM 实测；独立重跑 ≥2 轮） |
| 2 | 代码零语义改动：advance 状态机/three_read/`hold_resolved` log_event 在位/状态机流转 → `grep -cE 'advance\|three_read\|hold_resolved\|STAGE_ROLES\|NEXT_AFTER_DONE' orchestrator.py` 改动段应为 0 |
| 3 | **决定性**：`_resolved/` 跨 cron tick 不增长——**≥2 个 tick**（≥10 分钟）观察；PM 实测 **109→109**；最新文件为 `*_resolved_latest.md`（同名覆盖生效） |
| 4 | 幂等清理脚本三路径：`--dry-run` 零落盘 / 重复跑不新增 / `CLEANUP_SUMMARY_*.md` 追加重跑块 |
| 5 | patch 双向：干净 HEAD 正向 + 已应用态反向均 rc=0；MD5 吻合 |
| 6 | D:/ 空壳已清、仓内无 `m6drill_*` 残留（这两项属 347 附带清理，非本单目标） |
| 7 | 红线核：R1–R12 + R11.1；禁 `git add .`/`-A`；禁生产库复制 |

## §三 产出与落点

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-326-独立复评-DS-DEV-347-测试质量.md`
- 报告落盘即交付；PM 据报告走结案链；不代判 gate、不改索引/台账。

## §四 执行约束

- 只读复核；不改代码/纲领/索引/流水/台账；不清理任何残留；`_resolved/` 仅读（核对文件数与时间戳，不删）。
- 编号水位：DS-QA-326 为预取号（写在 #674 行备注，不建独立索引行）；若已被占用立即停手报 PM。

## §五 五要素提示词

```
📌 提示词（给 测试/质量，DS-QA-326）：
① 身份：你是 FusionTrader 的测试/质量
② 背景：DS-DEV-347 已交付（DEV-097），PM-1490 粗评通过——本单为其 R11 独立复核
③ 任务：按派单 §二 判据 1–7 独立重跑（重点：判据 3 跨 tick 观测 ≥10 分钟 拿决定性证据），产出复核报告
④ 边界：只读复核；以 patch MD5 f24877e1… 为界；不改索引/台账/纲领；不清理残留
⑤ 产出：复核报告落 虚拟团队/流转/；报告落盘即交付
```

---
**派单状态**：DS-QA-326 · 承接角色=测试/质量 · 提示词已附 · 索引 #674 保持「已派发」（复评通过后 PM 写「待复核」）。
