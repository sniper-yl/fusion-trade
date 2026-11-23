# 交付 · DS-DE-125 · 复权因子回填(11-09~11-20) + B 侧因子重算(11-20) + 防复发自检（数据工程·系统线）

- **单号**：DS-DE-125（系统线·数据工程段，PM-427 §二 派单）
- **台账**：DE-151（策略线 DE 段自取；DE-149/150 已被 SL-DE-119/SL-DE-118 R7 占用，本单取 DE-151，落盘前 `grep -c '^## 回合 DE-151'`=0 自检未撞号）
- **交付时点**：2026-11-22 00:5x
- **证据目录**：`data/dsde125/`

---

## 〇、前置状态核实（派单 §二 必填表）

| 项 | 实测 |
|---|---|
| 生产库 stock_daily 11-20 | 5216 行完整 OHLCV，MAX=11-20，close 全非空 |
| adj_factor 非空 MAX | 回填前=2026-11-06（11-09~11-20 十天全空、11-05/06 各 15 只空） |
| B 侧 post_close_daily_factors | 回填前 MAX=11-19（2728 行），11-20=0 行 |
| 76 除权事件 | stock_xdxr_event ex_date∈[11-09,11-20] 共 76 条，**字段完整无缺失**（R1 前置满足，可执行）；分布 11-09:5/11-10:13/11-11:8/11-12:6/11-13:8/11-16:3/11-17:10/11-18:6/11-19:5/11-20:12 |
| 源 | P0 本地 gbbq（`data/tdx_parsed/A4_gbbq/gbbq.csv`，除权发生标记）+ stock_xdxr_event（逐股比率数值，东财登记每10股÷10），两源交叉 |

---

## 一、块 A（生产库写库）：adj_factor 回填 11-09~11-20（接续式累乘）

**口径**（规范 v1.0 §三.2）：后复权累乘；基线=11-06 adj_factor（5203 票非空）；76 除权事件按 `ref=(P_prev − D + 配股价×配股率)/(1 + 送股率 + 转增率 + 配股率)`、`m = P_prev / ref` 重算跳变（**本库无配股事件→配股项=0**，已实测）；P_prev=除权日前一交易日本地 stock_daily.close；D/送/转 取自 stock_xdxr_event「每10股」字段 ÷10（R4 单点，集中在 `scripts/dsde125_backfill.py` 转换）；非事件日 m=1.0 零跳变；**严禁把 11-06 因子整体平移、严禁造数（R1）**。

**写库六步留痕**（承 DS-DE-117/124 纪律）：
1. 备份整库 `data/dsde125/backup_dsde125_20261122_002107.db`（3816.1 MB，shutil.copy2，可回滚）
2. 干跑副本 `dryrun_copy.db` + `blockA_dryrun.json`：n_updates=52030、76 事件 ok=74 + out_of_range=2（北交所 bj.920201/920176 库内零日线、不在回填范围）、0 字段缺失、0 前收盘缺失
3. 主库执行 `blockA_apply.json`：executemany UPDATE，52030 行；回填后逐日非空 11-09=5203 → 11-20=5197
4. 前后指纹 `blockA_fp_before/after.json`：区间行数 52171→52171 恒定、全库 14248799→14248799 恒定、表指纹 `99f507ef…`→`252f1bf3…`（仅 adj_factor 列变）
5. 全表 diff `blockA_table_diff.json`：adj_factor 变化 51993 行、**其余列（OHLCV 等）变化 0 行**（PASS）
6. 自证 `blockA_audit.json`

**验收（`blockA_j1j2.json`，J1/J2 内存计算）**：
- **J1（逐事件乘数残差 ≤0.15%）**：74 事件全 PASS、**最差残差 0.0000%**（回填即用该公式，自洽精确）、0 fail、0 no_preclose、0 factor_missing
- **J2（票内归一化序列偏差 ≤0.20%）**：非事件日零跳变违规 **0**，PASS
- 回填后 11-09~11-20 非空率 ≈99.6%（11-20=5197/5216）

**逐票例外（如实标注，不造数）**：
- **19 票 11-06 基线 adj_factor 缺失**（sh.600082/600094/600513/600596/600758/601399/601975/688827、sz.000001/000488/000831/000921/002129/002181/002623/300150/300477/301192/301321）：其中老票属历史 R1 缺口（归 SL-DE-120/DS-DE-108）、sh.688827/sz.301192/301321 等新股历史段缺失——本单**逐票标注例外，该票 11-09~11-20 留 NULL，不自行补造基线**（R1）。
- **2 事件 EX_OUT_OF_RANGE**：北交所 bj.920201/920176 库内零 stock_daily 行、gbbq 亦无其除权标记，不在本单回填范围（不阻断、不造数）。

---

## 二、块 B（实时库写库）：B 侧因子表补 11-20

