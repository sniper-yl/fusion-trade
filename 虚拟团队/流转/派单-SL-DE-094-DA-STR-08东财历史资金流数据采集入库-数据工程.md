# 派单 · SL-DE-094 · DA-STR-08 东财历史资金流数据采集入库（数据工程）

> **单号**：SL-DE-094（策略线·数据工程段，前最大 SL-DE-093 已占用；094 空闲已核实，全库 grep=0 自证）
> **派发角色**：守门人（策略线）
> **承接角色**：数据工程（独立执行会话，非子代理）
> **线别**：策略线（DA-STR-08 admission 最后前置）
> **优先级**：P0
> **性质**：**东财历史资金流全量采集入库**——补齐 DA-STR-08「东财单源」历史序列，覆盖 2010-01-04 至今全周期，满足 SL-009 §6.3 双线准入手续，使守门人可正式复签 `admission: admitted`

---

## 一、任务目标

从东财（push2.eastmoney.com / dfcfw.com 接口）采集**全市场历史个股资金流数据**（主力净流入、超大单/大单/中单/小单净流入、主买净额、各档位占比、收盘价等），按 SL-DE-093 入库 schema（`source=eastmoney` 标记、分字段存储）写入因子表，产出覆盖元数据与 as_of 审计，完成 DA-STR-08「东财单源」历史序列补齐。

---

## 二、背景与依据

- **裁定 DS-AR-060 项2/3/4 (AR-062)**：
  - 项2：档位字段按源标注、禁跨源对拍、仅主力净流入跨源对拍（>10% 告警）
  - 项3：AD-023 B 互备成立（东财主源 + tdx 备源）
  - 项4：DA-STR-08 重判为"已恢复·tdx 历史序列可得·非单源·归策略线"，**但东财历史序列仍缺口**
- **守门人资产总账**：DA-STR-08 现状"⚠️ 已恢复·tdx 历史序列可得·非单源·归策略线"，**admission=registered_pending_admission**（待东财历史入库后复签）
- **SL-DE-091 已补齐**：tdx jyds 的 `as_of` 与覆盖元数据（7 票 × 20 交易日样本）
- **SL-DE-092 现状**：tdx 配额硬限 737/5224 覆盖，**BLOCKER**，已采纳"东财单源推进 + tdx 配额恢复后补双源"
- **SL-DE-093 已落地**：档位口径分源映射、入库 schema 约定、跨源对拍规则
- **当前阻塞**：DA-STR-08 无东财历史全量数据，**admission 无法复签**，进而资金流族因子无法升 active

---

## 三、任务内容

### A. 东财历史资金流全量采集

| 子任务 | 说明 |
|--------|------|
| A1 | 确定东财资金流历史接口（`push2.eastmoney.com/api/qt/stock/fflow/kline/get` 或 `dfcfw.com` 同类），支持逐票、逐日、历史回溯 |
| A2 | 采集字段：主力净流入、超大单/大单/中单/小单净流入、主买净额、各档位占比、收盘价、涨跌幅、换手率、日期 |
| A3 | 覆盖范围：全市场（主板/创业板/科创板/北交所）上市在册全周期，**2010-01-04 至最新交易日** |
| A4 | 采集节奏：可分批、可增量、支持断点续传；每日增量 ≤ 5,000 票 × 9 字段 ≈ 4.5 万行，历史全量约 4,800 万行（14 年 × 240 期 × 1.4 万票） |
| A5 | 来源标记：每行写入 `source=eastmoney`、`vendor=eastmoney` |

### B. 入库落地（按 SL-DE-093 Schema）

| 子任务 | 说明 |
|--------|------|
| B1 | 目标表：`factor_fund_flow_daily`（或既有资金流因子表），字段名按 SL-DE-093 §C.1 东财映射（`main_net_inflow`、`super_large_net_inflow`、`large_net_inflow`、`medium_net_inflow`、`small_net_inflow`、`main_buy_net`、`super_large_ratio`、`large_ratio`、`medium_ratio`、`small_ratio`、`close`、`pct_chg`、`turnover`） |
| B2 | 必填字段：`ts_code`、`trade_date`、9 个资金流字段、`source='eastmoney'`、`vendor='eastmoney'`、`as_of`（实际披露时点，T+1 晚间或 T+2 早盘） |
| B3 | 主键：`(ts_code, trade_date, source)` 复合唯一，支持同票同日多源共存 |
| B4 | 幂等写入：REPLACE INTO / ON CONFLICT DO UPDATE，支持重跑不重复 |

### C. as_of 与覆盖元数据产出（配合 SL-DE-091 口径）

| 子任务 | 说明 |
|--------|------|
| C1 | `as_of` 字段：每条记录填入东财接口返回的实际披露时点（`report_date` / `pub_date`），校验 `as_of >= trade_date`、非空率 100% |
| C2 | 覆盖元数据：按因子统计 `coverage_stocks`、`date_range`、`valid_periods`、`field_completeness`（同 SL-DE-091 B 组口径） |
| C3 | 产出：`data/sl-de094/as_of_audit.json` + `coverage_metadata.json`（格式与 SL-DE-091 一致，可直接合并写入 registry/台账） |

