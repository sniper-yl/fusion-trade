# 派单 · DS-DE-015 · 分钟数据 `store_sys_realtime` 建库与收盘增量落地（数据工程）

> **发单**：PM（`PM-036`，2026-11-09 17:1x，**三处必改已并入正文**）　|　**承接**：数据工程　|　**线别**：系统线（实时展示侧）
> **来源**：`架构判定-分钟数据双入口设计-架构.md` §七 草稿 + `PM-029` §五 三处必改。原号 `DS-DE-015` 沿派不跳（PM-033 曾把 016 排在 015 前，属"可执行时点才派"制度内的合法先后）。
> **一句话目的**：把本地 `.lc5`（5 分钟）/ `.lc1`（1 分钟）建进**独立的系统线实时库** `data/store_sys_realtime.db`，先全量灌存量（~100 天），再给一个每日收盘后跑的增量脚本。**这是"从今天起滚 2 年"的起点，不是补 2 年历史（物理不可得）。**

---

## 〇、执行前必读

1. 先查 `00-任务闭环索引.md`（本单 = #24，状态由"待修草稿"改"已派发"）。
2. 通读 `架构判定-分钟数据双入口设计-架构.md` §二（两库分离/解析器规格）§三（六条契约）。**本单与 `DS-DE-017/018` 相互独立，可交错执行，但交付分开。**
3. **三处必改（PM-029 裁定，已写进下文，按本版执行，不要找回调）**：
   - ✅ 解析公式补齐：`date` 解码 `year=(d>>11)+2004, month=(d>>7)&0xF, day=(d>>3)&0x1F, (d&7)=weekday`（**pytdx minbar 同款，照抄 `+1900` 会解出 1922 年**）；`time` 解码 `HHMM = raw//60*100 + raw%60`；
   - ✅ 目录改对：`.lc5` 在 `D:\new_tdx\vipdoc\{sh,sz,bj}\fzline\`（sh 4,850 / sz 4,393 / bj 360 = **9,603**），`.lc1` 在 `...\minline\`（4,847 / 4,392 / 360 = **9,600** 附近，执行时实测为准）。**按 minline 找 lc5 = 0 文件**（原草稿踩过）；
   - ✅ 删「含当日」：本地 `.lc5/.lc1` 为 **T 日 23:xx 后客户端补齐**（PM-029 实测：11-09 交易日，lc5 末日=11-09 的文件数 **0**）。**本单只做收盘后增量，不做盘中实时**；验收里「首尾日期连续」改为「**末日 = 最近已收市交易日**（不强制=系统今天）」。

## 一、任务（4 步）

### S1 建库 `data/store_sys_realtime.db`（新文件，**不碰生产库**）

- 表 `min_bar`：`code TEXT, market TEXT, freq TEXT('5m'|'1m'), trade_date TEXT, bar_time TEXT(HHMM), open/high/low/close REAL, amount REAL, volume INTEGER(股), ingested_at TEXT, source_file TEXT`；主键 `(code, freq, trade_date, bar_time)`；索引 `(trade_date)`。
- 表 `sync_state`：`freq, last_synced_date, rows, note, updated_at`——增量脚本的断点表。
- 六条契约落进表设计注释（AR-007 §三）：**不复权 / volume 存"股" / `open>0` 过滤 / 48·240 根反推时间语义 / 除权日不混拼 / source_file 留版本**。

### S2 自写解析器（**禁 pytdx `get_df`**——价格错位百万倍级，AR-007 §一 E1 实测坐实）

- 32 字节/条，记录格式 `<HHIIIIfII`（A3 manifest 已验证 `max_abs_diff=0` 对拍，可作实现参考基线）；OHLC/amount = `float32`（元）、volume = `uint32`（股）；
- **回归断言（AR-007 §2.3，硬编码进脚本）**：`sh600000` 2026-07-06 首根 O≈8.56；lc5 单日 48 根、lc1 单日 240 根；volume÷100 手数合理。

### S3 全量灌存量（一次性）

- lc5：9,603 文件 → `min_bar`（预期 ≈**37,720,199 行**，与 A3 manifest 对拍）；lc1：≈**177,510,734 行**（与 A2_minline manifest 对拍，**先抽 3 票验证行数吻合再全量**，全量约 500MB+，磁盘与耗时先估后跑）。
- `open>0` 过滤，被过滤行计数入 `sync_state.note`。

### S4 每日收盘增量脚本 `scripts/sync_minute_store.py`

- 扫 `fzline/minline` 中 mtime 新于 `last_synced_date` 的文件 → 解析 → `INSERT OR REPLACE`（去重覆盖当日）→ 更新 `sync_state`；
- **只进 `store_sys_realtime.db`**；幂等（同日重跑不产生重复）；失败票登记不中断批次。

## 二、验收（逐条贴原始输出，R1 不许用"已执行"代替）

| # | 项 | 判据 |
|---|---|---|
| V1 | 行数对拍 | lc5 灌入行数 = manifest `rows_total` **37,720,199**（±`open>0` 过滤数，过滤数单列）；lc1 同法 |
| V2 | 回归断言 | S2 三条断言全过，贴输出 |
| V3 | 单日根数 | 抽 3 票 × 2 频率：5m=48 根、1m=240 根（停牌日缺根如实登记，不算失败） |
| V4 | 单位一致 | 抽 5 票与 `data/tdx_parsed/A3_fzline` 对应 parquet 逐字段对拍 `max_abs_diff=0` |
| V5 | 末日语义 | `SELECT MAX(trade_date)` = 最近**已收市**交易日（预期 `2026-11-06`）；**不得**为凑"今天"造假 |
| V6 | 增量幂等 | 用假 mtime 重跑 S4 两次，行数不变 |
| V7 | 生产库零污染 | `data/fusiontrader.db` 逐表指纹与当前有效锚点一致（**若 `DS-DE-018` 已交付则用 `data/fingerprint_after_dsde018.json`，否则用 `fingerprint_after_dsde008_a2.json` 并注 registry 行以 018 更正为准**）；只读打开 |

## 三、硬约束

1. **零写生产库/模拟库/registry**；本单唯一落库物 = 新文件 `store_sys_realtime.db` + 脚本。
2. **不灌 `store_val_postclose`、不碰策略线验证库**（`source=realtime` 严禁回填历史，AR-007 铁律）；不建 2 年承诺（物理不可得，唯一路径=今日起累积）。
3. 不接 `src/`、`web/`、不碰 S9（S9 前置仍未全闭）。
4. 数据 `admission: pending` 标注随行；产物落 `data/`，不新增第三方依赖。
5. 台账回合自取：**执行时先 `grep -oE "^## 回合 DE-[0-9]+" 05-台账.md | sort -u | tail -1` 取现最大号 +1**（现为 `DE-009` → 预期 `DE-010`；若 `DS-DE-017/018` 已先落 DE-010/011 或 `DE-015` 补记已到账则顺延），**当回合落盘**——自述有回合而台账查无的坑（DE-016 踩过）不要再踩。

## 四、交付

`交付-DS-DE-015-分钟库建库与增量落地-数据工程.md`：S1~S4 做了什么（贴 V1~V7 输出）/ 没做什么 / 发现的问题 / 下一步建议。附随独立复核由 PM 另派（不占 `DS-QA-###`）。

**依据**：`架构判定-分钟数据双入口设计`（`AR-007`）§一/§二/§三/§七；`PM-029` §五（三处必改）；`PM-035`；`SL-005`（策略线暂停）；`AD-026`；`R1`/`R11`。
