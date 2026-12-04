# 交付：DS-DE-256 · A 批（stock_xdxr_event 增量回补收口）

- 交付时间锚点：epoch 1796190268（2026-12-02 13:44）
- 台账回合：DE-262 ｜ 取证目录：`data/dsde256/`
- 依据：派单 §一~§三 + §五续令① R-7/R-8/R-9/R-10

## §一 本批完成项（对照续令①）

### R-7 端点实证 ✅

原登记「源不可达」**不成立**，实测可达（错误原文无，因调用成功）：

```
命令：.venv/bin/python3 -c "import akshare as ak; df=ak.stock_fhps_em(date='20260930'); ..."
结果：调用成功！返回 DataFrame: shape=(281, 18)
      ex_date 范围: 2026-11-03 ~ 2026-12-09
```

证据：`data/dsde256/r7_fhps_em_trial.log`（1,668B）。注：环境为仓库根 `.venv`（Python 3.14 + akshare 1.20.45），系统 python3 无 akshare。

### R-8 增量回补 ✅（实跑写库）

- 脚本：`scripts/dsde256/r8_backfill_xdxr.py`（analyze 两段 → apply）
- 路径：拉取 20260930/20260630 两期共 **1,029 行** → 与库中 51,219 差集 → **新行 83 行** → 副本验证 → 生产库仅 `INSERT`（**未用** de082_ingest L169 的 `to_sql(if_exists="replace")`，未 DELETE/未重建/未 ALTER）
- 前后对照（留痕 `r8_before_after_20261202_132117.json` + `r8_final_verification.json`）：

```
[before] 行数=51219, ex_date 2005-09-09 ~ 2026-11-27
[after ] 行数=51302, ex_date 2005-09-09 ~ 2026-12-10   （+83）
副本验证：83 行增量，总行数 51302（写生产前通过）
guard：dsde125_integrity_guard.py --quiet → EXIT=0
抽样：ex_date>2026-11-27 共 61 行样例在库；(code,ex_date,event_type) 重复组=0
```

- 事件类型分布：20260930 期 68 行 + 20260630 期 15 行，均「分红/送转」类，字段与东财原样对应，**无填充无插值（R1 合规）**。

#### md5 对照的如实申报（取证瑕疵，不掩）

库为 `journal_mode=wal`。apply 时刻脚本内记录「before=after=f292179a…」——该对照**在 WAL 下无效**（83 行落 `-wal`，主文件未动，md5 相同既不证零写也不证写对）。checkpoint 后重取字节级实证：

```
checkpoint 前主文件 md5 = f292179a8810407c29d39fad835f00f8（12-01 23:36 旧态）
PRAGMA wal_checkpoint(TRUNCATE) → (0,0,0) 成功，wal size=0
checkpoint 后主文件 md5 = 2f11331e5b41289d17b2afb184d35b21
```

主文件 md5 变化 + 行数 51219→51302 + guard exit 0 三重印证写入生效。此瑕疵如实入交付（不采信原脚本自证 md5 对照）。

#### 非目标表差异归因（逐表 COUNT 对照，`r8_final_verification.json`）

对照发现 4 张非目标表行数差异，**均非本单写入**（本单脚本 INSERT 语句仅指向 stock_xdxr_event）：

| 表 | 差 | 归因 |
|---|---|---|
| selection_results | +30 | 并行会话（策略线回测族）12-01 后写入，落在主 checkpoint 后随对照带出 |
| signals | +30 | 同上 |
| announcement_raw | 新表 15 行 | 同上（表在写库前备份快照中不存在） |
| sqlite_sequence | +1 | 上述新表连带 |

即：备份文件为 12-01 23:36 主文件快照（copy2 未带 -wal），对照窗口混入并行写入。**本单边界自证 = 脚本代码仅对目标表执行 INSERT**。属 AGENTS.md §八双会话并发情形，如实申报，不揽功不甩锅。

### R-9 登记表勘误 ✅

`data/dsde256/path_registration_errata.md`（1,560B 级）：① fetch→parquet→ingest 双段链补全；② 「源不可达」撤销（附 R-7 实证）；③ de082_ingest L169 replace 陷阱明示 + 本单走增量路径的对比。原件不动（R7 追加）。

### R-10 交付件与 DE-262 ✅

本件即交付件；台账回合 DE-262 随本件同批追加（`grep '^## 回合 DE-262'` 先证 =0 后追加）。**B/C 批未启动**（派单 §二.6：A 批 PM 确认后才发下一批）。

## §二 三个必答声明

- **数据口径声明**：本轮动过数据——stock_xdxr_event 增量 INSERT 83 行（东财 stock_fhps_em 源，as-of=ex_date）。未动清洗/填充逻辑；无前向填充、无插值；`filled` 标记不涉及（事件表无该列）。复权口径未动（禁引入第三套，R11 注记口径遵循）。
- **指标来源声明**：本轮未动任何指标计算，盘后/实时指标零接触（R4/R5 无涉）。
- **未成交/未执行记录**：不涉及回测与信号（本单为数据回补，无交易行为记录项）。

## §三 验收命令原样输出（E1~E4 摘）

```
$ wc -c data/dsde256/*
（全部非零，8 件 + 本 errata；备份 4,057,227,264B / replica 4,057,235,456B / csv 121,255B / 三 log + 三 json + path_registration + errata）

$ .venv/bin/python3 scripts/dsde125_integrity_guard.py --quiet; echo $?
0

$ .venv/bin/python3 -c "...COUNT, MAX(ex_date) FROM stock_xdxr_event..."
(51302, '2026-12-10')
```

## §四 遗留/风险

1. **md5 时点申报**：本次回补后的生产库锚点 md5=`2f11331e…`（checkpoint 后值）；并行会话持续写入会使锚点快速漂移，R11 抽验时应以「目标表 COUNT+MAX+抽样行」为准，md5 仅作时点参考。
2. backup/replica 两文件共约 8.1GB 留在 `data/dsde256/`，待 R11 结案后按 PM 指示清理（`data/` 不入 git，硬规矩 3）。
3. B 批（快照族 8 表）、C 批（东财族 8 表）路径登记表待各批执行时补，A 批登记表已勘误可用。

—— 数据工程 · DS-DE-256 A 批 · 2026-12-02
