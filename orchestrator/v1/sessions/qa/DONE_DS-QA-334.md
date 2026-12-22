---
task_id: DS-QA-334
stage: check
role: qa
status: done
line: DS
index_row: 683
delivered_at: 2026-12-22
verdict: PASS_WITH_CAVEAT
---

# 完成回执：DS-QA-334（check 阶段，角色 qa）—— DS-DEV-353 因子准入账务口径 O1O2 的 R11 独立复核

- **复核对象**：DS-DEV-353（索引 #682，O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）
- **复核单**：`虚拟团队/流转/派单-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-R11独立复核-测试质量.md`
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-测试质量.md`（终值 md5 `ac91a2f3cdbf5531b1ecf5ef99a59cf5` / 19,723B；含 §八 第二独立复核会话补强注记，报告冻结待 PM 结案评审）
- **独立性**：测试/质量独立会话产出，**不采信开发/PM/守门人自述**。工作区已独立证明 = `ed5acf8 + patch`（`git apply --check -R` 通过、`ed5acf8..HEAD` 对 10 文件零提交）。B1–B6 全部独立重跑 / 独立构造探针复现，命令与原始输出随报告。

## 结论：**PASS_WITH_CAVEAT**

- **B1** 空库 `init_schema` 列集 vs 生产库逐列比对：`factor_validation_results` **29=29**、`custom_factor_registry` **4=4** 含 `holding_period`、init×3 幂等 → A1/A2/R5 ✓
- **B2** 自造 4 行共存库测 `validation_reader`：唯一一行 / 前视过滤 / `window_end IS NULL` 不消费 / h5·h20 互斥 / 批处理每因子唯一 / AR-068 排序 → A3/R4/R6 ✓
- **B3** 自造空库测 `engine._factor_library_status`：registry 空+passed=1→pending（R1 反）、有登记→admitted（R1 正）、caveat 含 not calibrated→pending（R2 前置）、040/144 不计入且 passed 保真（R3） → A5/R1/R2/R3 ✓
- **B4** 生产库只读（backup API 合并 WAL）+ 逐行 diff 写库前快照：三行（id 1335/1336/1337，`code='CROSS_SECTION'`）is_latest 1→0、passed 未动 = **DS-DE-299（#688）**所为、非本单；置 1 逻辑与唯一约束未动 → R3/AR-068 Q2 ✓
- **B5** `grep -rn UNIQUE src/` **0 命中**（A7）；工作区 src/tests 足迹恰 10 文件、零越权；生产库 sha/mtime 复核后不变 → A7/零写库/零越权 ✓
- **B6** 同库 baseline vs patched 全量 nodeid 集合差 `patched ⊆ baseline`、**新增失败 = 0**；净修基线失败 5 个（含 test_D1、test_07_read_only）→ §三-C ✓

## Caveat（不影响本单放行，须 PM/架构跟进）

- **C1**：`validation_reader` 已提供且语义正确，但 engine/pipeline/cross_section 三处消费方**尚未接线**（A3 字面达、O-1「统一」未落全）→ 建议另立收口单。
- **C2**：A5「实库 admitted」受生产 caveat `not calibrated` 前置挡（现 pending）；registry 无 `effective` 列，「登记=admitted」为推断语义 → 架构确认语义。
- **C3**：新建库缺生产库既有唯一索引 `ux_fv_factor_hp_source_decision_date`（列对齐、索引未回写）→ 残余 schema 漂移，补索引不触 A7。
- **C4**：取数路径 `as_of` 仅上界过滤（无下界），存在 2010 年 `b3_pointintime` 行仍被作候选。
- **C5**：派单 F1「30 列」实为 **29**、O-3「604 行」实为 **607**，引用数值随生产库移动而变（时效）。

## 边界自证

- 生产库全程只读（只读 URI + backup API，未 checkpoint，`-wal`/`-shm` 17:17 未被触发）；未改任何生产数据。
- 未改索引状态列 / 台账 / 交付件正文 / 粗评正文；未判 gate、未消耗 R3、未碰 `SL-*`、未动 orchestrator 骨架。
- 本回执与 `DONE_DS-DEV-353.md`（stage test，被复核方 R11 落款件）为本会话补齐；此前 `await_done` 的两件回执因 oneshot 被 kill 未生成。

*测试/质量 · DS-QA-334 · R11 独立复核 · 2026-12-22*
