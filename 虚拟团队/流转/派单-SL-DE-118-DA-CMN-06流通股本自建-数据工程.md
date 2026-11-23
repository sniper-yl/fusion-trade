# 派单 · SL-DE-118 · DA-CMN-06 流通股本自建（数据工程）

> **单号**：SL-DE-118（策略线数据工程段；前最大 SL-DE-117，跳号避开系统线 DS-DE-112~114 撞号）
> **派发角色**：守门人（策略线）
> **承接角色**：数据工程（独立执行会话）
> **线别**：策略线
> **执行依据**：`流转/裁定-SL-211-流通股本复权因子自建可行性与技术路线评估-守门人.md`（守门人 SL-211 §三 项1 / §五 项1 风险点）
> **性质**：按守门人 SL-211 裁定，自建 DA-CMN-06 流通股本/流通市值（采 share_capital.circulating_shares 自算，与东财 daily_market_cap 验证一致性）。
> **优先级**：P2

---

## 一、任务目标

按守门人 SL-211 §三 项1 裁定，为 **DA-CMN-06 流通市值**（line_ownership=dual，本单做策略线 validation 层）自建流通股本/流通市值，**替代**原依赖东财单源的 daily_market_cap。

---

## 二、背景（SL-211 §三 项1 裁定要点）

| 项 | 内容 |
|---|---|
| 原料表 | `share_capital`（205,774 行，5,498 票，= daily_market_cap 全覆盖） |
| 关键字段 | `circulating_shares` 字段已直接存在（最新 2026-11-11） |
| 现有市值 | `daily_market_cap`（东财 akshare，13,263,075 行） |
| 自算逻辑 | 流通市值 = share_capital.circulating_shares（按 change_date 时点）× stock_daily.close |
| 验证方式 | 与 daily_market_cap（东财）对比流通市值一致性，阈值 0.1% |

**关键风险（SL-211 §五，派单点名）：**
- share_capital.circulating_shares 与东财流通股本**口径差异**（SL-DE-116 首跑已见 002881 股本差 18%、688237 差 0.3%，属限售扣除口径差异）——须先验一致性，差异大则如实上报不自建
- code 格式：share_capital.code = 'sh.600519' 格式（非纯数字），须正确匹配 daily_market_cap

---

## 三、要做的事

### 1. 原料一致性先验（前置）
- 检查 share_capital 覆盖度：票数/期间/最新 change_date（应 ≥ daily_market_cap 覆盖）
- 格式匹配：share_capital.code = 'sh.600519' 格式，需正确匹配 daily_market_cap code
- 口径一致性预验：抽取 3 只（含 002881/688237 两个已知差异票 + 1 只正常票），对比 circulating_shares 与东财流通股本 rel 差异

### 2. 自算流通市值
- 按 change_date 时点取 circulating_shares × stock_daily.close 自算流通市值
- 时点对齐：share_capital.change_date 与 stock_daily.trade_date 对齐

### 3. 一致性验证
- 与 daily_market_cap（东财）对比流通市值一致性，阈值 0.1%
- 统计 COMPARED / AUDIT / NOT_RUN
- 差异 >0.1% 触发 AUDIT，如实呈报转人工复核

### 3. 先验先行（3 只先验）
- 含 002881/688237 两个已知差异票 + 1 只正常票
- flagged >5% 不得交付

### 3. 全量生产与验收
- 全量生成自算流通市值
- 全量同基准验证，统计 COMPARED / AUDIT / NOT_RUN
- AUDIT 项如实呈报，转人工复核

---

## 三、验收口径

- [ ] share_capital 原料完整性先验通过（覆盖度/格式/字段完整性）
- [ ] 口径一致性预验：3 只先验 flagged ≤5%（含 002881/688237 差异如实上报）
- [ ] 自算流通市值与东财 daily_market_cap 一致性验证：COMPARED ≥95%、AUDIT 如实呈报
- [ ] 先验 3 只 flagged ≤5%
- [ ] DA-CMN-06 台账 ruling 追加「SL-211/SL-DE-118 流通股本自建（自算 vs 东财一致性验证/口径差异如实上报）」
- [ ] 零越权（mode=ro 读、不写生产库业务表 daily_market_cap 不重建不改动、未判 gate、未触 OOS）

---

## 三、禁止事项

- **不改 src/ 核心因子**、不写生产库业务表（daily_market_cap 不重建不改动、不动数据）
- **不判 gate、不触 OOS、不起子代理**
- **不创建/修改任何 `复核报告-*.md`**（R11）
- **禁造数**（R1，时点缺口如实标 NOT_RUN/pending）
- **禁写"双源交叉验证通过"**（PM-088，本单是单源+抽查非双源互验）
- **不预设"一致性全达标"**（如实上报口径差异，差异大则如实上报不自建）
- **不预设"三源校验仍需做"**（已按 SL-205 调整为单源+抽查，三源方案作废）
- **自建流通股本不在本单范围**（后续网络受限成瓶颈再评估，见 SL-205 §五）

---

## 四、交付

- 文件：`流转/交付-SL-DE-118-DA-CMN-06流通股本自建-数据工程.md`
- 产物：`data/slde118/`（原料一致性报告 + 自算流通市值表 + 一致性验证报告）
- 台账回合：DE 段最大号+1
- 边界声明必写：mode=ro 读 / 未写生产库业务表 / 未改 src/ / 未判 gate / 未触 OOS / 未起子代理
- **完成后回话告知「已交付 + 交付文件路径 + 一致性结论」**

---

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行