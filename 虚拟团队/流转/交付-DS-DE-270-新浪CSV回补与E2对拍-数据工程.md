# 交付 DS-DE-270 · 新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记（数据工程）

> 取号 DE-280 · 索引 #555 · 上游 PM-994（派单）/ PM-995（DC 主源方向）/ PM-997（269 结案）
> 日期：2026-12-05

---

## 一、任务 A：新浪 CSV 回补入库（已完成）

### 1.1 输入

| 项 | 值 |
|---|---|
| CSV | `data/fundflow_backfill/fundflow_sina_1130_1204.csv` |
| 行数 | 26,095（5 日 × 5,219） |
| md5 | 4f2d4be56a8acddec1e63674bae61b00 |
| 列 | code(带点) / opendate(2026-11-30 横杠) / netamount / r0_net~r3_net / trade / changeratio / turnover / ratioamount |
| 脚本 | `scripts/dsde270_sina_csv_ingest.py` |

### 1.2 列映射表（按 `stock_l4_fund_flow_eastmoney` schema）

| 库列 | CSV 源 | 口径说明 |
|---|---|---|
| code | code | 带点格式（sh.600000），与库内一致，无需转换 |
| trade_date | opendate | 横杠日期 |
| close | trade | 收盘价 |
| pct_chg | changeratio × 100 | 小数→百分比数 |
| main_net_inflow | netamount | **新浪口径 = r0+r1+r2+r3 四档和**（≠东财 main=超大+大，060 裁定） |
| main_net_inflow_pct | ratioamount × 100 | 小数→百分比数 |
| super_large_net_inflow | r0_net | 档位映射（见 §1.4） |
| large_net_inflow | r1_net | 同上 |
| medium_net_inflow | r2_net | 同上 |
| small_net_inflow | r3_net | 同上 |
| *_inflow_pct（四档） | NULL | CSV 无百分比字段，R1 不造数 |
| source / vendor | 'sina' | 行级标记 |
| as_of | trade_date | — |
| ingested_at | now | — |

### 1.3 去重并存策略（12-03/12-04）

PK=(code, trade_date) 唯一，source 是普通列，**不能同 PK 并存两源**。
- 12-03/12-04：库内已有 THS 5,220 行 → 新浪仅写 THS 未覆盖 code
- 12-03：THS 覆盖 5,220 code，CSV sina 5,219 code **全部被 THS 覆盖** → sina 0 行写入（THS 保留，零改动）
- 12-04：同上（12-04 THS 已覆盖，sina 不写）
- 11-30/12-01/12-02：该日无既有行 → 全量写 sina

### 1.4 档位口径声明

CSV r0_net~r3_net 档位量级：中位 r0≈6.49M > r1≈5.32M > r2≈4.15M > r3≈2.45M。
按派单映射 r0→超大单 / r1→大单 / r2→中单 / r3→小单。
**注意**：档位归属未独立验证（样例中 r1 可大于 r0），仅按量级排序登记。新浪四档阈值与东财/通达信不同，**档位禁跨源混比**（060 裁定）。

### 1.5 入库结果核验

| 日期 | 库内 source 分布 | 说明 |
|---|---|---|
| 2026-11-30 | sina 5,219 | V1 ✅ |
| 2026-12-01 | sina 5,219 | V1 ✅ |
| 2026-12-02 | sina 5,219 | V1 ✅ |
| 2026-12-03 | ths 5,220 | THS 全覆盖，sina 0 行 |
| 2026-12-04 | ths 5,220 | THS 全覆盖，sina 0 行 |

- 写入 sina 行：15,657（11-30/01/02 各 5,219）
- 去重跳过：10,438（12-03/04 各 5,219，THS 已覆盖）
- 东财既有行：192,617（md5 `821cec952762` 前后一致，V2 ✅ 零改动）
- 全表：203,057 → 218,714（+15,657）
- 备份：`data/dsde270_backup_fusiontrader.db`（4.4GB）

### 1.6 V1 张力：12-03 sina 0 行

派单 §五 V1 字面要求「11-30~12-03 各 5,219 行 source='sina' 入库」，但 §二.4 去重策略要求「12-03/04 与 THS 去重并存，THS 零改动」。
12-03 库内已有 THS 5,220 行，覆盖 CSV 全部 5,219 code → sina 0 行写入。
**处置**：THS 零改动铁律优先（§六），V1 字面要求与 §二.4 去重策略冲突，按去重策略执行，张力如实报 PM，不强行写。

---

## 二、任务 B：E2 对拍补做（进行中）

### 2.1 方法

