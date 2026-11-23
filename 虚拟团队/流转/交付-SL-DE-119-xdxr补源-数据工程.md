# 交付 · SL-DE-119 · xdxr 事件补源（茅台 2022/2023 年末特别分红）（数据工程）

- **单号**：SL-DE-119（策略线数据工程段，守门人 SL-220 §四 派发）
- **台账**：DE-149（策略线 DE 段自取，落盘前 grep=0 自检未撞号）
- **交付时点**：2026-11-22 00:1x
- **证据目录**：`data/slde119/`

---

## 一、根因坐实

SL-DE-117 复权因子先验中，茅台 sh.600519 flag_pct=22.88% 未达标（阈值 ≤5%）。根因：`stock_xdxr_event` 表缺失茅台 2022/2023 年末两次**特别分红**事件（常规 6 月年报分红已在库，年末特别分红缺失）。

**补源前实测**：茅台 stock_xdxr_event 共 23 行，年末报告期仅有常规分红（20221231 报告期 2023-06-30 除权 cash10=259.11、20231231 报告期 2024-06-19 除权 cash10=308.76），**年末 12 月除权的特别分红缺失**（2022-12-27 除权 21.91元/股、2023-12-20 除权 19.11元/股 两条无记录）。

---

## 二、补源（数据源：同花顺 ths 命中）

按派单源优先级（baostock query_xdxr_data > 东财 > 巨潮）实测：baostock 接口名实为 `query_dividend_data`（无特别分红字段）、东财 `stock_fhps_detail_em` 全 28 行无年末特别分红 → **同花顺 `ak.stock_fhps_detail_ths(600519)` 命中两条**：

| 除权日 | 报告期 | 方案 | 登记日 | 除权除息日 | 方案进度 |
|---|---|---|---|---|---|
| 2022-12-27 | 2022 年末 | 10派219.1元(含税) | 2022-12-26 | 2022-12-27 | 实施方案 |
| 2023-12-20 | 2023 年末 | 10派191.06元(含税) | 2023-12-19 | 2023-12-20 | 实施方案 |

与派单给定 21.91/19.11 元/股（每 10 股 219.10/191.06）逐字吻合。

**写入**（授权目标表 `stock_xdxr_event`，非 stock_daily/daily_market_cap 等业务表）：
- 生产库 `data/fusiontrader.db`，茅台 23→25 行（新增 2 条 ex_date=2022-12-27/2023-12-20，无重复）。
- 字段映射：`code/name/report_period/event_type(分红)/cash_dividend_ratio(219.1/191.06 每10股)/plan_announce_date/record_date/ex_date/plan_status(实施分配)/latest_announce_date`；送股/转增/配股比均为 None（纯现金分红）。
- 写库留痕：备份 `data/slde119/backup_slde119_20261122_001044.db`（可回滚）→ 副本干跑（仅 xdxr 表，2 条 INSERT 成功）→ 主库写入 → 后核验 25 行（`slde119_audit.json`）。

**交叉佐证**（此前摘要已实测）：生产库 `stock_daily.adj_factor` 跳变日隐含 cash——2022-12-27 ≈21.91、2023-12-20 ≈19.106，与 ths 源同向。

---

## 三、重跑先验验证

补源后重跑 `scripts/slde117_prior3_v2.py`（结果另存 `data/slde119/prior3_check_v3.json`）：

| 标的 | 事件数 | 共同日 | rel_med | rel_max | flagged | flag_pct |
|---|---|---|---|---|---|---|
| sh.600519 茅台 | 21 | 4083 | 0.0 | 1e-08 | 0 | **0.00%** |
| sz.000157 中联重科 | 19 | 4076 | 0.0 | 0.0 | 0 | 0.00% |
| sz.300376 易事特 | 14 | 2981 | 0.0 | 0.0 | 0 | 0.00% |

**`all_within_stop_thresh: True`，三票 flag_pct 全 ≤5%（茅台由 22.88% 降至 0.00%）**。

---

## 四、验收自查

- [x] 两条 xdxr 记录成功写入 stock_xdxr_event（含完整字段、无 ex_date 重复、茅台 23→25）
- [x] 重跑先验 `all_within_stop_thresh: true`
- [x] 三票先验 flag_pct 均 ≤5%（茅台 0.00% / 中联重科 0.00% / 易事特 0.00%）
- [x] 零越权（授权目标表 stock_xdxr_event 单表写入、stock_daily/daily_market_cap 等业务表未动、生产库其余表 mode=ro）
- [ ] **DA-CMN-02 台账 ruling 追加「SL-DE-119 xdxr 补源完成 + 同基准验证通过」** —— 该项属主台账 JSON（registry 写库白名单），**本单不擅写，如实标注归属，待 PM/守门人按白名单制人工确认后再追加**

**禁写"双源交叉验证通过"（PM-088）**：本单为单源 ths 补源 + 先验同基准归一化（local_tdx adj_factor）验证，非双网络源全量互验；ths 源与 stock_daily.adj_factor 跳变隐含 cash 仅作交叉佐证（同向印证），不构成双源互验结论。

---

## 五、边界

- 未写生产库业务表（仅授权目标表 stock_xdxr_event）；未改 src/；未判 gate（仍 0/23）；未触 OOS；未起子代理；未创建复核报告（R11）；禁造数（R1，ths 命中真实公告、非插值/补造）。
- 本单完成 ≠ 升 admission ≠ 复权因子最终可用（adj_factor 回填归 DS-DE-117 增强链）；先验达标仅证明 xdxr 补源后复权因子公式对三票同基准归一化一致。

**依据**：派单-SL-DE-119；`裁定-SL-220` §四；`scripts/slde117_prior3_v2.py`；`data/slde119/{backup_*,slde119_fp.json,slde119_audit.json,prior3_check_v3.json}`；ths 源实测；`01-红线与约束.md` R1/R11；PM-088。

*数据工程独立交付 · 2026-11-22 · SL-DE-119 · DE-149 · 待 PM 粗评*
