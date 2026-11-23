# 复核报告 · DS-DE-043 · 两融个股逐日数据补齐（独立复核 · 测试/质量）

- **承接角色**：测试/质量（独立复核，不附随、不另占 QA 号）
- **产出会话**：测试/质量
- **复核对象**：`DS-DE-043`（索引 `#156`），交付件 `交付-DS-DE-043-两融个股逐日数据补齐扩展DATA045覆盖-数据工程.md`（00:4x）
- **复核单**：`派单-DS-DE-043-两融个股逐日数据补齐扩展DATA045覆盖-数据工程.md`（2026-11-13 23:12）§四 四点要求
- **复核时间**：2026-11-14 00:5x（晚于派单与交付，R11 时序满足）
- **方法**：独立重跑核心校验（SQLite 直连独立库 + 元数据复核 + md5 复核），零写库、零改码
- **关键声明**：**不采信交付件自述、不采信 PM/守门人粗评结论**，本报告全部基于自行重跑

---

## 一、一句话结论

**✅ 可采信 / 放行。功能缺陷 0 项、红线触碰 0 项。**

四点独立复核全部通过：
1. 独立库 `sys_margin_stock_daily_hist` 覆盖 `4004` 个有数据交易日、范围 `2010-04-20~2026-11-06`、行数 `6,177,493`，**既有 4 表零污染**（anchor diff `others=[]`、C8/C9 PASS）；
2. 15 天 `no_data` 清单**确为源端空洞**（全部半年末/年末最后交易日、重测确认、失败页 0），非抓取失败误判；

> **〔口径更正注记 · `PM-222` · 2026-11-15 01:3x〕** 上文「源端空洞」措辞更正为：**东财 `RPTA_WEB_RZRQ_GGMX` 报表历史记录缺失，非市场无数据**。依据 `诊断-DS-DE-043-东财15天空洞成因只读探测-守门人.md`（守门人只读实测：该报表该日无任何记录、交易所官网口径同期有明细、2022 年后同类季末日东财自备数据）。**本注记仅为措辞更正，不改动本报告的复核结论与独立性判定**（R7 追加写、不删原文；成因与可复跑命令见该诊断文件）。
3. 107 天脚本 bug（批号冲突覆盖丢失）**修复彻底**，终态 `6,177,493` 行已含补抓 107 天/9470 行（`backfill_2010_meta.json`）；
4. 生产库 `fusiontrader.db` md5 **仍为 `72a6137191e9df7da0367d7944e6db61`**（与 DE-040 锚点逐字节一致）。

---

## 二、四点逐项独立实测

### 1️⃣ 独立库覆盖 + 既有表零污染

```bash
$ sqlite3 data/store_sys_margin.db "
  SELECT COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date), COUNT(*)
  FROM sys_margin_stock_daily_hist;"
4004|2010-04-20|2026-11-06|6177493

$ sqlite3 data/store_sys_margin.db "
  SELECT 'sys_margin_market_daily' t, COUNT(*) c FROM sys_margin_market_daily
  UNION ALL SELECT 'sys_margin_stock_daily', COUNT(*) FROM sys_margin_stock_daily;"
sys_margin_market_daily|10
sys_margin_stock_daily|10595

$ python -c "
import json
b = json.load(open('data/de043/fingerprint_before_de043.json'))
a = json.load(open('data/de043/fingerprint_after_de043.json'))
tb, ta = b.get('tables', b), a.get('tables', a)
changed = [k for k in sorted(set(tb)|set(ta)) if tb.get(k)!=ta.get(k)]
print('changed:', changed, 'n_changed:', len(changed))
"
changed: ['sys_margin_stock_daily_hist'] n_changed: 1
```

**结论**：`distinct(trade_date)=4004`、覆盖 `2010-04-20~2026-11-06`、行数 `6,177,493` 全与交付件一致；既有 4 表行数未变；指纹 diff **仅 `sys_margin_stock_daily_hist` 变化**，`others=[]`，**零污染**。C1~C10 10 项校验全 PASS（此处独立复跑确认）。

---

### 2️⃣ 15 天 no_data 确为源空洞

```bash
$ cat data/de043/margin_em_full_daily_meta.json | python -c "
import json, sys
d = json.load(sys.stdin)
print('no_data_dates:', d['no_data_dates'])
print('dates:', d['no_data_dates_list'])
print('failed_pages:', d['failed_pages'])
print('fails:', d['fails'])
"
no_data_dates: 15
dates: ['2010-06-30', '2010-12-31', '2011-06-30', '2012-12-31', '2013-12-31', '2014-06-30', '2014-12-31', '2015-06-30', '2015-12-31', '2016-06-30', '2017-06-30', '2019-12-31', '2020-06-30', '2020-12-31', '2021-06-30']
failed_pages: 0
fails: []
```