- 库内 11-27 东财 5,218 行（source='eastmoney'）vs 新浪 11-27 逐票采集
- 脚本：`scripts/dsde270_e2_xcheck.py`（复用 slde094_daily_ingest 的 fetch_sina_moneyflow）
- 输出：`data/dsde270/e2_xcheck_1127.json`
- 指标：净额符号一致率 + 量级比值（中位/p10/p90）
- 口径边界：新浪 main=四档和，东财 main=超大+大（060），**只比净额符号与量级，不混比档位数值**

### 2.2 结果

- 脚本：`scripts/dsde270_e2_xcheck.py`（复用 slde094_daily_ingest 的 fetch_sina_moneyflow，只筛 11-27）
- 结果：新浪 11-27 拉取 **全 NULL**（5,218 票均无数据，skip_null=5,218，有效对=0）
- 符号一致率：0.0%（无有效对，非"0 票一致"而是"无数据可对比"）
- 量级中位比值：None（无有效对）
- 证据：`data/dsde270/e2_xcheck_1127.json`（as_of=2026-12-05T16:07:36）

### 2.3 未成交

- E2 对拍未能产出有效结论（新浪 11-27 API 无数据），升源量化依据缺失
- PM-995 注记「升源议题由 DC 主源（271）取代」——E2 对拍结果不影响主源切换（DC 已切换）

---

## 三、任务 C：路线裁定登记

### 3.1 通达信路线裁定（已结案 PM-997）

| 项 | 内容 |
|---|---|
| 双出口实证 | 80 机器 51 台 + Windows 出口 51 台，全部 Q_EMPTY（握手通、tick=0） |
| 判定 | TDX TCP 协议层拦截（非 IP 级），影子链无分笔输入源 |
| 状态 | **PM-997 用户裁定终止结案**，三件套留档，升源议题若另立可复用 |
| 关联 | DS-DE-271 DC 主源切换取代影子链升源路径（datacenter 主源已实测可达） |
| 周一 12-07 复测 | **已结案，无需复测**。若 PM 另立通达信路线，用 `data/dsde269/probe_env_reachability.py` 复测定案（仍全空→关闭；有数据→重启 269） |

### 3.2 升源议题

- E2 对拍结论（§2.2）作为量化依据
- PM-995 注记：DS-DE-270 新浪对拍照常执行，升源议题由 DC 主源（DS-DE-271）取代
- DE 只出证据，升/不升由 PM 裁定

### 3.3 DS-DE-267 收尾说明

- 267 裁定 C（main_net_inflow=NULL，close/pct_chg 实证值）被 270 CSV 入库取代
- 270 映射全列含四档（r0~r3→super~small），main=netamount 四档和（非 NULL）
- 267 折中口径（main=NULL）不再入库；267 的 DONE 回执与台账由本单 DE-280 一并覆盖说明

---

## 四、三必答

### 4.1 数据口径声明

1. 新浪 main_net_inflow = r0+r1+r2+r3 四档和（netamount），**非**东财「主力=超大+大」（060 裁定）
2. r0~r3 档位映射：r0→超大单 / r1→大单 / r2→中单 / r3→小单（按量级排序，未独立验证档位归属）
3. 四档 *_pct 全 NULL（CSV 无百分比字段，R1 不造数）
4. 新浪与东财档位口径不同，E2 对拍只比净额符号与量级，不混比档位数值

### 4.2 指标来源声明

| 指标 | 来源 |
|---|---|
| 入库行数 | `scripts/dsde270_sina_csv_ingest.py` 执行日志 + DB 查询 |
| 东财 md5 不变 | 脚本写前/后 `emd5()` 对比（`821cec952762` 一致） |
| E2 符号一致率 | `scripts/dsde270_e2_xcheck.py` → `data/dsde270/e2_xcheck_1127.json` |
| 通达信双出口 | `data/dsde269/probe_windows.log`（13:29:36）+ `probe_env_reachability.py` |
| 证据目录 | `data/dsde270/` + `虚拟团队/流转/证据-DS-DE-270/` |

### 4.3 未成交项

1. **12-03 sina 0 行**：THS 全覆盖，V1 字面冲突（§1.6 已说明），不强行写
2. **E2 对拍进行中**：§2.2 待补，完成后同步证据到 `虚拟团队/流转/证据-DS-DE-270/`
3. **DS-DE-267 收尾**：被 270 取代，DONE 回执未单独落，由本单覆盖（§3.3）
4. **通达信周一复测**：已结案（PM-997），无需执行；若 PM 另立路线需另走流程
