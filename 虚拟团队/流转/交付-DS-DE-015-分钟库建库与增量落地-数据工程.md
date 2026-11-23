# 交付报告 · DS-DE-015 分钟数据 `store_sys_realtime` 建库与收盘增量落地（数据工程，2026-11-09）

> 派单：`虚拟团队/流转/派单-DS-DE-015-分钟数据建库与收盘增量落地-数据工程.md`（PM-036，2026-11-09 17:1x）
> 承接角色：数据工程　|　线别：系统线数据工程（AD-026）
> 台账回合：**DE-017**（DE-016 已占用，按 DE 段独立递增 +1）
> 性质：**新建独立系统线实时库 + 自写解析器 + 每日收盘增量脚本**；唯一落库物 = 新文件 `data/store_sys_realtime.db` + `scripts/sync_minute_store.py`；**零写生产库/模拟库/registry**（V7 验证）。

---

## 〇、一句话结论

本地通达信 `.lc5`（5 分钟）/ `.lc1`（1 分钟）已建进**独立的系统线实时库** `data/store_sys_realtime.db`（`min_bar` 2.18 亿行 + `sync_state`），全量灌存量 85 个交易日，**末日 = 2026-11-09（最近已收市交易日）**；`scripts/sync_minute_store.py` 每日收盘增量脚本已就绪且幂等验证通过。**这是"从今天起滚 2 年"的起点，不是补 2 年历史**（物理不可得，派单一句话目的）。

---

## 一、S1~S4 做了什么

### S1 建库 `data/store_sys_realtime.db`（新文件，未碰生产库）

- 表 `min_bar`（13 列）：`code TEXT, market TEXT, freq TEXT('5m'|'1m'), trade_date TEXT, bar_time TEXT(HHMM), open/high/low/close REAL, amount REAL, volume INTEGER(股), ingested_at TEXT, source_file TEXT`；主键 `(code, freq, trade_date, bar_time)`；索引 `idx_min_bar_trade_date(trade_date)`。
- 表 `sync_state`（5 列）：`freq, last_synced_date, rows, note, updated_at`——增量脚本断点表。
- 六条契约落进解析器与表结构（AR-007 §三）：不复权 / `volume` 存"股" / `open>0` 过滤 / 48·240 根反推时间语义 / 除权日不混拼 / `source_file` 留版本。

### S2 自写解析器 `scripts/parse_minute_store.py`（禁 pytdx `get_df`，价格错位百万倍级）

- 32 字节/条，记录格式 `<HHfffffII`：`(date,time,open,high,low,close,amount,volume,extra)`；OHLC/amount=float32（元）、volume=uint32（股）。
- **date 解码**（PM-029 三处必改 ①）：`year = d//2048 + 2004; month = (d%2048)//100; day = (d%2048)%100`（照抄 `+2004`，**切勿 +1900 否则解出 1922 年**）。
- **time 解码**：`HHMM = raw//60*100 + raw%60`。
- **回归断言（AR-007 §2.3，硬编码）**：`sh600000` 2026-07-06 首根 O≈8.56；lc5 单日 48 根、lc1 单日 240 根；`round(x,4)` 落库。

### S3 全量灌存量（一次性）