### D. 质量自检（交付前必跑）

| 子任务 | 说明 |
|--------|------|
| D1 | 行数校验：历史全量 ≥ 4,000 万行（允许 ±10%）、日增量 ≤ 5 万行 |
| D2 | 字段完整度：9 字段非空率 ≥ 95%（ST/退市/停牌票自然缺失除外） |
| D3 | 口径自检：`main_net_inflow = super_large + large + medium + small` 恒等式逐行校验（东财段应成立，DS-AR-060 §1.3） |
| D4 | 无前视：`as_of >= trade_date` 全表 100% 通过 |
| D5 | 抽样对拍：随机抽 100 票 × 20 期，与东财网页/客户端逐字段核对，误差率 < 0.1% |

---

## 四、验收口径（V1–V7）

| 项 | 验收标准 |
|----|----------|
| **V1** | 东财历史资金流全量入库完成：行数 ≥ 4,000 万、覆盖 2010-01-04 至最新交易日、全市场 |
| **V2** | 9 字段 + `source` + `vendor` + `as_of` 全字段入库、主键 `(ts_code, trade_date, source)` 无冲突 |
| **V3** | `as_of` 100% 非空、无前视；覆盖元数据齐全（每因子 `coverage_stocks`/`date_range`/`valid_periods`/`field_completeness`） |
| **V4** | 质量自检 D1–D5 全通过（附自检脚本输出日志） |
| **V5** | 零越权：不改既有因子计算逻辑、不判 gate/admission、不触样本外、不改 src/ |
| **V6** | 三个必答声明在位、可复跑命令齐（采集脚本、入库脚本、校验脚本） |
| **V7** | R11 三机械校验：交付 mtime 晚于派单、三个必答声明在、证据可复跑 |

---

## 五、边界与禁令

- ❌ **不写生产库验证库**（仅写因子库/特征库，生产库由守门人复签 admission 后统一入库）
- ❌ **不改既有因子计算逻辑、不重跑既有因子**
- ❌ **不判 gate/admission**（守门人依交付件 + 复核报告复签）
- ❌ **不触 OOS / 样本外**
- ❌ **不起子代理**
- ❌ **禁跨源对拍档位字段数值**（SL-DE-093 核心禁令，仅主力净流入做 AD-023 B 互备对拍）
- ❌ **禁写"双源交叉验证通过"**（PM-088）
- ✅ 仅产出：采集/入库/校验脚本、元数据文件、自检日志、交付件

---

## 六、交付物

| 产物 | 路径 |
|------|------|
| 交付件 | `流转/交付-SL-DE-094-DA-STR-08东财历史资金流数据采集入库-数据工程.md` |
| 采集脚本 | `scripts/slde094_fetch.py`（支持增量/全量/断点续传） |
| 入库脚本 | `scripts/slde094_ingest.py`（幂等写入、主键复合唯一） |
| 校验脚本 | `scripts/slde094_verify.py`（D1–D5 自检） |
| as_of 审计 | `data/sl-de094/as_of_audit.json` |
| 覆盖元数据 | `data/sl-de094/coverage_metadata.json` |
| 自检日志 | `data/sl-de094/verify_log.txt` |

---

## 七、提示词（按附二，会话正文给、不落盘）

> 📌 **提示词（给数据工程，SL-DE-094）**：  
> 请按派单从东财采集全市场历史个股资金流数据（主力/超大/大/中/小净流入、主买净额、各档位占比、收盘价等），覆盖 2010-01-04 至最新交易日，按 SL-DE-093 东财 schema（`source=eastmoney` 标记、分字段存储）入库，补齐 `as_of` 与覆盖元数据，跑通质量自检 D1–D5。交付后守门人粗评 → 派测试独立复核 → 守门人 R11 校验复签 admission。不写生产库验证库、不判 gate、不触样本外。

---

## 八、编号核实

- SL-DE 段前最大 SL-DE-093 → 本单 SL-DE-094（grep=0 自证）
- 索引前最大 #xxx → 本单新增（守门人追加索引变更记录）

---

## 九、依据

- `裁定-DS-AR-060` 项2/3/4（AR-062）：按源标注、AD-023 B 互备成立、DA-STR-08 重判待东财历史入库
- `SL-DE-093` 交付件：档位口径分源映射、入库 schema 约定、跨源对拍规则
- `SL-DE-091` 交付件：tdx jyds as_of/覆盖元数据口径（本单东财侧对齐）
- `SL-009 §6.3` 双线准入手续：来源标记/as-of/覆盖范围/指纹重取
- `01-红线与约束.md` R1/R5/R7/R11、PM-088、PM-083
- `底座-数据底座资产总账与状态跟踪-守门人.md` DA-STR-08 行（admission=registered_pending_admission）
