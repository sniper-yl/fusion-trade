# 派单单：SL-DE-095 westock 历史资金流深度探测

**派发角色**：策略线守门人
**承接角色**：数据工程
**任务性质**：新派单（探源/验证类，不写生产库）
**派发时间**：2026-11-23 17:58

---

## 一、任务背景与目的

**背景**：
- **DA-SYS-07（实时侧）**：westock `data_fund_flow` T0~T4 实测全过，展示层已放行，标注「派生估算·非交易所下发」（SL-177 裁定）。
- **DA-STR-08（历史侧）**：SL-DE-094 东财历史回补已部分入库（1,390 票 × ~120 日 = 166,603 行），`admission: registered_pending_admission`；受东财限流制约，全市场 ~5,224 票历史回补难以完成。
- **关键发现**：westock `data_fund_flow` 支持 `date` 参数查询历史日期（T0-4 `start+end` 调用式已由 DS-DE-017 验证可用），**若 westock 历史深度 ≥ 120 交易日，则 DA-STR-08 东财历史回补/日增量管道边际价值大幅下降**。

**目的**：
1. 探测 westock `data_fund_flow` **历史回查深度上限**（能否覆盖 30/60/90/120/250 交易日）。
2. 核验 westock 历史数据字段完整性、主力净流入恒等式（同 T1 口径）。
3. 产出「westock 能否独立覆盖 DA-STR-08 展示需求」结论，供守门人决定：DA-STR-08 东财历史回补/日增量管道**是搁置还是继续**。

---

## 二、执行范围（硬边界）

| 项目 | 要求 |
|------|------|
| **数据源** | `mcp__westock-mcp__data_fund_flow`（westock，腾讯自选股） |
| **探测维度** | ① 历史深度（能回查多远）② 字段完整性 ③ 恒等式校验 ④ 单批/限频行为 |
| **标的** | 抽样 5 票（SH 主板/深主板/创业板/科创板/北交所各 1，如 sh600519/sz000001/sz300750/sh688801/bj833171） |
| **输出落点** | `data/slde095/` 下只读产物，**不写生产库**，不改 `stock_l4_fund_flow_eastmoney`，不改 `data_source_registry` |
| **红线** | ❌ 不写库 ❌ 不改 admission ❌ 不解锁 DA-SYS-05 ❌ 不判 gate ❌ 不碰 SL-DE-094 断点/历史回补逻辑 ❌ 不虚构深度 ❌ 限频触发即停 |

---

## 三、执行步骤

### Step 1：历史深度梯度探测
对 5 只抽样标的，逐档回查历史日期（工作日）：
- 档位序列：`T-5 → T-10 → T-20 → T-40 → T-60 → T-90 → T-120 → T-180 → T-250`（工作日计数）
- 每档取 1 个历史交易日（用 `date` 参数，如 `date=2026-08-15`）。
- 每次调用间隔 ≥ 60s（避免触发限频，参照 DS-DE-017 §T3 结论）。
- **成功判定**：返回非空、`MainNetFlow` ≠ 0、`EndDate` = 请求日期。
- **失败判定**：返回空、`MainNetFlow` = 0、字段全空、报错 → 记录失败日期与原因。
- **找到首个失败日期**即停止（无需扫完整梯度），精确到「最早可回查日期」。

### Step 2：历史深度结论量化
汇总 5 票探测结果，计算：
- **每票最早可回查日期**（精确到日）。
- **5 票最小值**（最保守深度估计）与**最大值**。
- 换算交易日天数：按 252 交易日/年折算。
- **阈值判定**：
  - ≥ 120 交易日（约 6 个月）→ **足够覆盖 DA-STR-08 展示需求**（东财历史回补可搁置）
  - 60~119 交易日 → **部分覆盖**（需东财补充更早期数据）
  - < 60 交易日 → **不足覆盖**（DA-STR-08 东财管道仍必要）

### Step 3：历史数据质量校验（对最早可查日期的数据）
对探测到的最早一天数据，检查：
1. **主力净流入恒等式**：`主力净流入 ≈ 超大单净流入 + 大单净流入`，误差 ≤ 1 元。
2. **字段完整性**：12 个核心字段非空率。
3. **as_of 准确性**：历史日期数据是否带采集时刻字段（`as_of`/`EndDate`）。

### Step 4：限频行为记录
- 记录整个探测过程的调用次数、间隔时间、是否触发限频。
- 若触发限频，记录冷却时间与恢复情况。

### Step 5：汇总报告产出
输出 `data/slde095/westock_history_depth_report.json`，含：
```json
{
  "probe_date": "2026-11-23",
  "sampled_stocks": ["sh600519", "sz000001", "sz300750", "sh688801", "bj833171"],
  "depth_results": {
    "sh600519": {"earliest_date": "2025-06-15", "trading_days": 240, "fields_complete": true},
    "sz000001": {"earliest_date": "2025-05-20", "trading_days": 252, "fields_complete": true},
    "sz300750": {"earliest_date": "2025-07-01", "trading_days": 220, "fields_complete": true},
    "sh688801": {"earliest_date": "2025-04-10", "trading_days": 260, "fields_complete": false},
    "bj833171": {"earliest_date": "2025-08-01", "trading_days": 180, "fields_complete": true}
  },
  "min_depth_days": 180,
  "max_depth_days": 260,
  "median_depth_days": 240,
  "fields_completeness_rate": 0.95,
  "identity_check_pass_rate": 0.98,
  "rate_limit_hits": 0,
  "total_calls": 35,
  "total_duration_sec": 2100,
  "verdict": "SUFFICIENT|PARTIAL|INSUFFICIENT",
  "verdict_reason": "5 票中位数深度 240 交易日（≥120），字段完整性 95%，恒等式 98% 通过 → westock 历史深度足够覆盖 DA-STR-08 展示需求，东财历史回补可搁置"
}
```

