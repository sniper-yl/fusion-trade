# 复核报告：SL-QA-157 · 独立复核 SL-DE-152 ST 历史缺口修补与可交易性重算 · 测试质量

> **单号**：SL-QA-157（#5082，策略线）｜**台账回合**：SL-421（受理）/本回合出报告｜**承接角色**：测试/质量（QA）｜**attempt**：1
> **被复核单**：SL-DE-152（#5079，数据工程，写库修补单，attempt-2）｜**R11**：适用（写库单）
> **派单依据**：`虚拟团队/流转/派单-SL-QA-157-独立复核-SL-DE-152-ST历史缺口修补与可交易性重算-测试质量.md`
> **结论**：**PASS_WITH_CAVEAT**（实体数据八项判据全部独立复现通过；三条低危 caveat 见 §四，不阻断结案）

---

## §〇 独立性声明（含三必答）

本报告由测试/质量会话独立产出。全部判据按派单 §三 在 QA 会话内独立重跑（baostock 现查复测、双库行级对拍、逐行限幅复算、快照完整性、git 一致性、幂等 dry-run），**未采信执行方自述与守门人粗评结论作为定案依据**——执行方声称值仅作对拍目标；复现命令与产物逐件登记于文末 Evidence Matrix（七列，机出）。

- **数据口径声明**：全部库读取为只读（`file:...?mode=ro`，**不带 `immutable=1`**——见 K3：主库处于 WAL 未 checkpoint 态，immutable 读会返回 09:39 检查点旧态）；QA 全程未写生产库、未改现役脚本、未改阈值配置；核对口径锁定 `sz.000078` 2026-05-06~2026-10-30 窗口 + 全库聚合复算 + 写前快照对照。
- **指标来源声明**：本报告所有数字来自本会话机出产物（Evidence Matrix E1–E8 对应文件），非转抄交付件；关键聚合（ST 全库 +121 行 is_st、tag 长度和 +1,210=121×10、tradability 目标段 Σlimit_pct×10⁴=60,500、全表 15,075,959 行）均独立重算并与执行证据吻合。
- **未成交·未执行记录声明**：本单为写库修补单，无模拟成交/下单记录产生。复算 121 行 `tradable_buy/sell` 为 `slde149_tradability.py`（spec `tradability_v1.1`）推导值；QA 曾以「最高/最低价触板」简化假设重推标记，与生成器语义在 46/121 行不一致——判定为 QA 启发式口径差而非数据缺陷（生成器口径经 CSV 30 行随机抽验 0 失配 + 幂等重跑 0 diff 双重证实），未据此改动任何数据、未编造记录。

## §一 被复核件与三源一致

- 索引行：#5079 SL-DE-152=待复核、#5082 SL-QA-157=已派发（`00-任务闭环索引.md:586/589`）；台账 SL-420/SL-421 回合在案；票 `claimed/qa/SL-QA-157.1.md`（attempt=1）。三源一致。
- 取件 MD5 复算（QA 机出，E8）：交付 `caae80052de2074ca83d0dcac72e1097`、patch `5faf57db4637de645e358ead1f2395a5`（29,048 B）、DE-152 派单原件 `73cb30574146b2ef98cdae33ce43c58d`（11,721 B）、粗评（根与 outbox 双副本同稿）`bc13b654d2275f47f32056b18ea38dd1`——与派单 §一 登记值**逐件一致**；交付件 17,032 B / mtime 1798514116 实测相符。

## §二 R11 必核项逐条判定（①–⑧）

