# 结案评审｜DS-DEV-336 · 投递失败兜底告警（watchdog 连续 N 轮 delivered 失败 → 主动告警）· PM

> **单号**：DS-DEV-336 · **索引**：#661 · **粗评**：PM-1402 · **R11**：DS-QA-312 · **结案回合**：PM-1403
> **承接角色**：开发 · **R11 适用**：是 · **线别**：系统线 · **基线**：`9ac53db`（交付时 HEAD `7e79563`）
> **性质**：代码单（告警能力补强），交付 2 个新文件，**零改动既有文件**

## 一、评审输入

| 输入 | 结论 |
|---|---|
| PM 粗评（PM-1402） | PASS → 转待复核（判据 1~6 全过、PM 独立复跑 38 passed/0.40s、主路径零改动、BOGUS 注入验证告警/幂等/清零闭环） |
| R11 独立复核（DS-QA-312，07:03 报告） | **PASS（放行）**，六项核验点全部独立闭环，零 FAIL |
| QA 全量独立复跑 | 233 passed / 0 failed / 90.81s，与 dev 自述**逐字一致**（唯一 flake `test_k5_dispatched_must_move` 本单不被 import，与 334 基线对照非本单引入） |
| QA 幂等独立实测 | 注入 BOGUS 连败 → 告警触发；run1/run2 两次对照告警**各一次**（run1=3、run2=2 阈值口径下均不重复）；清零后可再次告警 |
| QA 观察期未扰复验 | violations md5 `3c61a2f7…` 未变、crontab md5 未变、`git status` 关键路径仅新增 2 文件、alarm.jsonl 本单零写入 |
| QA 合入影响评估 | 仅新增 `delivery_watch.py` + `test_delivery_watch.py`，对 334/335 已落地逻辑零影响 |

## 二、结案判定（§十③ 可勾 pass 清单）

- [x] 判据 1：判据设计先检索后裁决（GitHub issues/SO/w3.org queue-retry → 固定窗口 N=3，R11 确认检索证据充分）
- [x] 判据 2：实现五项（只读 wakeup.jsonl / N=3 触发 / 复用 alarm()+watchdog / 幂等不刷屏 / 告警含单号角色轮数错误摘要建议动作）
- [x] 判据 3：可归因验证（生产注入 BOGUS session 走真实 wakeup 链，P1-P7 触发/幂等/清零；PM 与 QA 双重实测）
- [x] 判据 4：不回归（全量 233 passed，backoff 不变，投递主路径零改动）
- [x] 判据 5：观察期未扰（四源 md5 复验一致）
- [x] 判据 6：交付件/patch/取证落点合规（data/dsdev336 不入库）
- [x] R11 独立复核：**PASS**（DS-QA-312）

**→ 全部通过，结案放行。**

## 三、合入动作

- **合入**：`git apply` DS-DEV-336.patch → 新增 `orchestrator/v1/delivery_watch.py`（270 行旁路 CLI）+ `orchestrator/v1/tests/test_delivery_watch.py`（263 行 17 用例）。**主路径零改动**（wakeup.py / orchestrator.py / adapters/* / advance_cron.sh / crontab 全部未改）。
- **PM 独立合入验证**：apply → `test_delivery_watch.py + test_wakeup.py` 38 passed（PM 粗评已实测）；合入后全量 216→233 passed 由 QA 独立复跑。
- **非阻断注记处置**（QA §六）：①CLI 手动调用（`python3 delivery_watch.py --once`）属后续 watchdog 接入迭代，不影响告警能力交付 ②N=3 硬编码可后续调参，不阻塞 ③jsonl 膨胀属长期运维，不阻塞 ④交付边界：**观察期内不改 advance_cron.sh / crontab**——告警调用接线（watchdog 定时拉起 delivery_watch）**列为结案后运维动作，观察期 12-22 届满后由 PM 挂接**，本单不触观察期红线。

## 四、遗留与后续

- **观察期**：12-15→12-22 三判据继续；12-22 届满后挂接 `delivery_watch.py` 的定时调用（一行 cron 项），PM 届时执行并留痕。
- **方案 A 立单**（用户拍板路径）：常驻 app-server per role + 产出态判据（DS-DEV-337 候选），336 结案后即刻可派。
- **QA 会话僵尸实例**（17:30 僵尸回合）与常驻化方案同源，337 落地后自然消除。

*PM（本会话） · 2026-12-16 · PM-1403 · DS-DEV-336 结案放行（QA-312 PASS 全量复跑一致），delivery_watch.py 合入，定时挂接待观察期届满。*
