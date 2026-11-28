# 交付：DS-DE-217 · 流通股本月度抽查源替代 iFinD（阶段二实装）

> **单号**：DS-DE-217　**索引**：#450　**派单回合**：PM-669　**台账回合**：DE-202
> **承接角色**：数据工程　**阶段**：阶段二（实装替换）
> **完成时间**：2026-11-28 10:20
> **取证**：`data/dsde217/`（run/audit/error JSON + `evidence-DS-DE-217-20261128.md`，不入 git）

---

## 【交付】

**任务对应**：DS-DE-217 —— 流通股本月度抽查源替代 iFinD（阶段二实装）
**线别**：系统线
**改了什么**：
1. `scripts/dsde122_monthly_spotcheck.py` —— 新增交易所官方源取数/口径校验/精度对齐；**iFinD 全部函数与 `--source ifind` 路径原样保留，不切断、不启停**；默认源切换为交易所。
2. `config/dsde122/exchange_source.json` —— 新增交易所源配置（`source_tag=exchange_official_gbjg`，无凭证、纯 HTTP）。
3. **未改** `config/ifind_connector.json`；未改 `install_all_units.sh`、未动任何定时器。
**怎么验收**：`python3 -m py_compile scripts/dsde122_monthly_spotcheck.py`；`python3 scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir data/dsde217`；对照 §三 7 条 + §四 反例。
**自查结果**：本机（Ubuntu、无凭证、纯 urllib、未装包）实跑 `COMPARED=9 / AUDIT=3 / NOT_RUN=0`，12/12 取数成功；反例 R1–R4 全部按预期拒绝/留痕。

**数据口径声明**：本轮不写库、不回填、不修改任何存量值。比对源为交易所官方公开数据；本地值仍取 `share_capital.circulating_shares`（巨潮"已流通股份"，不含限售）。差异 >0.1% 只落 AUDIT 留痕，**不自动改库、不裁决**（R4）。
**指标来源声明**：未改任何指标计算；流通市值抽查项仍以 `daily_market_cap.circulating_mv` 选样，未改口径。
**未成交/未执行记录**：本单不涉及成交或回测，无。

**关键运行事实（供 PM 回写）**：
| 项 | 值 |
|---|---|
| rows | 样本 12 条；产出 `run_20261128_101837.json`、`audit_20261128_101837.json` 各 1 个 |
| db_latest | `stock_daily` 最新 2026-11-27（只读）；`daily_market_cap` 2026-11-19；`universe_snapshot` 2026-11-20；交易所 `data_date=2026-11-27` |
| R-4 判据 | 本次 `data_date` == `last_data_date.json.data_date` → 逐条 `SKIP_NO_NEW_DISCLOSURE`，不判 AUDIT；首次无上次日期则正常比对 |
| 阈值 | `FLAG_THRESH=0.001`（0.1% 硬编码，未放宽） |

---

## 一、端点固化（对应验收 1）

| 市场 | 端点 | 字段 | 单位 | 实测 |
|---|---|---|---|---|
| 深市 | `https://www.szse.cn/api/report/ShowReport/data?SHOWTYPE=JSON&CATALOGID=1110&TABKEY=tab1&PAGENO=1&txtDMorJC=<code>` | `agltgb`（A股流通股本） | 亿股 ×1e8 | 002540→8.58；001400→0.35；002881→1.83 |
| 沪市 | `https://query.sse.com.cn/commonQuery.do?sqlId=COMMON_SSE_CP_GPJCTPZ_GPLB_GPGK_GBJG_C&COMPANY_CODE=<code>` | `A_UNLIMIT_VOL`（无限售流通A股） | 万股 ×1e4 | 600745→132062.52；603035→36634.71；688237→8996.22 |

- 均纯 HTTP、无凭证；`Referer` 已按交易所要求设置；清空系统代理直连（承 SL-DE-094 东财教训）。
- 深交所 `subname`＝数据日期（`2026-11-27 `），上交所 `TRADE_DATE`＝`20261127`；已统一归一化为 `YYYY-MM-DD`。
- 端点结构写入 `config/dsde122/exchange_source.json`；**不改代码即可改端点**。

## 二、口径对齐（对应验收 4/5/7）

1. **as-of 对齐**：以交易所"数据日期"为基准日，本地取 `change_date <= 数据日期` 的最近一条；**禁按"今天"取**。
2. **单位**：亿股 ×1e8、万股 ×1e4，统一为"股"。
3. **精度**：深交所展示 2 位亿股且为**截断**（实测 3.9459 亿→3.94）；比对前将本地值按同位数截断，避免源精度不足被误判 AUDIT；未截断差异写入 `raw_rel` 供审计。
4. **字段口径守卫**：配置字段必须等于登记口径字段（`required_field`）；上交所另校验 `A_UNLIMIT_VOL <= TOTAL_DOMESTIC_VOL`。异名异义 → `caliber_not_comparable`，不落结论（R1）。
5. **频率/R4**：`data_date` 与上次相同 → `SKIP_NO_NEW_DISCLOSURE`，不判 AUDIT。
6. **能力边界**：本作业为「一手单源 + 抽查（交易所官方）」；只能发现本地解析/单位/时点错误，不能发现官方披露本身错误；**禁写"双源交叉验证通过"**（PM-088 / DS-AR-065 §2.3）。