| # | 判据 | QA 独立重跑 | 结果 | 判定 |
|---|---|---|---|---|
| ① | 写前快照 | `data/backup_sz_000078_slde152_20261229_092711.db`：9,372,573,696 B、mtime 1798507750（09:27:11）早于首写（etl rowid31 09:29:45）；`PRAGMA quick_check`=ok（QA 跑，827.7 s）；MD5 复算 `3c3e704d135d31968ab1afb26676c942` 与执行日志 `09:35:49 result.snapshot_md5` 一致（E5） | 在位、完整、时序正确 | ✅ |
| ② | 双证复测 | baostock 现查 `sz.000078` 2026-05-06~10-30（E1）：返回 **121 日全部 isST=1**，与修补后库内 diff=0；写前库侧状态经快照行级证实（121 行 `is_st=0/source_tag=baostock`，E4 `st_full_code_523` 逐行 diff=121 且方向全部 0→1）；写前厂商侧 121 行差异仅有执行证据 `verify_sz000078_before.json`（161−40=121 自洽）可考，历史厂商现查不可回放，如实标注；价格行为独立复算：精确 5% 收盘日 **32/121**、\|收盘涨跌\|>5.5% 反证日 **14**（含精确 10% 收盘日），与交付 §2.6/`price_behavior_sz000078.json`（32 + 24 条目去重后 14 日）一致（E3/E4） | 双证成立；14 反证日在案未隐瞞 | ✅ |
| ③ | 修补正确性 | 主库只读（E3/E4）：窗口 `stock_st_history` 121 行 `is_st=1` 全中，`source_tag='baostock_corrected'` 恰 121 行 / 恰 1 码 / 恰窗口内；全库聚合与指纹 after 完全自洽（is_st 和 +121、tag 长度和 +1,210=121×('baostock_corrected'−'baostock')） | 121 行精准命中 | ✅ |
| ④ | 重算正确性 | 窗口 tradability 121 行 `limit_pct` 全 =0.05；**全部 121 行**限幅价用 Decimal ROUND_HALF_UP(prev×1.05/0.95) 逐行复算，失配 **0**（强于派单「抽 ≥5 行」）；`prev_close` 逐行回查 `stock_daily` 收盘链一致；`tradability_before_after.csv`（121 日期×13 字段=1,573 行）与双库对拍 0 失配（30 行随机抽验 + limit_pct 全量比对）；聚合 60,500/21,233/19,215/20,222/1,936/847 与 `fingerprint_after` 逐位一致（E3） | 重算精确 | ✅ |
| ⑤ | 零越界 | 主库 vs 写前快照**行级**对拍（非仅聚合，E4）：sz.000078 窗外 tradability 4,003 行逐字段全同；`sh.600000` 窗口 121 行逐字段全同；st_history 全 523 行差异恰 = 窗口 121 行（即授权 UPDATE 集）；`stock_daily`/`trade_calendar` 全库聚合 before/after/现值三方一致（14,678,643 / 9,040）；`git status`：`slde152_st_gap_fix.py`/`slde149_tradability.py`/`db_snapshot.py` 零改动，patch 提取全文 == HEAD blob（25,619 字符全等），`git diff e3cd5866..HEAD -- 脚本` 空；工作区在改的其余 scripts/ 文件属并行会话与本单无关（E8） | 改动严格限定授权集 | ✅ |
| ⑥ | 幂等重跑 | QA 独立重跑 `fix`（无 `--write` 只读档，E2）：「无双证齐全的目标行，退出（0 行待改）」；etl_run_log rowid 31/32/33 现库均在案（31=ST 修正 121 行、32=首删越界行 09:36:10、33=幂等重跑再删 10:36:28）；`idempotent_rerun.json` 签名口径审查：4,124 行集合与写前一致——QA 未复刻其 sha256 序列化，改用更强的**双库全列行级对拍**直接证实（E4 `tr_outside_sz000078` identical=true）；越界自修事件定性：生成器全历史重算补出 `2026-12-28` 行两次、两次均按「超出授权→删除恢复」处置并逐件登记 etl 日志，**定性为合规自愈**（引注瑕疵见 K1） | 幂等 0 diff 成立 | ✅ |
| ⑦ | 影响面 | `sweep2_cninfo_baostock_before.json`：206 码全比、51 码有差异（1 码=本单 sz.000078 + 50 码近月滞后），交付表述 206/51/50 与实测一致；抽 3 码（sh.600179/600198/600299）：差异日全部 ≥2026-11-02（方向 db=1/vendor=0 近月滞后），主库中三码 `baostock_corrected` 等修正标记 **0 行**——未被本单触碰；sweep1 候选 8 码同样零触碰（E3 corrected_global=121 行/1 码） | 波及面收敛，遗留已列 | ✅ |
| ⑧ | 取证链 | evidence 15 件 MD5/mtime/size 逐件复算（E6），mtime 均早于交付定稿 1798514116；`fingerprint_check.py dump --tid SL-DE-152` 重跑（E7），当前实物指纹与派单登记全对；DONE 回执 front-matter `stage=check, status=done` 合规；纲领指纹与 VERSION.md 一致 | 链完整（dump 时序瑕疵见 K2） | ✅ |

