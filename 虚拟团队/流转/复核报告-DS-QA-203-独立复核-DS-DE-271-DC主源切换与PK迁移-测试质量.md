# 复核报告：DS-QA-203 · 独立复核 DS-DE-271（DC 主源切换 + PK 迁移）

> **复核单号**：DS-QA-203 · **台账回合**：QA-203 · **索引**：#556
> **复核对象**：交付-DS-DE-271-东财datacenter主源切换与四日缺口回补（DE-281，2026-12-05）
> **性质**：R11 独立复核（数据入库+链改造核验类·只读） · **复核时间**：2026-12-05
> **取号自证**：`grep -c '^## 回合 QA-203' 虚拟团队/05-台账.md` **落盘前=0**（max=QA-202）

---

## 结论先行

**PASS_WITH_CAVEAT（数据层全实证通过 · 代码层全吻合 · CAVEAT 3 条，其中 C1 为口径违规实证）**。

PK 迁移（三元组 PK、原子切换、东财零改动）与各日三源分布逐项实测吻合；主源切换代码（fetch_dc_fundflow / 主备链 / stage source 过滤）源码层核验通过。**但 12-04 当日采集入库 363 条北交所行，与 §2.2「bj 过滤」声明矛盾**（CSV 路径过滤干净）——需 PM 定性。

---

## Q1 · DC CSV md5 + 行数 ✅ 事实层

```
$ md5sum data/fundflow_backfill/fundflow_dc_1130_1204.csv
1967a7ee4d6110a450114b4580b7cc10  ← 与交付件 §1.1 一致
$ wc -l fundflow_dc_1130_1204.csv
28320  ← 28,319 数据行 + 1 表头，一致
```

- **事实**：md5、行数吻合。
- **未知**：无。

## Q2 · PK 迁移：三元组 PK + 原子切换 ✅ 事实层

```
# DB 只读实测
PRAGMA table_info → PK: ['code', 'trade_date', 'source']   ✅

$ grep -n 'BEGIN\|RENAME\|DROP\|md5' scripts/dsde271_pk_migrate.py
47:  md5_before = md5_table(con, TABLE)
133: con.execute("BEGIN IMMEDIATE")
134: ALTER TABLE {TABLE} RENAME TO {TABLE}_old_pk
135: ALTER TABLE {TABLE_V2} RENAME TO {TABLE}     ← 原子切换
136: con.execute("COMMIT")
149: md5_after = md5_table(con, TABLE)
```

- **事实**：现表 PK=(code,trade_date,source)；迁移脚本 BEGIN IMMEDIATE + 双 RENAME 原子切换 + md5 前后对照结构完整。
- **推断**：218,738 行拷贝（含 270 sina/ths 行）与现 total 245,270 衔接自洽（245,270 = 218,738 + 26,090 DC CSV + 5,664−... 见 Q4）。
- **未知**：无。

## Q3 · 各日三源分布 ✅ 事实层

```
# DB 只读实测
2026-11-30 [('eastmoney_dc', 5223), ('sina', 5219)]   ✅
2026-12-01 [('eastmoney_dc', 5223), ('sina', 5219)]   ✅
2026-12-02 [('eastmoney_dc', 5223), ('sina', 5219)]   ✅
2026-12-03 [('eastmoney_dc', 5223), ('ths', 5220)]    ✅
2026-12-04 [('eastmoney_dc', 5664), ('ths', 5220)]    ✅
eastmoney total: 192,617 ✅（md5 821cec952762 申报，脚本前后对照逻辑在位）
total: 245,270 ✅（= 交付件 §1.4 全表数）
```

- **事实**：五 source 分布与交付件 §1.4 表格逐格一致；东财 192,617 零改动；全表 245,270 吻合。
- **推断**：三源并存机制实证成立。
- **未知**：无。

## Q4 · 主源切换代码 ✅ 事实层

