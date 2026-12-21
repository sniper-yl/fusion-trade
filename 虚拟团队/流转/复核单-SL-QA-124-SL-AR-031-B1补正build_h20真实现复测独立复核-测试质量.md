# 复核单 · SL-QA-124 · SL-AR-031 B-1 补正（build_h20 真实现）复测 · 独立复核

【复核单】
派单方：策略线守门人（R11 SL-QA-123 FAIL → gate 复裁 SL-320 退回 → 补完亲核 SL-325 PASS）
复核方：测试/质量（独立会话，不采信守门人粗评与架构自检）
复核对象：SL-AR-031（索引 #5021）补完交付件 `虚拟团队/流转/交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md` + 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py`（834 行 / sha `3807664b206cc1422a3f227a17351b0426d7cc44b347e557479496964290362a` / mtime 15:05:45）+ 取证 `data/slar031/` + 库内只读实测
对应 R11 前案：复核单-SL-QA-123（FAIL：B-1 build_h20 无条件零计算桩 + D-1/D-2 登记）→ 架构 AR-081 补记三项补完 → 守门人 SL-325 亲核 PASS
编号自证：SL-QA 段前最大 SL-QA-123（2026-12-18），本单取 **SL-QA-124**；复核单不另占策略线索引号（只记台账 + 流水，主单 #5021 待复核）。

## 要求

1. **独立性**：报告须由测试/质量独立会话产出，首屏注明「产出会话：测试/质量」；所有结论自跑脚本或自写探针得到，不采信架构 AR-081 补记与交付件自述（仅作对照）。
2. **时序**：报告 mtime 须晚于本复核单（R11.1）。
3. **自落 DONE**：复核完成后由执行方会话自己落盘 `sessions/qa/DONE_SL-QA-124.md`（front-matter 必含 `task_id` / `role: qa`）。
4. **取证**：独立复跑取证放 `data/dsqa124/`（不覆盖 `data/dsqa123/` 与架构取证 `data/slar031/`）。
5. **报告**：`虚拟团队/流转/复核报告-SL-QA-124-SL-AR-031-B1补正build_h20真实现复测独立复核-测试质量.md`，三层结论（事实独立实测 / 判断 / 建议），逐条对应下述 6 项重点核，明确「红线 n / 约束 n」；登记项（不阻断 gate 的观察）单列。

## 重点核（6 项）

1. **B-1 补正真实性（核心）**：`build_h20(df, targets, run_nature)` OFFICIAL 分支是否**真实现**——逐期按 `targets[reb]["h20"]["status"]=="mature"` 判定，熟则复用 `cross_section_h5`（horizon=20）真实计算 fwd20 IC/rankIC/p 值 + BH-FDR(0.05) + 六门聚合（G1-G5）；不熟则 skip 并标注原因。**反例探针**：构造成熟/不熟期，验证不熟必 skip、熟则真算（不许再无条件桩）。
2. **TRIAL 零桩逐字保留**：TRIAL 分支行为与 R11 前案（SL-QA-123）所测一致——`valid_periods=0 / skipped / fwd20_not_mature / gate_eval_scope=TRIAL_ONLY`；TRIAL 锚点 `oos_scorecard_full_r.json` sha `869f402af02801f199441c41e863e1733c8dc3a9f177ac79b25cb1ff46c537e1` 未被覆盖；`--verify-manifest` rc=0。
3. **锁死判据零改动**：`--print-config-sha` = `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`；LOCKED_CONFIG（期集 2026-10-30/11-13/11-20、因子 gtja191_171@h5 + alpha101_040/gtja191_144@h20、六门、hfq 口径、R3-GUARD）与复核单-SL-QA-123 所测逐字段一致；反例（改判据）仍 exit 3。
4. **fail-closed 不回退**：`--official` 裸跑 / 早日期 / 坏格式 / 缺 confirm 四态 rc=6；`--official --exercise-date 2026-12-18 --confirm-execute` 在当前数据前沿（2026-12-17）下走成熟度自检**拒绝行使**、不写产物、R3 未消耗。
5. **diff 边界**：vs `data/slar031/run_sl_ar006_oos_full_r.py.orig` 基线 +224/−17（净+207），627+207=834；删除行仅 TRIAL 硬编码字面量参数化，无判据逻辑改动；§六「git 零改动」实测（该文件 git 未跟踪属 data/ 红线正常）。
6. **D-1/D-2 补正核**：交付件 :13/:87/:116/:148 数字与磁盘真值一致（834 行 / sha 3807664b）；DONE 回执落点与内容（登记 ar/architect 字段不规范 + sessions/ar/ 缺副本的处置定性）。

## 证据与结论格式

- 报告出具三层结论，逐条对应上述 6 项，明确「红线 n / 约束 n」。
- 与 R11 前案（SL-QA-123）结论对照：前案 FAIL 的 B-1 是否闭环、D-1/D-2 是否补正；不得因前案 FAIL 而预设本棈 FAIL，也不得因粗评 PASS 而减轻实证。

*策略线守门人 · 2026-12-18 · 派 SL-QA-124 · SL-AR-031 B-1 补正复测独立复核*