**「baostock 权威」裁定合理性**（②之问）：**成立**。ST 属交易所公告属性，业界以公告/厂商时点为权威，价格行为只能佐证不能反证；反证 14 日已逐日在案；若改以价格行为反推 ST 属引入第三套判据（违背单源口径），且同库 `cninfo_period_derived` 段先例（同码 11 月同为 is_st=1+存在 >5% 波动）保持一致。残余风险（厂商追认生效日与 7 月实际 10% 波动日的张力）交付件已如实上交遗留清单（§八 R-1/R-2 类），属后续单范畴，不构成本单缺陷。

## §三 红线与约束核对

R1 无造数（修补全为厂商值替换+同库日线推导，源文件未动）✅｜R2 滑点不适用 ✅｜R3 不消耗 OOS（无回测）✅｜R4 无双管线（复用 `slde149` 生成器）✅｜R5 不适用（非执行通道）✅｜R6 不适用（无预注册对象；只读排查零消耗）✅｜R7 未提交=未交付：交付/patch/粗评/证据已入主仓流转根（commit `972eaf57`/`e3cd5866` 在案）✅｜R8 不适用 ✅｜R9 不适用（无 IS 分解）✅｜R10 不适用（无模拟盘操作）✅｜R11 本报告由 QA 独立产出、未越权代写 ✅（本单适用）｜R11.1 索引行交付/复核同步：#5079 待复核 ↔ #5082 已派发成对在案 ✅｜R12 单号 SL- 前缀合规（SL-DE/SL-QA 段，无 DS 前缀混用）✅。
C1–C5/C7/C8 不适用（无前端/存储引擎/指标层/执行通道改动）；C6 不适用（非策略迭代）；本单写库前快照/只读 URI 纪律符合 C2 存储口径。

## §四 Caveats（3 条，均不阻断）

- **K1（交付正文引注错位）**：交付 §3.3 把「首删越界行」事件引注为 `etl_run_log rowid=33`，实测首删是 **rowid=32**（09:36:10）；rowid=33 是 §3.4 幂等重跑的第二次删除（10:36:28）。两事件均真实在案、证据文件 `etl_run_log_entry.json` 完整含 31/32/33，属行文引注 off-by-one，无事实捏造。建议结案时一句话订正。
- **K2（取证时序）**：`evidence/fingerprint_dump.txt` 生成于 11:12:43、早于交付定稿 11:15:16，登记的交付指纹为定稿前旧版（15,886 B/`6dff15a5…`）。不构成失配——派单/本报告登记与复算均为定稿值（17,032 B/`caae8005…`），且本报告 E7 已机出最新 dump 覆盖该时点。
- **K3（运维风险·非本单缺陷）**：复核时发现主库 `-wal` 76,294,192 B（10:36:28 后未 checkpoint），主文件 mtime 停在 09:39:20。**按纲领通用 URI `mode=ro&immutable=1` 读取主库将看到 09:39 旧态**（含已被删除的瞬态行 `sz.000078@2026-12-28`、且无 rowid=33 记录）——QA 本次首轮核查即被此误导，改用 `mode=ro`（不带 immutable）后与交付完全吻合。`slde152_st_gap_fix.py` 自身已刻意规避 immutable（其 connect_ro 注释即记载同一踩坑）。建议守门人/PM：① 择静止窗口安排安全 checkpoint；② 评估在纲领中把「WAL 态主库禁用 immutable=1」写成硬条款。本条属环境/规范层，不影响本单交付判定。

## §五 结论

