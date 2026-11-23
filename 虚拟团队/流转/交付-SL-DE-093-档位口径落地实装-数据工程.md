# 交付 · SL-DE-093 · 档位口径落地实装（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：SL-DE-093
- 台账回合号：SL-DE-093
- 交付时间：2026-11-23 13:1x CST
- 派发角色：守门人（策略线）
- 承接来源：DS-AR-060 项2（AR-062）落地

---

## 一、任务

把 DS-AR-060 项2 裁定的档位口径按源标注落地：产出档位字段分源映射表（逐档位 × 逐源）、主力净流入跨源对拍规则（>10% 告警）、入库 schema 三源分字段存储约定、防反向漂移登记。**纯口径文档、零写库**，不改 src/、不判 gate/admission、不触 OOS。

---

## 二、A · 档位字段分源映射表（V1）

产出 `data/slde093/tier_field_mapping.json`：6 档位 × 3 源（东财/tdx/iFinD），逐档位列明字段名、单位、口径、是否可跨源对拍。

| 档位 | 东财字段 | tdx 字段 | iFinD 字段 | 可跨源对拍 |
|---|---|---|---|---|
| **主力** | `main_net_inflow` | `main_net_amount` | `main_net_inflow`（≈140.72M，PM-460 实测）| ✅ **唯一可对拍** |
| 超大单 | `super_large_net_inflow` | `super_large_net_buy_amount` | `active_buy_super_large_amount` | ❌ 禁 |
| 大单 | `large_net_inflow` | `large_net_buy_amount` | `active_buy_large_amount` | ❌ 禁 |
| 中单 | `medium_net_inflow` | —（tdx 不返回）| —（iFinD 不返回）| ❌ 禁 |
| 小单 | `small_net_inflow` | —（tdx 不返回）| —（iFinD 不返回）| ❌ 禁 |
| 主买 | —（东财无）| `active_buy_net_amount` | —（iFinD 无）| ❌ 禁 |

**核心标注**：各源档位阈值不同、口径不同（东财=净流入、tdx=净买入、iFinD=主动买入），**禁跨源对拍档位字段数值**（AR-060 项2）。实证：600000 超大单 tdx 118.73M vs 东财 152.80M（差 -22%）、大单 tdx +21.62M vs 东财 -22.19M（**符号相反**，结构性口径差异）。

三重禁令：①禁跨源对拍档位字段；②禁合并不同源档位到同一列（R5）；③禁写"双源交叉验证通过"（PM-088）。

---

## 三、B · 主力净流入跨源对拍规则（V2）

产出 `data/slde093/main_net_crosscheck_rule.json`：

- **公式**：`rel_diff = ABS(tdx_main - east_main) / ABS(east_main)`
- **告警**：`rel_diff > 0.10`（严格大于 10%）→ 告警
- **范围**：**仅主力净流入**跨源对拍，档位字段一律不对拍
- **SQL 伪代码**（JOIN eastmoney × tdx_local ON code+trade_date）
- **边界**：分母 0→NULL；负值取 ABS（600036 实测 3.2%）；恰 10% 不告警
- **实测基线**：600000 rel_diff=0.074592（7.46%<10% 不告警），经 AR-060 §一/PM-460/SL-DE-091 shard 三源互证
- **告警路由**：只落 agent 侧日志，不上用户页面（B62-02）
- **caveat**：>10% 阈值登记为口径台账；告警链真实多票实测留待 L4 全量实装单
- **禁语**：禁写"双源交叉验证通过"（对拍通过 ≠ 独立性互验；AD-023 B 类成立/A 类不成立）

---

## 四、C · 入库 schema 三源分字段存储约定（V3）

产出 `data/slde093/ingest_schema_3source.json`（设计定义、非落库、非全量实装）：

| 表 | source_tag | 角色 | 档位字段数 |
|---|---|---|---|
| `l4_fund_flow_eastmoney` | eastmoney | 主源 | 8（唯一含中单/小单）|
| `l4_fund_flow_tdx_local` | tdx_local | B 互备主备通道 | 8（无中单/小单）|
| `l4_fund_flow_ifind_sampling` | ifind | P2/P3 抽样校验（不持久化）| 3 |

