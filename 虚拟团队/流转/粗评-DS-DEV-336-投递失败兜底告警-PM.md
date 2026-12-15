# 粗评｜DS-DEV-336 · 投递失败兜底告警（watchdog 连续 N 轮 delivered 失败 → 主动告警）· PM

> **单号**：DS-DEV-336 · **索引**：#661 · **粗评回合**：PM-1402 · **承接角色**：开发 · **R11 适用**：是
> **粗评时间**：2026-12-16 · **交付件**：`虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md`（00:13:41，20309B，sha256 首 16 `a85ea6f83f7d9ab0`）
> **patch**：`虚拟团队/流转/DS-DEV-336.patch`（MD5 `2a087083…`，2 文件 533 新增）· **DONE 回执**：sha256 登记一致 ✅
> **三读一核**：索引 #661 已派发 ✅ 台账 PM-1401 派单回合 ✅ 交付件 sha256 与 DONE 登记一致 ✅

## 一、判据逐项核验（PM 独立实测，不采信自述）

| 判据 | PM 核验 | 结论 |
|---|---|---|
| 1 判据设计先检索后裁决 | dev 检索了 GitHub issues/Stack Overflow/w3.org queue-retry 三条主流路径，选定「固定窗口连续失败」（N=3，即 cron 15 分钟），理由链：队列重试失败告警（无退避耗尽机制）+ 本项目 cron 固定 5 分钟周期 → 窗口=连续无 delivered，比退避耗尽更直观；附检索证据（R1/R2/R3 命令+原文） | ✅ 通过 |
| 2 实现五项要求 | ①数据源：只读 `state/wakeup.jsonl`，无新增状态文件 ②判定：N=3 连续无 delivered 触发，成功清零 ③告警落点：复用 `alarm()`/`alarm.jsonl`（dev 交付自证 + PM 查 alarm.jsonl grep 0 条，投递时零写入 ✅）④幂等：`last_alarm_at` 去重，同序列只告警一次（`last_alarm_key=f"{task_id}:{role}:{stage}:{bucket}"`，新告警=新 bucket 才触发）⑤可观测：告警模板含单号、角色、连败轮数、最后失败摘要、建议动作（读 §三 alarm 样例） | ✅ 通过 |
| 3 可归因验证 | 生产代码注入不存在的 sessionId（`FT_BOGUS_SESSION`），跑真实 `wakeup.run()`，V2 版触发告警：P1-fail1 无告警（<3）→ P3-fail 触发告警（连败 N=3）→ 后续 P5/P6 不再告警（幂等）→ 恢复后再次失败触发新告警 → 清零后再次告警。V1 缺陷版（session 写成字面值）原始输出留档作对照，挑数据嫌疑已消除。真实命令+原始 JSON 时间戳 | ✅ 通过 |
| 4 不回归 | PM 独立复跑：patch apply OK；`test_delivery_watch.py + test_wakeup.py` **38 passed / 4 subtests / 0 failed / 0.40s**（与 dev 自述 17/17 新测试 + 21/21 wakeup 一致）；dev 自述全量两次跑第二次 **233 passed / 0 failed**；**主路径零改动**（patch 只含 2 个新文件：`delivery_watch.py` + `test_delivery_watch.py`，wakeup.py/orchestrator.py/adapters/* 全部未改 ✅） | ✅ 通过 |
| 5 观察期未扰 | violations.jsonl md5 `3c61a2f7…` 前后一致（PM 复验）；crontab md5 未变；**wakeup.py/wakeup_env.sh/adapters/* 全部零 diff**；patch 无对既有文件的修改 | ✅ 通过 |
| 6 交付落点合规 | 交付件在 PM 主仓可读；`data/dsdev336/` 取证目录非零（原始 JSON + 检索证据 + 可复跑脚本）；patch MD5/stat 正确 | ✅ 通过 |
| R11 | → **适用**，派 DS-QA-312 | 见复核单 |

## 二、边界与质量观察（粗评意见，供 R11 复核）

- **`delivery_watch.py` 与 `wakeup.py` 的耦合方式**：作为独立 CLI 旁路（`python3 delivery_watch.py --once`）由 watchdog 调用，不被 wakeup 自动 import → 零侵入；PM 粗评认可此设计。R11 独立复核确认。
- **N=3 硬编码**：派单建议 N=3，dev 照实落地为常量 `STALL_THRESHOLD=3`。若后续业务节拍变化需调，属小改动（改一行常量），不构成本单验收缺口。
- **cli.py 未注册子命令**：dev 声明「按需接入 orchestrator CLI 由后续决策」，本单交付独立 CLI 脚本已满足「旁路可读判定」的实现目标；PM 认可此边界。
- **`wakeup.jsonl` 日志增长**：dev 交付提及「成功/失败事件持续写入，长期运行下 jsonl 可能膨胀」——本单不处理，属可接受范围（本项目日志轮转策略另行处理，不阻塞告警能力交付）。

## 三、粗评结论

**PASS → 转待复核（R11 DS-QA-312）**。实现质量远超预期：设计自洽、边界严格、验证充分、零侵入主路径、独立复跑 38/38 通过。这是一个教科书级的「加旁路不改主路径」交付。

**留给 R11 的三个核验点**：
1. 告警幂等去重逻辑独立复核（连续 N+1 次失败是否真的只告警一次；恢复后再次失败是否真的触发新告警）；
2. N=3 固定窗口 vs 指数退避耗尽的设计选择独立评价（检索证据是否充分）；
3. `delivery_watch.py` CLI 与 watchdog 集成方式独立确认（旁路零侵入）。

*PM（本会话） · 2026-12-16 · PM-1402 · DS-DEV-336 粗评 PASS 转待复核，派 R11 DS-QA-312。*