## 三、验收对照

| # | 验收条件 | 结果 | 证据 |
|---|---|---|---|
| 1 | 端点固化（深 1110 / 沪 GBJG_C），连续 2 个交易日 12/12 命中、页面改版能告警 | **本日 12/12 命中**；第 2 个交易日（11-30）待跑 | `run_20261128_101837.json`；改版时 `endpoint_error` → `error_*.json` |
| 2 | 配置文件三 sink（交易所源；iFinD 保留不动） | 已建 `config/dsde122/exchange_source.json`；iFinD 配置未动 | `git status` 无 `ifind_connector.json` 变更 |
| 3 | 留痕 `run_/audit_/error_` | 已产出 | `data/dsde217/` |
| 4 | as-of 对齐交易所数据日期 | 已实现 | `caliber.as_of_rule` / `results[].local_as_of` |
| 5 | 单位换算正确 | 已实现 | 亿股×1e8、万股×1e4 |
| 6 | 0.1% 阈值硬编码 | `FLAG_THRESH=0.001` | 源码常量 / run json `threshold` |
| 7 | 无新增披露跳过 | R4 实测 12/12 SKIP | `/tmp/dsde217_r4` |
| 8 | 无凭证 Ubuntu 跑通、iFinD 不切断 | 已跑通；`--source ifind` 保留 | 本机实跑；源码保留 iFinD 函数 |

## 四、反例门槛 R1–R4（派单 §五）

| # | 反例输入 | 实际行为 | 证据 |
|---|---|---|---|
| R1 | 端点 200 但字段换成总股本（szse→`agzgb`、sse→`TOTAL_DOMESTIC_VOL`） | 12 条全 `NOT_RUN / caliber_not_comparable`；无 audit；无 error | `/tmp/dsde217_r1` |
| R2 | 两个端点连续失败（`invalid.invalid`，timeout=3、retry=0） | 12 条 `NOT_RUN`；落 `error_*.json`（`EXCHANGE_SOURCE_UNAVAILABLE`）；iFinD 未动 | `/tmp/dsde217_r2` |
| R3 | 差异 >0.1%（真实数据） | 3 项 AUDIT 落 `audit_*.json`（含 local/exchange/rel/source_url/review_direction），不自动改库 | `data/dsde217/audit_20261128_101837.json` |
| R4 | `data_date` 与上次相同 | 12 条 `SKIP_NO_NEW_DISCLOSURE`；不判 AUDIT | `/tmp/dsde217_r4` |

## 五、本次 AUDIT 3 项（留痕，非裁决）

| 标的 | 本地流通股 | 交易所流通股 | rel | 本地最近变动日 | 初步方向 |
|---|---|---|---|---|---|
| sz.001400 | 32,214,000 | 35,000,000 | 8.57% | 2026-06-30 | 本地未更新（交易所总股本 0.84 亿与本地一致，仅流通口径差） |
| sz.002881 | 223,868,360 | 183,000,000 | 21.86% | 2026-09-30 | 本地未更新（交易所总股本 2.66 亿 < 本地 3.02 亿，疑发生减资/回购注销类变动） |
| sh.688237 | 89,681,952 | 89,962,200 | 0.31% | 2026-06-30 | 本地未更新（小幅增发/解禁类变动） |

> 三项差异均与"本地 `share_capital` 变动日早于交易所数据日期"相关。按 R3 回查公司股本变动公告/定期报告原文核实后转人工复核；本作业**不裁决、不改库**。

## 六、未知 / 未覆盖

1. **连续 2 个交易日稳定性**：今日（周六）为第 1 次，第 2 次需 11-30（周一）实跑；页面改版告警为逻辑覆盖，尚无真实改版样本。
2. 深交所列表为 2 位亿股，极小市值标的的 0.1% 判别受源精度限制；已用"同位数截断 + raw_rel"缓解，但无法突破源精度。
3. 上交所 `A_UNLIMIT_VOL` 与本地"已流通股份"在极端情形（B股/CDR/存托凭证）下的口径边界未逐一验证；本次 12 只样本无此情形。
4. AUDIT 3 项的真实原因未查公告原文（本单不含公告回查）。
5. iFinD 兜底链路未实跑验证（本单只读保留，不启停）。

## 七、边界声明

- 未写生产库、未回填、未拉数入库；`data/fusiontrader.db` mtime 仍 `2026-11-28 00:17:23`。
- 未改 iFinD 配置/未启停服务/未装包/未动定时器；未创建或修改 `复核报告-*.md`；未 `git add`/`commit`/`push`。
- 取证仅落 `data/dsde217/` 与 `/tmp`（不入 git）。
- 是否放行、是否退役 iFinD、是否更新索引主表，由 PM 验收后裁定。

---

*数据工程 · 2026-11-28 10:20 · DS-DE-217 · 阶段二实装 · 交易所官方源 · 零写库 · 9 COMPARED / 3 AUDIT / 0 NOT_RUN*