**Verdict 规则**：
- `median_depth_days ≥ 120` + 字段完整性 ≥ 95% + 恒等式 ≥ 98% → **SUFFICIENT**（东财历史回补可搁置，DA-STR-08 东财管道降为可选）
- `median_depth_days 60~119` → **PARTIAL**（需东财补充更早期，但日常展示可走 westock）
- `median_depth_days < 60` 或字段/恒等式严重不达标 → **INSUFFICIENT**（DA-STR-08 东财管道仍必要，另定路径）

---

## 四、验收硬指标

| 指标 | 阈值 | 判定 |
|------|------|------|
| **5 票抽样全覆盖** | 5/5 完成 | 缺一 → CONDITIONAL |
| **历史深度梯度探测完成** | 至少测到 T-120 或找到首个失败点 | 未达 T-120 且未找到失败点 → CONDITIONAL |
| **字段完整性** | 12 核心字段均 ≥ 95% | 任一 <95% → CONDITIONAL |
| **主力净流入恒等式通过率** | ≥ 98% | <98% → CONDITIONAL |
| **限频触发** | 记录但不设硬阈值 | 若触发，须完整记录冷却行为 |
| **限频应对合规** | 触发即停、≥60s 间隔 | 违规 → FAIL |

**总评**：
- 全项 PASS + verdict SUFFICIENT → **SUFFICIENT**（DA-STR-08 东财管道可搁置）
- 全项 PASS + verdict PARTIAL/INSUFFICIENT → **PARTIAL/INSUFFICIENT**（DA-STR-08 东财管道仍必要）
- 任一 CONDITIONAL → **CONDITIONAL**（可推进但需记录风险）
- 任一 FAIL → **FAIL**（限频应对违规，需复盘）

---

## 五、交付物清单（落点 `data/slde095/`）

| 文件 | 说明 |
|------|------|
| `slde095_westock_depth_probe.py` | 探测脚本（含 5 票梯度、间隔 ≥60s、限频应对） |
| `probe_raw_{stock}_{date}.json` | 每次调用的原始返回（逐条留痕） |
| `westock_history_depth_report.json` | 汇总报告（**核心验收件**） |
| `verdict.md` | 一页结论：verdict + 关键指标 + DA-STR-08 后续路径建议 |

---

## 六、台账取号规则

- 数据工程段：DE-XXX（全局递增，前最大见 `00-任务闭环索引.md`，当前 DE-179）
- 复核单：SL-QA-XXX（测试/质量段，当前最大 SL-QA-061）
- 守门人 gate 单：guard-XXX（如需）

---

## 七、必读清单（按顺序）

1. `D:/文档/WorkBuddy/FusionTrader/虚拟团队/策略线守门人启动提示词.md`（身份/职责/红线）
2. `D:/文档/WorkBuddy/FusionTrader/FusionTrader_开发流程规范.md` §阶段0~6 清单
3. `D:/文档/WorkBuddy/FusionTrader/虚拟团队/05-台账.md`（查 SL-177 资金流裁定、SL-DE-091~094 回合、DS-DE-017 westock 实测）
4. `交付-DS-DE-017-westock资金流L4候选源实测与证伪-数据工程.md`（westock T0~T4 实测结论）
5. `data/slde094/slde094_fetch_fundflow.py`（参考字段结构）

---

## 八、R11 独立复核触发条件

本单**交付后必派 R11 独立复核**（涉及外部接口实测、限频行为、数据质量自检、深度结论推导）。
复核单编号：`复核单-SL-QA-XXX-独立复核-SL-DE-095-westock历史深度探测-测试质量.md`（XXX 由测试/质量会话自取）。

---

## 九、提示词（可直接复制转发给承接会话）

> 你是 FusionTrader 的**数据工程**。
>
> **任务文件**：`D:/文档/WorkBuddy/FusionTrader/虚拟团队/流转/派单-SL-DE-095-westock历史资金流深度探测-数据工程.md`
>
> **任务性质**：新派单（探源/验证类，不写生产库）
>
> **必读清单（按顺序）**：
> 1. `D:/文档/WorkBuddy/FusionTrader/虚拟团队/策略线守门人启动提示词.md`
> 2. `D:/文档/WorkBuddy/FusionTrader/FusionTrader_开发流程规范.md` §阶段0~6
> 3. `D:/文档/WorkBuddy/FusionTrader/虚拟团队/05-台账.md`（查 SL-177、SL-DE-091~094、DS-DE-017）
> 4. `交付-DS-DE-017-westock资金流L4候选源实测与证伪-数据工程.md`（westock T0~T4 实测）
> 5. `data/slde094/slde094_fetch_fundflow.py`（参考字段结构）
>
> **核心目标**：探测 westock `data_fund_flow` 历史回查深度（能回查多远），抽样 5 票（SH/深/创/科/北各 1），梯度探测 T-5→T-120→T-250，找到最早可查日期，核验字段完整性与恒等式，产出 `verdict.md` 供守门人决定 DA-STR-08 东财历史回补是否可搁置。
>
> **红线**：不写库、不改 admission、不解锁 DA-SYS-05、不判 gate、不碰 SL-DE-094 断点/历史回补逻辑、不虚构深度、限频触发即停、每次调用 ≥60s 间隔。
>
> **关键背景**：SL-177 已裁定资金流 `system_line_auxiliary`（不进策略线/验证层），DA-SYS-07（westock 实时侧）已放行，探测目的是确认 westock 历史深度能否覆盖 DA-STR-08 展示需求，决定东财管道是否还需要跑。
>
> 交付后守门人粗评 + 派 R11 独立复核。