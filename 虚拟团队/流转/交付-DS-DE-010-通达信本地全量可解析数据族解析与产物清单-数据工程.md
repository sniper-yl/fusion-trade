# 交付 · DS-DE-010 · 通达信本地全量可解析数据族解析与产物清单（数据工程）

> 派单：`虚拟团队/流转/派单-DS-DE-010-通达信本地全量可解析数据族解析与产物清单-数据工程.md`（状态：已派发生效，mtime 2026-11-09 01:45，`PM-013`）  
> 承接角色：数据工程　|　线别：系统线数据工程（AD-026，不挂策略线前置、不判 gate1）  
> 性质：全量解析（二进制→结构化中间产物），**不写生产库、不写模拟库、不改 `src/`、不重取指纹、不动阈值/口径、不判 gate**。唯一允许新增＝`scripts/` 新文件 + `data/tdx_parsed/` 产物 + 台账回合 + 本交付报告。  
> 解析≠入库≠合规可用：全部产物落 `data/tdx_parsed/`，标 `admission: pending`。

---

## 一、改了什么（文件/脚本/产物）

### 1. 新建解析/验证脚本（`scripts/`，共 13 个）

| 脚本 | 对应族 | 作用 |
|---|---|---|
| `tdx_parse_a.py` | A1 日线 (.day) | `TdxDailyBarReader` 全量解析，分片 parquet + `done_shards.json` 可续跑 + `failures.csv` |
| `tdx_parse_a4_gbbq.py` | A4 除权除息 (gbbq) | `pytdx.reader.GbbqReader` 全量 → `gbbq.csv` + category/market 分组 + `base.map_lines.txt` |
| `tdx_parse_b1_gpcw.py` | B1 财务 (gpcw) | `HistoryFinancialReader`（必须传路径），`MIN_REAL_BYTES=24` 判空壳，输出 `gpcw_all.parquet` + per-period 明细 |
| `tdx_parse_b2_gps.py` | B2 持仓 (gpsh/gpsz/gpbj) | `is_date_u32()`/`scan_layout()`/`probe_file()`，600 抽样/族，输出 `probe_report.json` |
| `tdx_parse_b2_null.py` | B2 零假设 | 零假设校验，`random_p()` 实测 6e-6 vs 理论 3.486e-6，输出 `null_hypothesis.json` |
| `tdx_parse_b3_dbf.py` | B3 代码基础 (base.dbf) | 手工 DBF 解码（py3.14 无 dbfread），输出 `base_dbf.parquet/csv` + `field_profile.csv` |
| `tdx_parse_b4_blocks.py` | B4 板块 | `tdx_blocks.json` 4 键拆表、`tdxhy/tdxzsbase.cfg` 按 `|` 拆、`BlockReader` 失败留白 |
| `tdx_parse_b5_codes.py` | B5 代码表/导出/cfg | 头嗅探 + 文本/TSV 判定，`verdict()` 三值判定，`real_format` 记 text(tsv) |
| `tdx_parse_c_probe.py` | C 档探测 | 熵/可打印率/日期串/u32 日期命中/容器魔数，输出 `probe_report.json` |
| `tdx_c_verdict.py` | C 档裁决 | 基于 probe_report 逐族三值裁决（可解/非数据/待解），输出 `c_verdicts.json` |
| `tdx_parse_c_text.py` | C-2 文本族 | C-2 全量拆表 + signals 族合并（7,091,070 行）+ zip 成员清单 |
| `tdx_d_exclude.py` | D 档排除 | 12 组、2,833 文件排除清单，输出 `D_excluded.json` |
| `tdx_verify_sample.py` | 验收 | A1/A2/A3 重扫对账 + 每族随机 3 文件独立复核 + B1 独立重读 + B3/B4 交叉校验，输出 `verify_sample.json` |

### 2. 新建产物树（`data/tdx_parsed/`，全部只读，未写入任何数据库）

