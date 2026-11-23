# 派单 · DS-QA-056 · 独立复核 DS-DE-125（复权因子回填 11-09~11-20 + B 侧因子重算 11-20 + 防复发自检）· 测试/质量

> **单号**：DS-QA-056（PM 统一分配；QA 段前最大 055→056、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DE-125 涉及**生产库写库 + 实时库写库 + 新增脚本 + 改脚本**，按 R11 铁律必须真独立会话复核，PM 粗评不替代
> **派发时点**：2026-11-22 08:4x
> **前置核查**：`pre_dispatch_check.sh DS-QA-056` EXIT=0（编号 grep=0、索引未占用，人工确认三源一致）
> **复核对象**：DS-DE-125（交付件 `交付-DS-DE-125-复权因子回填与B侧因子重算及防复发自检-数据工程.md`，台账 DE-151，交付 mtime 2026-11-22 00:53:39）

---

## 〇、一句话说清要干什么

数据工程按派单 DS-DE-125：块 A 回填 adj_factor 十天（76 除权事件按公式重算、六步留痕、J1/J2 PASS）、块 B 按新 schema 补 11-20 因子行、块 C 落地防复发守卫脚本+计划任务（模拟验证非恒真）。你要独立核实这些**写库真的落地、判定口径没放宽、守卫脚本真能暴露断链、单测全过**，并给三档总评。

---

## 一、前置状态核实表（派单模板强制）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-125 WHITELIST_RULES.md` | 否（非白名单任务） | PM / 11-22 08:4x |
| 读索引实行 | `grep -n "DS-DE-125" 00-任务闭环索引.md` | #329 粗评采信待 R11 | PM / 11-22 08:4x |
| 读台账最新回合 | `grep -A 20 "DE-151" 05-台账.md` | DE-151 交付到账 | PM / 11-22 08:4x |
| 读交付件 mtime | `stat 交付-DS-DE-125*.md` | 2026-11-22 00:53:39 | PM / 11-22 08:4x |
| 三源一致性 | 索引=台账=交付件 | ✅ 一致（均"粗评采信待R11"） | PM / 11-22 08:4x |

---

## 二、复核范围与关注点（逐项定级：达标 / 有缺口 / 造假）

### C-1（核心）块 A adj_factor 回填真落地、六步留痕完整、零造数

- 生产库 `data/fusiontrader.db` 的 `stock_daily.adj_factor`：11-09~11-20 十天，52030 行更新；**76 除权事件按公式重算**（`ref=(P_prev − D + 配股价×配股率)/(1 + 送股率 + 转增率 + 配股率)`、`m=P_prev/ref`，P_prev=除权日前一交易日本地 close、D/送/转 取自 stock_xdxr_event「每10股」字段 ÷10）、**严禁把 11-06 因子整体平移**；非事件日 m=1.0 零跳变。
- **六步留痕完整**：①备份 `data/dsde125/backup_dsde125_20261122_002107.db`（全库可回滚）；②副本干跑 `blockA_dryrun.json`（n_updates=52030、74 事件 ok + 2 out_of_range）；③主库执行 `blockA_apply.json`；④前后指纹 `blockA_fp_before/after.json`（区间行数 52171 恒定、全库 14248799 行恒定、表指纹 `99f507ef…`→`252f1bf3…`仅 adj_factor 列变）；⑤全表 diff `blockA_table_diff.json`（adj_factor 变化 51993 行，**其余列 0 行**）；⑥自证 `blockA_audit.json`、`blockA_j1j2.json`。
- **验收**：J1 逐事件乘数残差 ≤0.15%（最差 0.0000% PASS）；J2 票内归一化序列偏差 ≤0.20%（非事件日零跳变违规 0）；回填后 11-09~11-20 非空率 ≈99.6%（11-20=5197/5216），**19 票 11-06 基线缺失 + 2 北交所 out-of-range 逐票标注例外（不造数，R1）**。
- **单测**：`scripts/dsde125_j1j2_check.py --unit` 5/5 PASS（纯现金/送股+现金乘数、非事件零跳变、累乘自洽、残差阈值判定）。
- **R1 禁造假**：76 事件字段完整无缺失（R1 前置满足），19 票 11-06 基线缺失留 NULL、2 事件 EX_OUT_OF_RANGE 不在回填范围，**逐票标注例外不自行补造**。

### C-2（核心）块 B 实时库按新 schema 补 11-20 因子行、三表对齐

