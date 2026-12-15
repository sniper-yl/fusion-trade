# 复核单｜DS-QA-312（独立复核 DS-DEV-336）· 测试/质量

> **单号**：DS-QA-312 · **被复核单**：DS-DEV-336（#661，投递失败兜底告警 · watchdog 连续 N 轮 delivered 失败 → 主动告警）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-16 · **索引**：#661（待复核）· **台账**：PM-1402
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md`（00:13:41，20309B，sha256 首 16 `a85ea6f83f7d9ab0`）
- patch：`虚拟团队/流转/DS-DEV-336.patch`（MD5 `2a087083…`，2 文件 +533 新增：`delivery_watch.py` + `test_delivery_watch.py`）
- 派单：`虚拟团队/流转/派单-DS-DEV-336-投递失败兜底告警-开发.md`（PM-1401，基线 012fa2c）
- 粗评：`虚拟团队/流转/粗评-DS-DEV-336-投递失败兜底告警-PM.md`（PM-1402）
- 基线：`9ac53db`（派单基线 012fa2c，patch 在 9ac53db 上 apply OK）
- 证据：`data/dsdev336/`（生产注入 BOGUS session 验证 P1-P7 原始 JSON + 检索证据 + 可复跑脚本；不入库）

## 二、PM 粗评结论（PM-1402，供 R11 参考，不替代独立复核）

**PASS 转待复核**。判据 1~6 全过；PM 独立复跑：patch apply OK + `test_delivery_watch.py + test_wakeup.py` 38 passed/4 subtests/0 failed/0.40s；主路径零改动（patch 仅 2 个新文件）；violations md5 未变。设计自洽、边界严格、验证充分——PM 粗评定为「教科书级加旁路不改主路径交付」。

**PM 独立抽验**：①告警幂等（连续 N+1 只告警一次，恢复后触发新 bucket 告警，清零）②检索证据充分③旁路零侵入 watchdog 集成方式。

## 三、R11 核验点（粗评移交 + 复核单要求）

1. **全量独立复跑（PM 只跑了 38 用例子集）**：
   - patch apply OK 到独立 worktree；
   - 全量 `pytest orchestrator/v1/tests` 复跑 ≥ dev 自述的 233 passed/0 failed（已知 flake `test_k5_dispatched_must_move` 不被本单 import）；
   - `test_wakeup.py` 21 passed（backoff 行为不变）。

2. **N=3 固定窗口 vs 指数退避耗尽的设计选择独立评价**：dev 检索了 GitHub issues/SO/w3.org queue-retry 三条路径，选定固定窗口，给出理由链——R11 独立评价检索证据是否充分，是否需要补退避耗尽机制。

3. **告警幂等去重逻辑独立复核**：
   - 连续 N+1 次失败是否真只告警一次；
   - 恢复后再次失败是否真触发新 bucket 告警；
   - 清零后是否能再次触发；
   - 多角色并发失败（pm/dev/qa 同时触发）是否正确 bucket 分组。
   - dev 交付含生产代码注入 BOGUS session 的 P1-P7 原始 JSON，可直接用脚本重跑复现。

4. **`delivery_watch.py` CLI 与 watchdog 集成方式独立确认**：旁路零侵入（独立 CLI 脚本 `python3 delivery_watch.py --once`，由 watchdog 调用，不被 wakeup 自动 import）。

5. **观察期未扰复验**：`state/violations.jsonl` md5、crontab md5、`git diff --name-only` 关键路径（adapters/tests/wakeup.py/advance.py/advance_cron.sh）实测。

6. **合入影响评估**：验证单零改动既有文件，合入仅新增 2 个文件，对 334/335 已落地逻辑零影响。

## 四、报告要求与边界

- 亲跑核验，不采信 PM 粗评与 dev 自述；结论 **PASS / PASS_WITH_CAVEAT / FAIL** 三选一（FAIL 按纲领 01 §三⑤ 回边）。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-312-独立复核-DS-DEV-336-测试质量.md`，台账自取 QA 线号（DS-QA-312）。
- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。

📌 提示词见会话正文（场景 B · PM 正式派 R11）。

*PM（本会话） · 2026-12-16 · PM-1402 · DS-QA-312 复核单派发（R11 独立复核 DS-DEV-336）。*