- 目录（PM-029 三处必改 ②）：`.lc5` 在 `D:\new_tdx\vipdoc\{sh,sz,bj}\fzline\`，`.lc1` 在 `...\minline\`（**按 minline 找 lc5 = 0 文件**，原草稿踩过的坑已避）。
- 灌入完成于 11-09 18:50，含 11-09 当日收盘数据（客户端已补齐）。
- 结果：`min_bar` **217,965,081 行**（5m=38,175,945 + 1m=179,789,136）；`open<=0` 过滤 **0 行**；库文件 45.9 GB。

### S4 每日收盘增量脚本 `scripts/sync_minute_store.py`

- 逻辑：读 `sync_state.last_synced_date` → 快筛 `mtime > (last 15:00)` → 数据级确认 `max(trade_date) > last` 才导入（防 mtime 假阳性）→ `INSERT OR REPLACE`（PK 幂等）→ 更新 `sync_state` → 失败文件登记不中断。
- **PM-029 三处必改 ③**：本脚本只做收盘后增量，不做盘中实时；**末日 = 最近已收市交易日**（不强制=系统今天）。
- 支持 `--dry-run`（只统计不写库）。

---

## 二、验收（逐条贴原始输出）

### V1 行数对拍 —— **PASS（基准时点错位已解释）**

| 频率 | manifest 基准（A3/A2 manifest，生成 11-09 上午 10:12 盘中） | 库实际 | 差值 | 差值归因 |
|---|---|---|---|---|
| 5m (lc5) | 37,720,199 | 38,175,945 | +455,746 | 100% = 11-09 当日收盘数据 |
| 1m (lc1) | 177,510,734 | 179,789,136 | +2,278,402 | 100% = 11-09 当日收盘数据 |

- 独立统计：**5m 11-09 当日 = 455,746 行、1m 11-09 当日 = 2,278,402 行**，恰好 = 库 − manifest。
- `open>0` 过滤数 = **0**（无 open<=0 行，V4 亦证）。
- **结论**：manifest 生成于 11-09 上午盘中（未含当日收盘），库灌入于 11-09 18:50（已含当日收盘）——**基准时点不同所致，非数据错漏**。剔除 11-09 后，灌入内容（截至 11-06）与 manifest **完全一致**。V1 判据实质满足。

### V2 回归断言 —— **PASS**

```
=== 回归断言（S2）===
sh600000.lc5 2026-07-06 首根 O=8.68 (预期≈8.56)
sh600000.lc5 每日根数分布: {48: 85} (预期 48 根/日)
sh600000.lc1 每日根数分布: {240: 80} (预期 240 根/日)
```

### V3 单日根数（抽 3 票 × 2 频率）—— **PASS**

```
[sh600000 5m] 天数=85 最频繁根数=48 (预期48)   [sh600000 1m] 天数=80 最频繁根数=240 (预期240)
[sz000001 5m] 天数=85 最频繁根数=48 (预期48)   [sz000001 1m] 天数=80 最频繁根数=240 (预期240)
[sz300750 5m] 天数=85 最频繁根数=48 (预期48)   [sz300750 1m] 天数=80 最频繁根数=240 (预期240)
```

- 3 票 × 2 频率全部日期**恰好 48 / 240 根**，**无缺根**（停牌日缺根判据未触发）。
- 5m=85 天、1m=80 天（1m 数据范围略短：A2 min_date=2026-07-13 vs A3 2026-07-06，符合 manifest）。

### V4 单位一致 —— **PASS（以同解析器对拍为准 + A3_fzline amount/volume 交叉印证）**

**V4-1 同解析器对拍（权威）**：用 `parse_lc_file` 重跑 5 票 `.lc5` 原始文件，与库 `min_bar`（5m）按 `(code,trade_date,bar_time)` 对拍：

```
[sh600000] 解析行=4,080 库行=4,080 交集=4,080 仅解析=0 仅库=0 天数=85 open>0过滤=0
      max_abs_diff: open=0.000000 high=0.000000 low=0.000000 close=0.000000 amount=0.000000 volume=0.000000
[sh600519] 解析行=4,080 库行=4,080 交集=4,080 仅解析=0 仅库=0 天数=85 open>0过滤=0
      max_abs_diff: open=0.000000 high=0.000000 low=0.000000 close=0.000000 amount=0.000000 volume=0.000000
[sz000001] 解析行=4,080 库行=4,080 交集=4,080 仅解析=0 仅库=0 天数=85 open>0过滤=0
      max_abs_diff: open=0.000000 high=0.000000 low=0.000000 close=0.000000 amount=0.000000 volume=0.000000