- **三源分表分字段存储**，靠 `source` 字段区分、不互相覆盖
- **不合并规则**：`east.super_large_net_inflow` ≠ `tdx.super_large_net_buy_amount`（字段名与语义均不同），禁合并到同列
- **对拍不落库**：主力净流入对拍为查询期计算，不回填任一表
- 每行带 `as_of`（采集打点）+ `ingested_at`，供无前视审计
- 生产库实查零 `l4%` 表（本单为 schema 设计定义）

---

## 五、D · 防反向漂移登记（V4）

产出 `data/slde093/anti_drift_register.json`，三条登记：

- **D1**：各源档位阈值不同、禁跨源对拍档位字段、按源标注 → 登记 SL-009 数据字典 + 底座台账
- **D2**：主力净流入恒等式仅东财段成立；SSE 段 rqye 无字段置 NULL 不臆测（DS-DE-062 先例）
- **D3**：禁写"双源交叉验证通过"（PM-088）；AD-023 B 类成立/A 类不成立

**反向漂移定义**＝把不同源档位字段当同义可对拍/可合并处理导致口径混填。本登记以**字段名隔离 + 对拍白名单（仅主力）+ 禁语**三重约束防反向漂移。

---

## 六、验收口径逐条自证

| 项 | 状态 | 证据 |
|---|---|---|
| V1 档位字段分源映射表齐全（逐档位 × 逐源）| ✅ | tier_field_mapping.json，6 档位 × 3 源 |
| V2 主力净流入跨源对拍规则（>10% 告警）| ✅ | main_net_crosscheck_rule.json，公式+阈值+SQL+边界 |
| V3 入库 schema 三源分字段存储约定 | ✅ | ingest_schema_3source.json，3 表 source-partitioned |
| V4 防反向漂移登记 | ✅ | anti_drift_register.json，D1/D2/D3 |
| V5 零写库、src/ 未改、不判 gate/admission、不触 OOS | ✅ | 生产库 md5 未变；src/ 仅 gateway_discover.py（DE-145 域，未触）|
| V6 三必答声明在位、可复跑命令齐 | ✅ | 见 §七 + replay 命令 |

---

## 七、三必答声明

1. **数据口径**：未写生产库/验证库（仅产出 `data/slde093/` 口径文档）；按源标注、禁跨源对拍档位字段（AR-060 项2）；主力净流入仅此一项可跨源对拍。
2. **指标来源**：未动指标计算（R4）；各源档位字段名如实登记、不合并、不造数（R1）。
3. **未成交/未执行记录**：无信号、无回测、无成交；本单为口径文档落地，不涉交易执行。

**可复跑命令**：`python scripts/slde093_gen_tier_schema.py`（重出四件套）

---

## 八、边界与禁令自证

- 零写生产库/验证库 ✅（md5 `4c3164482ca10697ed6edaf883afd650` 未变）
- 不改 src/、不改既有脚本 ✅（仅新建 `scripts/slde093_gen_tier_schema.py`）
- 不判 gate/admission、不触 OOS/样本外 ✅
- 不起子代理 ✅
- 禁跨源对拍档位字段数值 ✅（映射表逐档位标 `cross_source_comparable`，仅主力=True）
- 禁写"双源交叉验证通过" ✅（D3 登记 + 规则禁语）
- 仅产出 `data/slde093/` + `scripts/slde093_*.py` ✅

---

## 九、交付物

1. `data/slde093/tier_field_mapping.json`（A 档位字段分源映射表）
2. `data/slde093/main_net_crosscheck_rule.json`（B 主力净流入对拍规则）
3. `data/slde093/ingest_schema_3source.json`（C 三源分字段入库 schema）
4. `data/slde093/anti_drift_register.json`（D 防反向漂移登记）
5. `scripts/slde093_gen_tier_schema.py`（可复跑生成脚本）
6. 本交付件 + 台账 SL-DE-093

---

## 十、关联与下一步

- 与 DS-DE-141（系统线档位 schema 实装，台账 DE-169）口径一致；本单为**策略线独立口径文档**，不依赖/不改 DE-141 文件（两线各自独立产出）。
- 交付后守门人粗评 → 派测试 R11 复核。
- 关联：SL-DE-092（tdx 资金流覆盖扩样，并行在途）、DS-AR-060 项2/3、PM-088、R5。

---

**依据**：派单-SL-DE-093、DS-AR-060 项2/3（AR-062）、DS-AR-060 §一 实测、R5 防口径漂移、PM-088、SL-DE-091 交付件、01-红线与约束.md R1/R4/R5/R7/R11。