| 子目录/文件 | 核心指标 |
|---|---|
| `A1_lday/` | 31 分片 / 580 MB / **29,836,673 行**；sh 6,053 / sz 5,928 / bj 361；1990-12-19~2026-11-06 |
| `A2_minline/` | 24 分片 / 1,987 MB / **177,510,734 行**；2026-07-13~2026-11-06（≈80 交易日） |
| `A3_fzline/` | 25 分片 / 544 MB / **37,720,199 行**；2026-07-06~2026-11-06 |
| `A4_gbbq/` | `gbbq.csv` **194,351 行**，1990-03-01~2026-11-13；15 个 category，6,339 只代码；`base.map` 8,001 行 |
| `B1_gpcw/` | `gpcw_all.parquet` 303 MB，**294,884 行、660 列**；1991-12-31~2026-09-30（120 非空 + 28 空壳）；`as_of: unresolved` |
| `B2_gps/` | gpsh 4,602 / gpsz 4,125 / gpbj 605；零假设检验证实日期整型真实存在但偏移不固定（**待解**） |
| `B3_base_dbf/` | `base_dbf.parquet/csv`，**8,008 行 × 40 字段**；GXRQ=数据更新日 |
| `B4_blocks/` | `tdx_blocks.json` 4 键（concept 269 / industry 111 / stock_to_hy 5,586 / zs_map 604）；`tdxhy.cfg` 5,667 行、`tdxzsbase.cfg` 1,126 行 |
| `B5_codes/` | 3 代码表（neeqcode 6,468 / specgpext 5,581 / ggqqcode 600）+ 6 导出 TSV + 25 cfg；逐文件判定格式 |
| `C_probe/` | 可解 17 / 非数据 10 / 待解 16；C-2 文本族全解 + signals 族 **7,091,070 行**；8 个 zip 容器列成员 |
| `D_excluded.json` | 12 组、**2,833 文件**排除（cloud_cfg 790 / jspages 711 / chrome 70 / dll-exe 160 等），**不计入解析成果** |
| `verify_sample.json` | 独立复核验收，全部 `match=true` |

### 3. 配置
- `.gitignore` 已追加 `data/tdx_parsed/`（不提交数 GB 产物）。

---

## 二、怎么验收（可运行、可复核）

1. **运行独立复核**：`python scripts/tdx_verify_sample.py` → 生成 `data/tdx_parsed/verify_sample.json`，逐项核对 `match=true`。
   - A1/A2/A3：重扫与 manifest 逐市场一致（sh/sz/bj 文件数与 rows 一致）。
   - 抽样独立复核：A1 sh600970 5,105 行；A2 三票 18,960 行；A3 三票 4,032 行。
   - B1：独立重读 3 期 match=True。
   - B3：8,008 vs 8,008 match。
   - A4：194,351 vs 194,351、cat1 63,929 vs 63,929 全 match。