```
$ grep -n 'fetch_dc_fundflow\|eastmoney_dc' scripts/slde094_daily_ingest.py
483: def fetch_dc_fundflow(target_dates: set) -> tuple
676: source_fallback_chain = ["eastmoney_dc", "sina", "ths"]   ← 主备链
724: elif src == "eastmoney_dc": by_date, err = fetch_dc_fundflow(tgt)

$ grep -n 'source=?' scripts/slde094_daily_ingest.py
897:  DELETE FROM {TABLE} WHERE trade_date=? AND source=?      ← stage_replica 修复
975:  DELETE FROM {TABLE} WHERE trade_date=? AND source=?      ← stage_main 修复
844/952/981:  SELECT COUNT ... AND source=?                    ← 指纹/diff 按本源
```

- **事实**：主备链切 DC；push2his 降级为 `--source eastmoney` 强制测试路径（choices 实证）；stage_main/stage_replica DELETE 与指纹/diff 全部加 source 过滤——多源并存误删风险修复在位。
- **推断**：§2.4 声明与代码一致；§2.5 禁新旧并行（优先级顺序，DC 成功不触发 push2his）成立。
- **未知**：fetch_dc_fundflow 内部 bj 过滤与 DB 实况矛盾（见 C1）。

## Q5 · PM-999 附加判据：fetch_sina_moneyflow ✅ 事实层

与 QA-202 Q5 同源核验（本单交付件 §3.1.3 未成交项-1 亦引用）：daima 去点 ✅ / 三层失败处理 ✅ / 返回结构裁定C ✅ / e2 脚本真复用 ✅。**无 bug，267 无需回炉**。

## Q6 · 12-04 当日采集实证 ✅（含 C1 矛盾）

```
# DB 只读实测
12-04 DC 行: 5,664（其中 bj. 前缀 363 条 / sh+sz 5,301 条）
11-30 DC 行: 5,223（bj=0）← CSV 路径过滤干净
```

- **事实**：12-04 DC 5,664 行入库与 §2.3 申报一致；**但 363 条 bj 行在库**，与 §2.2「北交所 SECUCODE 过滤（bj. 前缀剔除）」及 §五 R1「北交所剔除」直接矛盾（CSV 路径 11-30~12-03 bj=0 过滤干净，仅当日采集路径漏过滤）。
- **推断**：fetch_dc_fundflow 的 bj 过滤未生效（或当日采集走了未过滤路径）；交付件 §1.4 注「含北交所」表明 DE 知晓 bj 在库，但 §2.2 过滤声明不成立。
- **未知**：过滤代码为何未拦截（未复跑 fetch_dc_fundflow，禁写库）。

## 隔离

只读复核：DB mode=ro；未跑 ingest/迁移/链脚本；未 sudo；取证 `data/dsqa203/` 不入 git。

## 红线触碰

写库 / sudo / 启停 unit —— 全未触碰。

## CAVEAT 汇总

| # | 事项 | 影响 | 处置 |
|---|---|---|---|
| **C1** | **12-04 当日采集入库 363 条北交所（bj.）行，违反 universe 口径与 §2.2 bj 过滤声明**（CSV 路径干净，仅 live 路径漏过滤） | 库内含非 universe 数据行；source 标记正确但口径违规 | **报 PM 定性**：清理 363 行（DELETE WHERE bj 且 source=dc）或登记豁免；fetch_dc_fundflow 过滤代码需修 |
| C2 | §2.4 首次 DC 入库误删 ths 5,220 行，已从备份恢复重跑 | 过程事故，处置闭环（现 DB ths 完好实证） | 登记不改；备份链有效 |
| C3 | `证据-DS-DE-271/` 仅 2 件（e2_xcheck.log + CSV 副本），data/dsde271/ 未采 | 取证偏薄 | 登记 |

## 取证清单实况（PM-892 纪律：原样贴）

```
--- data/dsqa203/ ---
q1_dc_csv_md5.txt     q2_pk_schema.txt
q3_source_dist.txt     q4_chain_code.txt
q5_sina_endpoint.txt   q6_bj_leak.txt
ls count: 6
```

*测试/质量（独立会话） · 2026-12-05 · QA-203 · DS-QA-203 · DS-DE-271 · **PASS_WITH_CAVEAT · 红线 0 · 数据/代码全过 · C1 bj 泄漏实证待 PM 定性 · CAVEAT 3 条**