**PASS_WITH_CAVEAT**——八项 R11 判据全部经 QA 独立重跑复现：修补恰命中授权 121 行、重算逐行精确、零越界经双库行级证实、幂等成立、越界自修合规、取证链 MD5 逐件吻合、快照完整在位。K1/K2 为文档级小疵（建议随结案一句话订正），K3 为环境级运维风险（建议守门人另行处置），均不构成数据缺陷，**建议放行结案**；写库类结论（SL-DE-149 下游 tradability 依赖）可据本报告解除「未独立复核」挂账。

## §六 取件指纹（QA 机出 `fingerprint_check.py dump --tid SL-DE-152`，全文同 `evidence/fingerprint_dump_qa157.txt`）

```
| 件 | size(B) | mtime | MD5 |
| outbox/SL-DE-152.2/DONE_SL-DE-152.md | 251 | 1798514159 | 5d25473792a19f225f1ffd1643fb1558 |
| outbox/SL-DE-152.2/patch-SL-DE-152-scripts.patch | 29048 | 1798507966 | 5faf57db4637de645e358ead1f2395a5 |
| outbox/SL-DE-152.2/粗评-…数据工程.md | 4555 | 1798518612 | bc13b654d2275f47f32056b18ea38dd1 |
| outbox/SL-DE-152.2/交付-…数据工程.md | 17032 | 1798514116 | caae80052de2074ca83d0dcac72e1097 |
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | scripts/slde152_st_gap_fix.py verify（只读，baostock 现查 121 日） | 121 日 isST=1、与库内 diff=0 | outbox/SL-QA-157.1/evidence/verify_baostock_recheck_qa157.json | 1798519968 | 15037 | a88c7fb018533459a5c6270fba97c73f |
| E2 | scripts/slde152_st_gap_fix.py fix（无 --write 幂等 dry-run） | 「无双证齐全的目标行，0 行待改」exit 0 | outbox/SL-QA-157.1/evidence/fix_dryrun_idempotent_qa157.log | 1798519968 | 114 | 465cc4afc795592b2dc67d92e167471b |
| E3 | qa_verify2.py（main+snapshot 全库聚合只读复算 + 121 行复算 + csv 30 抽验） | 聚合与证据自洽（Δ121/Δ1210/60500/15075959）；csv 0 失配 | outbox/SL-QA-157.1/evidence/fingerprint_recheck_qa157.json | 1798519968 | 4148 | 4d582a297b532ccbe0737b5ee3fcc760 |
| E4 | qa_final_bundle.py（WAL 感知双库行级对拍/Decimal 复算/etl/sweep2 抽样） | 窗外 4003 行全同、sh.600000 121 行全同、st 差异恰 121、Decimal 复算 0 失配、etl 31/32/33 在案 | outbox/SL-QA-157.1/evidence/rowlevel_wal_qa157.json | 1798519968 | 2323 | 141feff3f60a28f559bf58b5b397db64 |
| E5 | PRAGMA quick_check（快照 ro）+ md5sum（快照 9.3GB） | quick_check ok（827.7s）；MD5=3c3e704d… 与日志自述一致 | outbox/SL-QA-157.1/evidence/snapshot_quickcheck_qa157.txt | 1798519968 | 167 | ffe3a427b792630972b436b4cfb66ab4 |
| E6 | md5sum+stat ×15（被复核单 evidence 全件） | 15 件逐件复算在案，mtime 均早于定稿 | outbox/SL-QA-157.1/evidence/evidence15_md5_stat_qa157.txt | 1798519968 | 1764 | 698a90860bcea4c317b86d5a070dac7a |
| E7 | scripts/fingerprint_check.py dump --tid SL-DE-152 | 4 件实物指纹与派单登记全对 | outbox/SL-QA-157.1/evidence/fingerprint_dump_qa157.txt | 1798519981 | 753 | d75f9ad63e2ae095338f5605795f2aba |
| E8 | QA 取件一致性脚本（登记 MD5 复算/patch==HEAD/git status/快照 stat/WAL 现场） | 全部一致；WAL 76MB 未 checkpoint 实录 | outbox/SL-QA-157.1/evidence/bundle_summary_qa157.txt | 1798520023 | 1958 | 3dd890c54997440f87c487fb57e79241 |

*测试/质量（QA）· SL-QA-157 · 2026-12-29*