- 用 `scripts/dsde115_post_close_factors.py --date 2026-11-20`（DS-DE-124 新 schema 10 列已生效，小样 `--limit 5` 先行验证无 no such column）生成 11-20 因子行，写入 `data/store_sys_realtime.db.post_close_daily_factors`。
- 结果（`blockB_audit.json`）：**11-20=2728 行（对标 11-19 的 2728 行口径一致）**、3 票当日无 stock_daily 行 skip、0 error；`factor_json` 全非空（每票 23 因子）、`caliber_version=1` 全、`price_caliber=raw`、`factor_source=post_close_pipeline_raw`（新列名）。
- 备份 `data/dsde125/backup_dsde125_rt_20261122_002957.db`（5.7 MB，可回滚）。
- **三表最新日对齐到 11-20**：stock_daily MAX=11-20 / adj_factor 非空 MAX=11-20（块 A 回填后）/ B 侧因子 MAX=11-20（块 B 补后）。

---

## 三、块 C（机制）：防复发自检脚本 + 计划任务

- 写 `scripts/dsde125_integrity_guard.py`：每日盘后检查三件事——①stock_daily MAX 日 vs adj_factor 非空 MAX 日是否一致 ②B 侧因子表 MAX 日是否 == stock_daily MAX 日 ③最新交易日 adj_factor 非空率 ≥99%。任一不满足即告警。
- **告警落点遵守 B62-02**：只写 `data/dsde125/guard_log/guard_<日>.json` + `latest.json`（agent 侧），**不上任何用户页面**；退出码 0=正常 / 1=告警（计划任务记录用，不弹窗）。
- **验收（非恒真自证）**：正常场景 `status=OK`（A/B 对齐=True、非空率 0.9964≥0.99、退出码 0）；`--simulate-lag` 模拟「B 侧因子表落后一天」必报 `b_side_aligned=False ALERT`（退出码 1）——证明脚本不是恒真/硬编码，真能暴露下游工序断链。
- **计划任务** `FusionTrader-PostCloseIntegrityGuard` 已注册（State=Ready）：每日 21:00（晚于当日导入），项目解释器全路径 `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe` + `dsde125_integrity_guard.py --quiet`，工作目录=项目根；手动触发 LastTaskResult=267009（成功）、guard_log status=OK。
- **治本意义**：清单入库-2/3/8 因 `WHERE adj_factor IS NOT NULL` 在全空段退化为「空集通过」，本哨兵以「三表对齐 + 非空率≥99%」主动暴露，不再依赖人记得补。

---

## 四、块 D（不做·留后续）

本单**不跑 de038 真实补跑**、不改 11-20 旧报告原文（R7）。块 A/B 交付后由 PM 派 R11 独立复核，再按链推进 de038 补跑 → QA R11 → DS-DE-108 结案。

---

## 五、验收自查

- [x] 块 A：76 除权事件按 ref 公式重算跳变（未平移 11-06 前值），六步留痕完整，J1 最差 0.0000%≤0.15%、J2 零跳变违规 0
- [x] 块 A：回填后 11-09~11-20 非空率 ≈99.6%，19 票基线缺失 + 2 北交所 out-of-range 逐票标注例外（不造数）
- [x] 块 A 单测：`dsde125_j1j2_check.py --unit` 5/5 PASS（纯现金/送股+现金乘数、非事件零跳变、累乘自洽、残差阈值判定）
- [x] 块 B：11-20 因子 2728 行（对标 11-19 口径）、factor_json 非空、新 schema 10 列、三表对齐到 11-20
- [x] 块 C：脚本 + 计划任务（每日 21:00）落地，模拟落后场景正确报不一致（非恒真），告警仅落 agent 侧
- [x] 零越权：写库仅生产库 stock_daily.adj_factor（11-09~11-20）+ 实时库 post_close_daily_factors（11-20）两表两区间，其余表/日期未动

**禁写「双源交叉验证通过」（PM-088）**：本单为 P0 gbbq 除权发生标记 + stock_xdxr_event 逐股比率的**单网络源累乘回填 + 同公式自洽验收（J1/J2）**，非双网络源全量互验；gbbq 与 stock_xdxr_event 仅作除权发生交叉（同向印证），不构成双源互验结论。

---

## 六、边界

R7 只增不改（未改规范/清单/11-20 旧报告/裁定/复核报告原文）；未造数（R1，76 事件字段完整故可执行、缺字段/前收盘即停手报 PM，19 基线缺失票留 NULL 不补）；未判 gate（0/23）；未触 OOS；未起子代理；未创建复核报告（R11，块 D de038 补跑交 R11）；未改索引主表（DE 段自取 DE-151）。**本单完成 ≠ de038 出实测 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**——回填到位只把断掉的链接上，下游对账需另立 R11。

**依据**：`派单-DS-DE-125`；`规范-数据口径对齐规范-v1.0-架构.md` §三.2/§四.1（ref 公式/J1/J2/源优先级 P0=gbbq）；`清单-口径一致性校验清单-架构.md` 入库-2/3/8；台账 PM-427；`scripts/{dsde125_backfill.py, dsde125_j1j2_check.py, dsde125_integrity_guard.py}`；`data/dsde125/`（backup×2、blockA_dryrun/apply/audit/fp_before/fp_after/fp_diff/table_diff/j1j2、blockB_audit、blockC_audit、guard_log/）；`data/tdx_parsed/A4_gbbq/gbbq.csv`；`01-红线与约束.md` R1/R5/R7/R11；PM-088；B62-02。

*数据工程独立交付 · 2026-11-22 · DS-DE-125 · DE-151 · 待 PM 粗评*