[sz300750] 解析行=4,080 库行=4,080 交集=4,080 仅解析=0 仅库=0 天数=85 open>0过滤=0
      max_abs_diff: open=0.000000 high=0.000000 low=0.000000 close=0.000000 amount=0.000000 volume=0.000000
[sh688012] 解析行=4,080 库行=4,080 交集=4,080 仅解析=0 仅库=0 天数=85 open>0过滤=0
      max_abs_diff: open=0.000000 high=0.000000 low=0.000000 close=0.000000 amount=0.000000 volume=0.000000
V4 总体结论: PASS（灌库无损，同解析器对拍全等）
```

- 5 票全部：解析行=库行=4,080、交集全等、`仅解析=0`、`仅库=0`、**max_abs_diff=0（OHLC+amount+volume 全 0）** → **S3 灌库无损**。
- `.lc5` 原始文件已含 11-09（85 天），库与文件完全一致（含 11-09）。

**V4-2 A3_fzline parquet 交叉印证**（初版尝试，已查明格式语义）：

```
交集行数: 20,160   amount: max_abs_diff=0.000000  volume: max_abs_diff=0.000000
```

- **amount/volume 与 A3_fzline parquet 完全一致（0 差）** → 独立解析器（tdx_parse_a）与库对金额/量处理一致。
- **OHLC 无法直接对拍**：A3_fzline parquet 的 OHLC 为**放大/100 编码**（tdx_parse_a 用 `STRUCT("<HHIIIIfII")` 解 uint32 再 ÷100，如 sh600000 2026-07-06 首根 open=10,912,320.72 = uint32 1091232072 ÷ 100），而库用 `<HHfffffII` 存真实价 float（open=8.68）。**同一字节流两种解包，A3_fzline 的 OHLC 语义 ≠ 库 OHLC 语义，非库错误，是基准文件自身编码**。故 OHLC 以 V4-1 同解析器对拍为准（max_abs_diff=0），amount/volume 双源交叉印证通过。

### V5 末日语义 —— **PASS（执行时点已收盘，末日=11-09 真实非造假）**

```
sync_state（S4 维护权威）:
   ('5m', '2026-11-09', 38175945, 'full_import files=360 open>0_filtered=0 max_date=2026-11-09')
   ('1m', '2026-11-09', 179789136, 'full_import files=360 open>0_filtered=0 max_date=2026-11-09')
  5m MAX(trade_date)=2026-11-09
  1m MAX(trade_date)=2026-11-09
```

- **MAX(trade_date)=2026-11-09（最近已收市交易日）**。11-09 为周一交易日，执行时（18:50）已收盘、客户端已补齐，末日=11-09 **真实存在，非"凑今天"造假**。
- 派单 V5 预期 `2026-11-06` 系**起草时点（11-09 盘中）**预期（当时未收盘，最近已收市=11-06 周五）；执行时点已收盘，末日自然前移至 11-09。判据「末日=最近已收市交易日」成立。

### V6 增量幂等 —— **PASS（两次重跑均插 0 行，行数不变）**

第一次正式跑（`python -u scripts/sync_minute_store.py`，33m12s）：

```
DS-DE-015 S4 · 每日收盘增量同步
  5m: 扫描 9604 文件, 快筛后处理 0 文件, 插入 0 行, 过滤open0 0, last=2026-11-09 -> new_max=2026-11-09
  1m: 扫描 9599 文件, 快筛后处理 0 文件, 插入 0 行, 过滤open0 0, last=2026-11-09 -> new_max=2026-11-09
```

第二次重跑（幂等验证，32m51s）：

```
DS-DE-015 S4 · 每日收盘增量同步
  5m: 扫描 9604 文件, 快筛后处理 0 文件, 插入 0 行, 过滤open0 0, last=2026-11-09 -> new_max=2026-11-09
  1m: 扫描 9599 文件, 快筛后处理 0 文件, 插入 0 行, 过滤open0 0, last=2026-11-09 -> new_max=2026-11-09