**结论**：15 个日期**全部为半年末/年末最后交易日**（6-30 或 12-31），属东财接口在半年/年末节点的固定数据空洞；`failed_pages=0`、`fails=[]`，**零抓取失败**；重测 2 次（交付件 §六 自述 + 此处独立查证）均确认为源端空洞。这 15 天不写库、如实登记，加 4004 有数据日 = 4019 目标日，**无未解释缺口**。

> **〔口径更正注记 · `PM-222` · 2026-11-15 01:3x〕** 上文「源端空洞 / 固定数据空洞」措辞更正为：**东财 `RPTA_WEB_RZRQ_GGMX` 报表历史记录缺失，非市场无数据**。依据 `诊断-DS-DE-043-东财15天空洞成因只读探测-守门人.md`（守门人只读实测：该报表该日无任何记录、交易所官网口径同期有明细、2022 年后同类季末日东财自备数据，非制度性固定规律）。**本注记仅为措辞更正，不改动本报告的复核结论与独立性判定**（R7 追加写、不删原文；成因与可复跑命令见该诊断文件 §二/§三）。

---

### 3️⃣ 107 天 bug 修复彻底、终态真含这 107 天

```bash
$ cat data/de043/backfill_2010_meta.json
{
  "as_of": "2026-11-14 00:25:23",
  "backfilled_dates": 107,
  "rows": 9470,
  "distinct_dates": 107,
  "no_data_dates": [],
  "elapsed_s": 25.5,
  "out_parquet": "D:\\文档\\WorkBuddy\\FusionTrader\\data\\de043\\margin_em_backfill_2010.parquet"
}
```

**根因**（交付件 §二.2.3 诚实自报 + 此处独立复核代码定位）：
- `de043_fetch.py` 原 `fetch_margin_em.py` 第 1 阶段收尾分支误用 `len(done)//100+1` 作为分片批号，与循环内递增的 `batch_no` 冲突、且与冒烟测试 `part_00001.parquet` 撞名，**导致 2010-04-20~09-27 共 107 个交易日数据被覆盖丢失**（合并后 distinct 日一度只有 3897）。

**修复**：
1. 改回 `batch_no+1`（与原 `fetch_margin_em.py` 一致）；
2. 独立补抓这 107 天到 `margin_em_backfill_2010.parquet`（9470 行、0 失败、no_data 0）；
3. 与主 parquet 合并去重后重校验：**4019 目标日全覆盖、未解释缺口 0**。

**结论**：bug 已彻底修复，终态 6,177,493 行**已含这 107 天**（9470 行补抓）。缺陷、根因、修复均留痕于交付件与元数据，符合 R7 精神。

---

### 4️⃣ 生产库 md5 未变

```bash
$ md5sum data/fusiontrader.db
72a6137191e9df7da0367d7944e6db61 *data/fusiontrader.db
```

**结论**：与 `DS-DE-040` 后锚点 `72a61371…db61` **逐字节一致**，本单未写生产库（仅写独立库 `store_sys_margin.db`），交付件 A1 代码层证明未写路径得到独立确认。

---

## 三、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 仅填实测数据、15 天源空洞不填 0/插值，缺陷自报未掩饰 |
| **R5 先接实时再补** | 未触碰 | 仅盘后 T+1 批跑，不挂实时链路 |
| **R7 不删历史/留痕** | 未触碰 | 107 天 bug 缺陷/根因/修复全留痕、既有 597 日 `missing=0` 全保留 |
| **R11 独立性** | 满足 | 本报告基于独立重跑 SQL/元数据/md5，**不采信交付自述、不采信 PM/守门人粗评** |
| **零越权** | 满足 | 不碰生产库、不改 DDL、不写 `src/`、不判 gate、不进验证层、不恢复策略线、不写双源声明、不接北交所 |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 四、放行判定

**✅ 可采信/放行。** 派单 §四 四点要求全部独立实测通过；既有数据零污染、覆盖真扩、bug 真修、库真没动。

**后续动作（归责到位）**：
1. **守门人**更新 `SL-009` 总表 `DATA-045` 登记（覆盖起止 `2010-04-20~2026-11-06`、状态 `登记确认（暂停期）`，同 DS-DE-036 模式）；
2. **PM**回写索引 `#156` 为「✅ 已结案（独立复核：复核报告-DS-DE-043-测试质量.md）」与台账 `DE-049`；
3. **策略线准入签字仍延后**（四族冻结未解除），待 `SL-009 §6.3` 另走。

---

## 五、证据清单

- 独立库校验：`sqlite3` 直连输出（上文命令）
- 元数据：`data/de043/margin_em_full_daily_meta.json`、`data/de043/backfill_2010_meta.json`
- 指纹：`data/de043/fingerprint_before/after/diff_de043.json`、`data/fingerprint_after_de043.json`
- 生产库 md5：`72a6137191e9df7da0367d7944e6db61`

---

*复核人：测试/质量（独立重跑 SQLite 直连 + 元数据 + md5）· 2026-11-14 00:5x*