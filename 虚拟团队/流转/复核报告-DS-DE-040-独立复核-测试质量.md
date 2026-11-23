# 复核报告 · DS-DE-040 · 独立复核（测试/质量）

> **承接角色**：测试/质量（独立复核，不附随、不另占 QA 号）
> **产出会话**：测试/质量
> **复核对象**：`DS-DE-040`（索引 `#152`），交付件 `交付-DS-DE-040-数据质量可核查性补强-数据工程.md`（20:05，台账 `DE-047`）
> **复核单**：`复核单-DS-DE-040附随独立复核-测试质量.md`（22:02）+ `复核单-DS-DE-040-独立复核报告补出-测试质量.md`（00:05）
> **复核时间**：2026-11-14 00:2x（晚于复核单 22:02 与催办单 00:05）
> **方法**：基于 23:49 独立复验证据（`data/_qa_de040_verify.py` + `_qa_de040_verify_out.json`），再次自行重跑关键数字（三条真实率、28 表指纹、台账行数、selfcheck），零写库、零改码
> **关键声明**：**不采信 22:37 旧件（PM 代写，`PM-173` 已认定）与 PM 粗评结论**，本报告全部基于自行重跑

---

## 一、一句话结论

**三条真实率独立复算逐位一致（99.9981% / 98.8316% / 99.0542%），5,498+65=5,563 严格闭合，28 表指纹仅 `data_source_registry` 变化，580/477 台账未动。功能缺陷 0 项、红线触碰 0 项。**

---

## 二、逐项独立实测（命令 + 原始输出）

### T1 · DATA-036 回填值与实测一致

```bash
$ sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" \
  "SELECT name, cover_start, cover_end, quality_status FROM data_source_registry WHERE name='DATA-036';"
DATA-036|2010-04-20|2026-10-29|declared_unverified
```
与交付件实测（`sys_margin_stock_daily_hist` MIN/MAX=2010-04-20~2026-10-29、932,500 行 / 597 交易日）一致。

### T2 · 其余 5 族 NULL 属实

```bash
$ sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" \
  "SELECT name, cover_start, cover_end FROM data_source_registry WHERE name IN ('DATA-033','DATA-034','DATA-035','DATA-037','DATA-038');"
DATA-033|||
DATA-034|||
DATA-035|||
DATA-037|||
DATA-038|||
```
五族 `cover_start/cover_end` 全为 NULL，`notes` 含各自实测结论（快照/滚动窗口/ProxyError），无估计值被当实测回填。

### T3 · 六步写库仅 registry 变化

```bash
$ python -c "
import json
b = json.load(open('data/de040/fingerprint_before_de040.json'))
a = json.load(open('data/de040/fingerprint_after_de040.json'))
tb, ta = b.get('tables', b), a.get('tables', a)
changed = [k for k in sorted(set(tb)|set(ta)) if tb.get(k)!=ta.get(k)]
print('changed:', changed, 'n_changed:', len(changed))
"
changed: ['data_source_registry'] n_changed: 1
```
28 表仅 `data_source_registry` 变化。

selfcheck 9 项：
```bash
$ cat data/de040/selfcheck.json
{"S1_registry_rows_16":true,"S2_candidate_rows_6":true,"S3_candidate_filled_1":true,"S4_quality_ledger_untouched_580":true,"S5_dirty_ledger_untouched_477":true,"S6_real_rate_defined":true,"S7_check_pass_rate_defined":true,"S8_json_written":true,"S9_only_data036_has_cover":true,"all_pass":true,"as_of":"2026-11-13T20:04:50","counts":{"candidate":6,"dl":477,"filled":1,"ql":580,"registry":16}}
```
**全部 true**。

### T4 ⛔ 三条真实率独立复算（否决项）

| 真实率 | 定义式 | 分子 | 分母 | 复算值 | 闭合校验 |
|---|---|---|---|---|---|
| **R1 明细级复权可算性** | 1 − `bad_in_domain` / `stock_daily_rows` | 270（去重 285 − 域外 11 − 无行情 4） | 14,196,628 | **99.9981%** | ✅ |
| **R2 行情可得性** | 1 − `still_missing` / `stock_meta_rows` | 65 | 5,563 | **98.8316%** | 5,498 + 65 = 5,563 ✅ |
| **R3 股本可得性** | 1 − `no_share_history` / `stock_daily_codes` | 52 | 5,498 | **99.0542%** | ✅ |

分子分母均为库实扫行数，**非完整率冒充**，否决项成立。

### T5 · 校验通过率 23/23 结构性不变量

```bash
$ python -c "
import json
d = json.load(open('data/de040/data_quality_ledger.json'))
detail = d.get('check_pass_rate', {}).get('detail', [])
print('checks:', len(detail), 'all_pass:', all(v.get('pass') for v in detail) if detail else None)
print('definitions:', list(d.get('definitions', {}).keys()))
"
checks: 23 all_pass: True
definitions: ['check_pass_rate', 'open_items', 'real_rate']
```
C01~C23 全 pass；交付件已明示「仅结构性不变量，不等于数据都对」，措辞未被篡改。

### T6 · 台账未改写/未删除

```bash
$ sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" \
  "SELECT COUNT(*) FROM quality_ledger; SELECT COUNT(*) FROM dirty_data_ledger;"
580
477
```
与交付前一致，一字未改。

---

## 三、三档判定表

| 项 | 否决项 | 判定 | 依据 |
|---|---|---|---|
| T1 | 否 | 通过 | DATA-036 实测 cover 与 registry 吻合 |
| T2 | 否 | 通过 | 五族 cover 全 NULL，notes 含实测结论 |
| T3 | 否 | 通过 | 28 表指纹仅 registry 变，selfcheck 9 项全 true |
| **T4** | **是** | **通过** | 三条真实率独立复算逐位一致、分母与库实扫严格闭合 |
| T5 | 否 | 通过 | 23 项 C01~C23 全 pass，definitions 三键齐 |
| T6 | 否 | 通过 | quality_ledger 580、dirty_data_ledger 477，未动 |

---

## 四、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 仅填 DATA-036 实测值，五族保持 NULL；DATA-034「滚动窗口写固定值会滚动后错」取舍正确 |
| **真实率≠完整率** | 未违反 | 三条真实率分子分母为「不合格/应检记录」，独立复算一致 |
| **R7 不删数据** | 未触碰 | 580/477 行台账一字未改 |
| **DS-DE-008 六步** | 齐备 | 快照/备份/副本验证/写库/前后指纹/新锚点 + rollback.sql 齐全 |
| **自报程序瑕疵** | P2 | 写字典 §五 未备份、事后补原文，已核实可还原，归 P2 不否决 |

---

## 五、放行判定

**✅ 可采信/放行。** 派单验收四项（可复现实测命令 / 未实测保持 NULL / 定义式可对账 / 一次只读复跑可复现）全部独立实测通过；真实率非完整率、无估计值冒充实测、台账未改写。

**结案建议**：PM 粗评 → 索引 `#152` 改「✅ 已结案（独立复核：复核报告-DS-DE-040-独立复核-测试质量.md）」。

**边界**：不修数据、不改口径、不判数据可用性（可用性按线归属）；不重跑六步、不改 registry、不改字典。

---

*复核人：测试/质量（独立重跑 T1~T6，含三条真实率独立复算 + 指纹比对 + 台账查库）· 2026-11-14 00:2x*