- 用 `scripts/dsde115_post_close_factors.py --date 2026-11-20`（DS-DE-124 新 schema 10 列已生效）生成 11-20 因子行，**按新 schema 写入**：`code/trade_date/factor_json/price_caliber/factor_source/hist_rows/as_of/ingested_at/audit_note/caliber_version`（10 列，`price_caliber='raw'`、`caliber_version=1`、`factor_source=post_close_pipeline_raw`）。
- **验收**：11-20=2728 行（对标 11-19 2728 行口径一致）、3 票当日无 stock_daily 行 skip、0 error；`factor_json` 全非空（每票 23 因子）、三表最新日对齐到 11-20（stock_daily MAX=11-20 / adj_factor 非空 MAX=11-20 / B 侧因子 MAX=11-20）。
- 备份 `data/dsde125/backup_dsde125_rt_20261122_002957.db`（实时库可回滚）。

### C-3（核心）块 C 防复发守卫脚本 + 计划任务真落地、非恒真

- `scripts/dsde125_integrity_guard.py`：每日盘后检查三件事——①stock_daily MAX 日 vs adj_factor 非空 MAX 日是否一致 ②B 侧因子表 MAX 日是否 == stock_daily MAX 日 ③最新交易日 adj_factor 非空率 ≥99%。任一不满足即告警。
- **告警落点遵守 B62-02**：只写 `data/dsde125/guard_log/guard_<日>.json` + `latest.json`（agent 侧），**不上任何用户页面**；退出码 0=正常 / 1=告警。
- **验收（非恒真自证）**：正常场景 `status=OK`（A/B 对齐=True、非空率 0.9964≥0.99、退出码 0）；`--simulate-lag` 模拟「B 侧因子表落后一天」必报 `b_side_aligned=False ALERT`（退出码 1）——**证明脚本不是恒真/硬编码，真能暴露下游工序断链**。
- **计划任务** `FusionTrader-PostCloseIntegrityGuard` 已注册（State=Ready）：每日 21:00（晚于当日导入），项目解释器全路径 `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe` + `dsde125_integrity_guard.py --quiet`，工作目录=项目根；手动触发 LastTaskResult=267009（成功）、guard_log status=OK。

### C-4 单测 5/5 与数据路径跑通

- `dsde125_j1j2_check.py --unit` 5/5 PASS（纯现金/送股+现金乘数、非事件零跳变、累乘自洽、残差阈值判定）。
- 干跑 `blockA_dryrun.json` 与实跑 `blockA_apply.json` 对齐。

### C-5 DE-125 边界声明核对

- 块 D de038 真补跑不做、不改 11-20 旧报告原文（R7）。
- 禁写「双源交叉验证通过」（PM-088）：本单为 P0 gbbq + stock_xdxr_event 单网络源累乘回填 + 同公式自洽验收（J1/J2），非双网络源全量互验。
- 零越权：写库仅生产库 stock_daily.adj_factor（11-09~11-20）+ 实时库 post_close_daily_factors（11-20）两表两区间，其余表/日期未动。

### C-6 硬边界 + R11 三机械校验

- 未改规范/清单/11-20 旧报告/裁定/复核报告原文（R7）。
- 未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未改索引主表（QA 段回合自取）。
- **三机械校验**：①mtime 正序（派单 < 脚本 < 单测 < 交付 < QA 派单 < 报告）；②首屏署名测试/质量真独立会话；③证据 `data/dsde125/` 可复跑。
- **复跑纪律**：若复核脚本会重写证据 JSON，先 `cp -p` 备份原件、复跑另存 `*.pm4xx-rerun.json`、恢复原件 md5/mtime（R7）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa056/` 取证，**不改任何原文**（交付件/脚本/裁定/报告/规范/清单）、**不写任何库**（生产库与实时库全程 `mode=ro`）、不跑 de038 真实补跑、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）。
- **复核放行 ≠ 数据实质达标 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物与落点

- `虚拟团队/流转/复核报告-DS-QA-056-独立复核-DS-DE-125复权因子回填与B侧因子重算及防复发自检-测试质量.md`：首屏三档总评（达标档 / 有缺口档 / 造假档），C-1~C-6 逐项定级 + 证据引用。
- `data/dsqa056/`：复跑取证（表结构快照、md5、单测结果、mtime 清单等）。
- 台账 QA 段回合号自取、落盘前 `grep '^## 回合 QA-'` 自检、不改索引主表（变更记录可追加）。

---

## 五、依据链

用户 11-22 08:4x「DS-DE-125/126 交付完成，请确认结果、推进后续流程」；派单 DS-DE-125；交付 DS-DE-125（DE-151）；台账 PM-432、AR-058；`规范-数据口径对齐规范-v1.0-架构.md` §三.2/§四.1；`清单-口径一致性校验清单-架构.md` 入库-2/3/8/9；`scripts/{dsde125_backfill.py, dsde125_j1j2_check.py, dsde125_integrity_guard.py, dsde115_post_close_factors.py}`；`data/dsde125/`（backup×2、blockA_*、blockB_*、blockC_*、guard_log/）；`data/tdx_parsed/A4_gbbq/gbbq.csv`；`01-红线与约束.md` R1/R5/R7/R11；PM-088 双源口径；B62-02（告警不上用户页面）。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记。