# 派单 · DS-DEV-017 · AR-068 落地：decision_date 字段实装 + 引擎取数排序修正 → 开发

**派单方**：项目经理（PM）
**承接**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非子代理）
**派单时间**：2026-11-25 11:0x
**性质**：新派开发实装单（AR-068 / DS-AR-064 裁定 Q1+Q2 落地）
**裁定依据**：`流转/裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（**AR-068**，2026-11-25）

---

## 一、背景（一句话）

滚动重算管道（DE-159）落地暴露两缺口，架构已裁定（AR-068）：①`factor_validation_results` 缺「决策日」字段致滚动行无法绑定调仓日；②引擎取数按「最新 ts」会静默用滚动行覆盖静态 gate1 权威。本单实装 Q1（加 decision_date）+ Q2（引擎排序修正）。

## 二、任务项

**R-1 加列 `decision_date TEXT`**（Q1-A）：走 DS-DE-008 六步 + AR-063 新判据；脚本 `scripts/dsdev017/`、取证 `data/dsdev017/`。
**R-2 建 UNIQUE 部分索引**：`UNIQUE(factor, holding_period, source, decision_date) WHERE window_end IS NOT NULL`（SQLite 部分索引；静态行 decision_date=NULL 不受约束）。随 R-1 同批六步。
**R-3 存量 12 行回填 decision_date**：滚动行按 `monotonicity` JSON 的 `"D"` 字段回填（D∈{09-30,10-30,11-20}）；静态行（id1335/1336/1337）decision_date=NULL（AR-068 §Q3 建议 NULL 不破坏 R7）。回填走公式/既有字段提取，**禁手填、禁造数**。
**R-4 引擎排序修正**（Q2）：`src/selection/weight_adaptive.py::load_icir_from_validation` 的 `ORDER BY factor, ts`（现 L186/L192）改为：
```sql
ORDER BY factor, window_end DESC,
         CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC
```
语义：先 window_end 最大（信息最闭合），同 window_end 静态(post_close)优先于滚动，最后 ts 最新。**不改 is_latest 写入逻辑、不删旧 ts 分支**（ts 仅排序保留）。
**R-5 日志标注 source**：引擎取数结果日志记录「来源=静态/滚动行」，供裁定生效至实装完成前的事后审计（AR-068 §临时口径加严标注）。
**R-6 单测**：覆盖①decision_date 回填正确（滚动按 D、静态 NULL）②UNIQUE 约束防重（同 (factor,hp,source,decision_date) 二次 INSERT 被拒）③引擎新排序（as_of≥11-04 取静态优先、gate1 权威不被滚动覆盖；as_of=10-30 行为不变）。单测隔离 slim。

## 三、硬边界

不回填 ts（AR-064）、不造数（decision_date 由 monotonicity.D 提取或静态 NULL，禁手填）、不删任何行（删重复归 DS-DE-160 清理单）、不改指标定义、不判 gate/admission/OOS、双口径禁混合（SL-AR-009）、单测隔离 slim、不装包/不常驻/不起子代理。

## 四、验收

- `decision_date` 列在位（六步/fp_diff target 仅 fv/unexpected=[]）、UNIQUE 部分索引在位；
- 存量 12 行 decision_date 正确（滚动=D、静态=NULL）、ts 未动（MIN(ts)=2026-11-02T11:17:09）；
- 引擎 ORDER BY 已改、gate1 权威不被滚动静默覆盖、source 日志标注在位；
- 单测全过、脚本可复跑。**交付后粗评 + 必派 R11。**

## 五、关联

前置裁定 AR-068；后续 DS-DE-160 清理单（删真重复 2 行，**须待本单 R-1 加列完成后执行**）；B3（DS-AR-064 Q4 已预留 source='b3_pointintime' 隔离）。