2. **逐子目录核对 manifest**：`manifest.json` 中 `files_ok` / `rows_total` / `by_market` 与源目录独立计数一致，`files_failed=0`。
3. **与 pytdx 官方 reader 对拍**：sh600000.day / sz000001.day / sh600000.lc1 / sh600000.lc5，`max_abs_diff = 0`、日期全对。
4. **环境自检**：`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → 89 passed（未因本单回归）。

---

## 三、自查结果

- A1：12,342 文件全成功、0 失败、29,836,673 行、80.6s；与 pytdx 对拍 max_abs_diff = 0。
- A2：9,598 文件、0 失败、1.78 亿行；跨度 2026-07-13~2026-11-06（≈80 交易日），**印证客户端 100 天物理上限，不得宣称 ≥2 年历史**。
- A3：9,603 文件、0 失败、3,772 万行；跨度 2026-07-06~2026-11-06。
- A4：194,351 行、15 个 category（cat1=63,929 单列）、market 0/1/2 = 116,736/69,356/8,259、6,339 只代码；base.map 8,001 行 × 12 字节定长。
- B1：148 文件 = 120 非空全解 + 28 空壳 + 0 失败、294,884 行、660 列；**gpcw 不含实际公告日**（658 列日期画像无一列为日期主）。
- B2：gpsh 4,602 / gpsz 4,125 / gpbj 605；零假设检验：observed_hits=82,552 vs expected_hits_random=6.4，日期整型真实存在但 `repeat_offsets=0`（**待解，结构候选已留证，不臆测字段**）。
- B3：8,008 行 × 40 字段全解；GXRQ 为数据更新日，MODIDATE/GDRS/ZPG 全空。
- B4：tdx_blocks.json 4 键全部拆表；tdxhy.cfg 5,667 行、tdxzsbase.cfg 1,126 行；blocknew 2/gs_bak 19 个 .blk 按文本行解出；infoharbor_block.dat/spblock.dat BlockReader 失败留白。
- B5：3 代码表 + 6 导出 + 25 cfg 逐文件判定；2 个 pending-probe（profile.dat/relation.dat）；1 个 empty-file。
- C：可解 17 / 非数据 10 / 待解 16；sh.th2/sz.th2/bj.th2 空预分配缓存（非零<0.01%）；sh/sz/bj.tfz 全零；sbdiv/sbcwdata/hkcwdata/hkqxinfo/hkqxinfo2 熵≈7.9（私有压缩/加密未破）；*.tnf 为 IP 列表（非数据）；zhb.zip 47 成员、BlockMap/*.dat 标准 zip。
- C-2：10 个文本族全解 + signals 族 7,091,070 行、4 列。
- D：12 组、2,833 文件排除（不计入解析成果，不得以文件数充数）。
- **验收 §四.7 全部通过**：重扫与 manifest 逐市场一致；抽样独立复核全部 match；B1/B3/B4 交叉校验 match；与 pytdx 官方 reader 对拍 max_abs_diff = 0。

---

## 四、数据口径声明（必答）

**本轮未动过数据清洗/填充逻辑。**

本单为只读解析，未写入任何生产库/模拟库/表，未做前向填充、未插值、未倒推宽表，未打 `filled: true`（因未涉及落库）。财务族（B1 gpcw）已显式标 `as_of: unresolved`，并附三条 `forbidden_fields`：
1. 禁止按 `report_date` 回填历史截面（L23 前视）；
2. 禁止 `col*` 科目名推断（无对照表，禁止臆造）；
3. 禁止本族产物用于因子/回测/gate。

财务族**禁止入库验证库、禁止用于任何因子/回测/gate**。产物仅落 `data/tdx_parsed/`，`admission: pending`，入库由 DS-DE-008（索引 #11）另派。

---

## 五、指标来源声明（必答）

**未动过指标计算。**

本单未动指标计算，未判 gate1，不涉及 `indicators/`，不涉及盘后与实时同步。因子准入与 gate 判断归策略线守门人与架构，本单不越界。

---

## 六、未成交/未执行记录（必答）

**无。**

本单不涉及回测、信号生成或交易执行，不存在信号触发但未成交/未执行的记录。

---

## 七、遗留/风险

1. `manifest_index.md` 四档逐族总账（A/B/C/D 一行一族，标「全量/部分/留白/排除」+ 理由）尚未写入（派单 §四.7 要求）。
2. 台账回合 **DE-002** 尚未写入 `05-台账.md`（下一步随本交付写入）。
3. A2/A3 分钟/分笔线跨度仅 ≈80/4 个月，不足 2 年历史，不得据此判放行或宣称覆盖 ≥2 年。
4. B2 gps 持仓族结构未破（日期偏移不固定，非定长记录），标「待解」，留证不臆测。
5. C 档 sbdiv/sbcwdata/hkcwdata/hkqxinfo/hkqxinfo2 等高熵文件疑私有压缩/加密，未破解。
6. 财务族真公告日缺失，待 DS-DE-011 外部补源；658 列科目映射未做。
7. 入库唯一通道为 DS-DE-008（索引 #11），本单不写库；补不齐≠禁用，真公告日可外部补（AR-003）。

---

## 八、依据链

`派单-DS-DE-010-*.md`（mtime 2026-11-09 01:45，`PM-013`）；`SL-009`（唯一权威）§二/§四/§五/§6.1~6.4/§6.6/§6.7 准入 8 问；`SL-005` §9.2/9.3/9.4；`SL-008` §四阶段 0；`流转/说明书-数据底座基线-架构.md`；`00-任务闭环索引.md` §一 #11/#12/#13；`05-台账.md` `PM-012`/`AR-002`/`DE-001`/`DE-004`；`data/tdx_parsed/*/manifest.json`、`data/tdx_parsed/verify_sample.json`；产品规范 V2.1 §3.1.4；AD-023/AD-025/AD-026；R1/R5/R7/R11/L23；py3.14 解释器 `C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`。
