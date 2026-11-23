# 派单 · PM-FIX-007 · C 族 stock_industry 申万列回填（数据工程）

> **派单号**：`PM-FIX-007`（PM-FIX 补正系列，延续 006）
> **派发**：PM（`PM-099` 裁定 + 用户 2026-11-11「不处理又留尾巴」明令） · 2026-11-11 03:1x
> **承接**：数据工程
> **类型**：解析中间态字段补全（`data/tdx_parsed/C_industry/`，**不写生产库、不改 `src/`**）
> **依据**：用户指令（2026-11-11：「C 族申万列缺口不处理又留尾巴，提议顺手回填让两族口径统一」）、`PM-096`（申万历史表有「个股→申万码」）、`DS-AR-016` §3.3（`sw_industry_code`「当前 tdxhy.cfg 申万列全空，**待 DS-DE-025 补**」）、`DS-DE-025` 交付、`01-红线与约束.md` R7/R11

---

## 一、为什么派这一单（口径裁定）

C 族 `stock_industry.parquet`（5,667 行 / 01:20 生成）的 **`sw_industry_code` 及 `sw_l1/sw_l2/sw_l3` 全部为空**（实测 0/5,667 非空）。`AR-016` §3.3 设计该列时已写明「待 DS-DE-025 补」，但 `DS-DE-025` 只补了申万**历史**表（`sw_industry_hist`），**未补 C 族**——这是设计预见的尾巴，用户明令处理。

**方法校准（PM 实测，勿用错）**：天软 `swhy_code_name.json`（796 项）是「**申万码→名称**」译码表，**不含**「个股→申万码」映射，**不能**直接填 C 族申万码。正确主源＝**`sw_industry_hist.parquet`**（有 `stock_code→sw_code`，5,937 票 / 553 码）——按 `code` 取每票 `entry_date` 最大（= 当前申万行业）一行。

**PM 实测可行性**（R11 独立，2026-11-11）：
- 覆盖率 **5,585 / 5,667 = 98.55%**；未命中 **82 票全为 `sz.200xxx`（B 股）**——申万 A 股分类不含 B 股，留空合理。
- 每票 `entry_date` 唯一（同票同日多行 = 0）→ 取「最大」无歧义。
- 最新快照申万码 **396 个，100% 在天软表内** → 天软表作**交叉印证**（非映射源）。
- 抽样全对：`sz.000001`→`480301` 股份制银行Ⅲ、`sz.000002`→`430101` 住宅开发、`sz.000007`→`450304` 商业物业经营。

**口径统一**：C 族申万列 = 申万历史表最新 = 当前申万行业（同一 as-of 数据源），与 `sw_industry_history` 一致；**不改变**「C 族是快照、禁历史回测」定性（历史中性化仍走 `sw_industry_history`，见 `AR-016` §六）。

## 二、任务清单

| # | 动作 |
|---|---|
| **F-1** | 备份 `stock_industry.parquet`（`_backup_cfill_pmfix007.parquet`，R7） |
| **F-2** | 读 `sw_industry_hist.parquet`，按 `code`（归一化）取每票 `entry_date` 最大行的 `sw_code`/`sw_l1_name`/`sw_l2_name`/`sw_l3_name` |
| **F-3** | 回填 C 族：`sw_industry_code`←`sw_code`；`sw_l1/sw_l2/sw_l3`←`sw_l1_name/sw_l2_name/sw_l3_name`（名称，与 `tdx_l1/l2/l3` 同型） |
| **F-4** | 未命中（B 股）保持空；`tdx_industry_code`/`tdx_l1/l2/l3`/`code` **原样不动** |
| **F-5** | 交付报告 `data/tdx_parsed/C_industry/c_fill_sw_report.json`（命中率/未命中清单/抽样/备份 mtime） |

## 三、硬约束（R7 / R11）

1. **只改 `data/tdx_parsed/C_industry/stock_industry.parquet`**；不碰生产库、不改 `src/`、不碰 `sw_industry_hist.parquet`（它是申万历史表，本次只读）。
2. **不新增列**：C 族已有 `sw_industry_code`/`sw_l1/sw_l2/sw_l3` 空列，只**填充**，不改 schema。
3. **追加式**：`tdx_*` 列与 `code` 逐行比对原文件，**零改动**；备份保留（R7）。
4. **数据必须实测**：命中率/未命中清单/抽样，全部重跑，不许沿用 PM 给的数。
5. **交付**：`c_fill_sw_report.json` + 交付文件 `流转/交付-PM-FIX-007-C族申万列回填-数据工程.md`；台账回合 `DE-03x`（落盘前查重）。
6. **时序**：交付 mtime 晚于本派单（R11）。

## 四、边界

- 不含：`PM-FIX-004`（AR-016 stock_st_period 数字补正，在途勿混）、`PM-FIX-005/006`（申万改版提醒，已结）、生产库入库（另立灌库批次单 + 双线准入签字）、判 gate、恢复策略线。

## 五、依据链

用户指令（2026-11-11）、`PM-096`、`DS-AR-016` §3.3/§六（C 族快照 + 申万历史 as-of）、`DS-DE-025` 交付、`DS-DE-024` C 族派单、`01-红线与约束.md` R1/R7/R11/L23、`PM-088`（线归属分层）。