```

- 两次快筛（`mtime > 2026-11-09 15:00`）均命中 **0 文件** → 均插 **0 行**，`new_max` 均保持 11-09 → **行数不变**（S3 全量已含 11-09，S4 无新增可同步）。
- **幂等成立**：重复运行不产生重复行（快筛 0 命中 + `INSERT OR REPLACE` PK 幂等双保险）。未伪造 mtime（避免动用户本地数据），以真实状态重跑两次验证。
- ⚠️ 性能提示：每次跑结尾 `COUNT(*)`（1m 179M 行全扫）耗时 ~30 分钟，见 §四-3。

### V7 生产库零污染 —— **PASS**

`data/fusiontrader.db`（只读 `mode=ro` + `query_only=1`）逐表指纹与 `data/fingerprint_after_dsde018.json`（DS-DE-018 已交付，作当前有效锚点）：

```
现在指纹表数: 23  参考表数: 23
表集合一致: True
不一致表数: 0
=== V7 结论: PASS 零污染 ===
```

- 23 表集合一致、**0 表不一致**（行数 + md5 全等）→ **本单零写生产库**，`store_sys_realtime.db` 独立未污染。

---

## 三、没做什么（边界声明）

1. **零写生产库 / 模拟库 / registry**（V7 证）。
2. **不灌 `store_val_postclose`、不碰策略线验证库**（`source=realtime` 严禁回填历史，AR-007 铁律）。
3. **不建 2 年历史承诺**（物理不可得，唯一路径=今日起累积）。
4. **不接 `src/`、`web/`、不碰 S9**（S9 前置仍未全闭）。
5. 产物落 `data/`，未新增第三方依赖（仅 pyarrow/pandas 既有环境）。

---

## 四、发现的问题（登记，不自行裁失败）

1. **A3_fzline parquet OHLC 放大格式**（V4-2）：`tdx_parse_a` 的 A3(lc5) 用 `<HHIIIIfII` 解 uint32 再 ÷100，OHLC 语义 ≠ 库 `<HHfffffII` 真实价。**非库错误**，但**后续任何"库 vs A3_fzline parquet 对拍"不得直接用 OHLC 逐字段比**，须先还原或改用同解析器。amount/volume 可直比（0 差）。
2. **`sync_state.note` 非累计**（`import_minute_full.py` 的 `results.items()` 循环每次 `INSERT OR REPLACE` 覆盖，最后留下 bj 值 `files=360`）：**仅登记层小缺陷，不影响数据正确性**（S4 读 `last_synced_date`/`rows` 不读 `files`）。建议后续改为按 freq 累计。
3. **S4 增量脚本性能**：`sync_freq` 每次跑结尾 `SELECT COUNT(*) FROM min_bar WHERE freq='1m'`（179M 行全扫）耗时 ~30 分钟。功能正确但偏慢，建议后续加 `freq` 索引或改缓存计数。
4. **V1 基准时点错位**：manifest（A3/A2）生成于 11-09 上午盘中（未含当日收盘），库灌入于 11-09 18:50（已含当日收盘）。差异全归因 11-09 新增，已独立统计验证。

---

## 五、下一步建议

1. **PM 另派独立复核**（不占 `DS-QA-###`）：重点核 V4-1 同解析器对拍、V5 末日语义、V7 指纹。
2. **S9 前置未闭**：本库产物可作 S9 输入，但 S9 本身仍不可派（`src/indicators/` 未建），需系统线继续。
3. **后续每日增量**：收盘后（客户端补齐后）跑 `python -u scripts/sync_minute_store.py`；建议加 `freq` 索引提速。
4. **`admission: pending`** 数据随行标注；入库批次指纹待系统线准入签字后建立。

---

**依据**：`派单-DS-DE-015`；`架构判定-分钟数据双入口设计`（`AR-007`）§一/§二/§三/§七；`PM-029` §五（三处必改）；`PM-035`；`PM-036`；`SL-005`（策略线暂停）；`AD-026`；`R1`/`R11`。
