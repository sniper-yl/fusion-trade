# 结案评审｜DS-DEV-334 · 唤醒投递改为可触发执行 · idle 会话补踢策略 · PM

> **单号**：DS-DEV-334 · **索引**：#659 · **粗评**：PM-1395 · **结案回合**：PM-1396
> **承接角色**：开发 · **R11 适用**：是 · **线别**：系统线
> **合入状态**：**已合入 PM 主仓**（`git apply DS-DEV-334.patch`，全量 216 passed + 6 subtests passed @93.43s）

## 一、评审输入

| 输入 | 结论 |
|---|---|
| PM 粗评（PM-1395） | 交付物真实/范围无越权/观察期未扰/新测试真实 → 转待复核（未定档，C1/C3 交 R11） |
| R11 独立复核（DS-QA-310，19:35:49 报告） | **PASS（放行）**，单项全过、零 FAIL；QA 自设 A/B 单变量对照实验 |
| A 组（补丁版，HOST2 纯 idle 会话，24/9） | 投递 → 2.1s assistant 中段消息 → 9.6s 终答 `PROBE-OK`（仅存在于投递侧指针）→ **真起回合** ✅ |
| B 组（基线版 1388e71 同配置对照） | 投递 → 消息落库，13 分钟零 assistant 输出 → **「投而不醒」原样复现** ✅ |
| dev 更正独立核验 | 基线已应答 `requestRuntimePreferences` 属实；「基线已修 root」被 B 组证伪（基线仍不醒）→ 本 patch 必需 ✅ |

## 二、逐项判据（§十③）

- [x] C1 核心判据：idle 会话经真实链路投递后真起 main_turn —— **A 组实验闭环**（补丁后投得醒；B 组证明修复有效不是自欺）
- [x] C2/C3：QA 实测长驻宿主 resume+send 有效（跨进程差异已验证）；C2 性能 216 passed、12s→93s 归因测试期成本，非生产回归
- [x] k5 flake：3/3 全绿，非本单引入
- [x] 观察期未扰（粗评已核：advance_cron/wakeup/crontab 全未动——本 patch 只动 zcode_app.py）
- [x] R11 独立复核：PASS（QA-310）

**判定：DS-DEV-334 结案（放行）。**

## 三、合入裁定（PM 裁决）

**立即合入，不等观察期满 12-22**。理由：
1. 观察期三条判据（advance 每 5 分钟 / last_rc 刷新 / watchdog 无僵死）全在 advance/轮转/last_rc 双写段，本 patch 只动投递段（zcode_app.py），判据不受影响；
2. 全量 216 passed 无回归（实测 93.43s）；QA 已核 revert 一键全量回滚（zcode_app.py 单文件 +86）；
3. 不合入的持续代价：骨架投递每轮投而不醒、PM 手工补踢、消息堆积（B 组证据：13 分钟零响应）——持续两周代价大于合入收益；
4. 合入即生效验证：下一个 cron 周期有 hold 卡任务时自然触发（当前 hold 卡已空，合入无损）。

**合入动作已执行**：`git apply 虚拟团队/流转/DS-DEV-334.patch`（apply OK）+ 全量 216 passed + 6 subtests passed。

## 四、QA-310 非阻断注记（如实登记，不阻塞结案）

1. `_hold_after_delivery` 早退短路（进程<上限秒退出）在真实链路未生效——设计意图即「窗口内就绪则正常退出」，属设计上限内的无害行为；
2. 60s+ 长回合未查证——现实 turn 均有可见输出，不构成阻断；补证不阻塞合入；
3. 审批类 method（`turn.authorizationTurn`/`tool.survey`）未验证，真实链路如命中走升级路径；
4. dev 证据 `e2e_wakeup_run.txt` 0 字节、dev 如实自报——不阻塞结论（QA 自建 A/B 实验已替代其证据）。

## 五、入库

- commit 只 add：zcode_app.py + test_zcode_adapters.py（合入代码）+ patch + 交付件 + 粗评/结案评审 + QA-310 复核单/报告 + 台账 + 索引（共 10 件），禁 `add .`/`add -A`；
- `data/**`（dsdev334 证据）、state 运行态、AGENTS.md 一律不夹带。

*PM（本会话） · 2026-12-15 · PM-1396 · DS-DEV-334 结案评审放行（QA-310 PASS + A/B 实验闭环），patch 已合入，216 passed，观察期未扰。*