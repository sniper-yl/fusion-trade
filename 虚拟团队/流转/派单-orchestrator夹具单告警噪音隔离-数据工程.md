# 派单 · DS-DE-268 · orchestrator 夹具单告警噪音隔离 · 数据工程

- 派单人：协调线 PM
- 承接：数据工程会话
- 日期：2026-12-05
- 索引号：#553（待 PM 落索引表）

## 〇、提示词（场景 B · PM 直接派单）

```
📌 提示词（给 数据工程，DS-DE-268）：
① 身份：你是 FusionTrader 的 数据工程
② 文件：/home/super/workbuddy/fusion-trade/虚拟团队/流转/派单-orchestrator夹具单告警噪音隔离-数据工程.md
③ 性质：新派单
④ 必读：
   1. 派单文件 §一~§五（本文件）
   2. orchestrator/v1/state/alarm.jsonl（存量告警现状）
⑤ 交付：夹具单告警分流 alarm_fixture.jsonl + 存量 17 条迁移 + 巡检适配，验收见 §三
注：本提示词为执行凭据，对应正式派单文件已落盘（台账回合 PM-977）。执行范围以派单文件 §一、§五 为限，超出即停手报 PM。
```

## 一、背景（前置核实）

DS-DE-244 是编排器自测夹具单（index_override 指向 tests/fixtures/dsdev055/ 假索引/假台账），每次测试重跑会产生漂移告警（alarm.jsonl 累计 17 条 index_regress/drift），这些是**漂移探测器按设计正常工作的测试产出**，混在真实告警流里干扰每日巡检判读。

## 二、任务

1. 告警分流：orchestrator 写 alarm.jsonl 时，对夹具单（判定标志：task json 的 index_override 含 `tests/fixtures/`）的告警写入独立文件 `alarm_fixture.jsonl`，不混入主告警流
2. 存量迁移：将现有 alarm.jsonl 中 DS-DE-244 的 17 条告警迁入 alarm_fixture.jsonl，主流清零（迁移留痕：迁入文件首行加注释行标明迁移时间+来源）
3. 巡检适配：`scripts/_freshness_audit.py` 或巡检脚本如需读告警，明确只读 alarm.jsonl（真实告警），夹具告警单列可查
4. 不动 DS-DE-244 任务单本身（dev/await_done 态是 E3 倒挂反例设计，勿改状态文件）

## 三、验收判据

1. alarm.jsonl 中 DS-DE-244 条目数=0，alarm_fixture.jsonl 含全部 17 条 + 迁移注释行
2. 再跑一次夹具测试 → 新告警只落 alarm_fixture.jsonl，主流无新增
3. 真实任务（如 DS-DEV-052）告警仍正常落 alarm.jsonl
4. DS-DE-244 task json 与 hold/DS-DE-244.md 零改动（git diff 验证）

## 四、交付件要求（三必答）

- 数据口径声明：夹具告警判定标志（index_override 含 tests/fixtures/）与分流规则
- 指标来源声明：改动文件清单（orchestrator 告警写入逻辑 + 迁移脚本）
- 未成交：无

## 五、边界

- 禁改 orchestrator 状态机流转逻辑本身（只动告警分流，不动流转）
- 禁手工改 DS-DE-244 状态消音（红线 R1）
