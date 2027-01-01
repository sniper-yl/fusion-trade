# 报告：DS-DEV-734 token 降本对照（准星，2027-01-01）

## 结论先行

**单任务 token 因果对照：数据不足，不能给出可信降幅数字。** 能确认的是启动词字节数下降与每请求 system 字节的通道差异；不能确认的是「瘦身使单任务 token 下降 X%」。原因见 §三。谁再报一个百分比，都是猜的。

## 一、已确认事实

### 1. 启动词字节（git 实测）
- DS-DEV-734（2026-12-30 结案 c73fe0d2）只瘦身 tester.md：7,421B → 2,021B；其余 6 份未动，7 份合计当时 56,831B。
- 2027-01-01 全员瘦身（c670fdac）：7 份合计 60,738B → 14,491B（证据件《证据-20270101-单例锁checkpoint与启动词瘦身-准星.md》）。
- 同日 e4445aab 后 7 份回涨至合计 18,450B（每份 2,392–2,980B），现行值以此为准。

### 2. magpie usage 实测（210 机 usage.jsonl + 归档，104,775 条，2027-01-01 23:23 截取）
每请求 system 字节中位数（up_parts.system）：
- zcode 通道：12-23~27 为 82,500B；12-28~30 为 58,065B；12-31 为 64,268B；01-01 为 73,069B。
- codebuddy 通道（12-28 起）：14,609B / 14,809B / 14,507B，基本不变。
- CLI 通道（12-29 起）：19,884B / 19,338B / 20,278B，基本不变。

每请求 input / cache_read（in+cache 合计/req）：
- zcode：100,005 → 79,833 → 101,367 → 107,886（无单调下降）。
- codebuddy：— → 93,284 → 92,667 → 94,442（持平）。
- CLI：— → 62,445 → 48,167 → 105,327（01-01 反升，常驻长会话拉高）。

### 3. 瘦身前单任务基线（oneshot 日志，token_usage_report.py 实跑）
- 日志全部停在 2026-12-24（zcode oneshot 时代），瘦身后无同口径日志：队列 jsonl（12-25~01-01）usage 字段 0 条，poll 日志无 inputTokens。
- 基线量级：QA test 阶段单任务 input 2.4M–14.7M、请求 50–170 次（如 DS-QA-341 test-review 13,933,374 in / 166 req；DS-QA-343 test 2,956,007 in / 61 req）。

## 二、推断（标明是推断）

- 启动词瘦身的理论上限：tester 省 5,400B、全员平均每角色省约 6,600B。按中文约 3B/token 粗估，每请求省约 1,800–2,200 token 上下文；一单 80 次请求约 15 万 token 上下文量级。相对单任务 input 数百万、cache_read 数千万，这是个位数百分比，且大部分落在 cache_read（缓存命中）而非新增 input，实际计费节省更小。
- system 字节的大头不是 agents/*.md：codebuddy system 约 14.5KB 且瘦身前后不变，zcode system 58–82KB 且 01-01 反升。启动词在 system 里的占比小，瘦身效果被通道框架与会话历史淹没——这与「瘦身后 system 中位数没降」的实测一致。

## 三、为什么不能做单任务对照

1. **无单号归属**：magpie usage 有 session/agent/model，无 tid/role；常驻会话一会话多单，无法拆到单任务。
2. **无同口径前后样本**：瘦身前 usage 在 oneshot 日志（zcode），瘦身后通道已换 codebuddy/CLI 常驻，通道、模型、缓存策略全变，混杂因素远大于瘦身效应。
3. **全员瘦身只有 1 天样本**（01-01），且同日叠加常驻唤醒、单例锁、敏感过滤、签字归属等多项变更，任务结构也不同（假期、SL 线收尾）。
4. 734 试点（tester）从未按交付件模板跑过试点单对照（模板表至今为空），试点顺延的 DS-QA-370 未见对照记录。

## 四、要拿到可信对照，需要补的采集（建议）

1. magpie usage 增加 tid/role 透传（请求头或 callerKey 按角色拆分），或骨架在 seal 时把 session↔tid 映射落盘。
2. 固定通道与模型，选同类单（如 R11 复核）瘦身前后各 ≥5 单，用 token_usage_report.py --compare --gate 0.30 判读；30% 门槛按 §二推断大概率达不到，建议门槛改按「每请求 system 字节」或「cache_read/req」设。
3. 在此之前，token 降本的真实大头在别处：cache_read/req 约 7万–10万、长会话历史累积、请求次数（单任务 50–500 次）。启动词瘦身是卫生项，不是主力项。

## 附：数据来源
- 210 机 ~/.config/magpie/usage.jsonl（27,555 条）+ usage-archive 2 包，聚合脚本口径：按日×agent，system/tools 取 up_parts 中位数。
- 80 机 orchestrator/v1/state/oneshot/（100 文件）经 scripts/token_usage_report.py 实跑。
- git：c73fe0d2（734 结案）、c670fdac（全员瘦身）、e4445aab（回涨）。
- 备份：虚拟团队/流转/_evidence/准星-734-345-20270101231931/
