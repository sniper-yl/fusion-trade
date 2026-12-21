# 复核单 · SL-QA-125 · SL-AR-031 六门聚合补正复测（第三轮）· 独立复核

【复核单】
派单方：策略线守门人（R11 SL-QA-124 FAIL → 架构 AR-081（续）补完 → 守门人 SL-327 亲核 PASS）
复核方：测试/质量（独立会话，不采信守门人粗评与架构自检）
复核对象：SL-AR-031（索引 #5021）补完交付件 `虚拟团队/流转/交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md`（16:14 版）+ 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py`（834 行 / sha `7219cba885b51551822c372e8a679d17c1732dc8b7c2322dca3706fba1b489d3` / mtime 16:06:33）+ 取证 `data/slar031/` + 库内只读实测
对应 R11 前案：SL-QA-123（FAIL：B-1 零桩）→ SL-QA-124（FAIL：六门聚合引用锁死区不存在键 :503/509/511 + D-2a/D-3）→ 架构 AR-081（续）补完 → 守门人 SL-327 亲核 PASS
编号自证：SL-QA 段前最大 SL-QA-124（2026-12-18），本单取 **SL-QA-125**；复核单不另占策略线索引号（只记台账 + 流水，主单 #5021 待复核）。

## 要求

1. **独立性**：报告须由测试/质量独立会话产出，首屏注明「产出会话：测试/质量」；所有结论自跑脚本或自写探针得到，不采信架构 AR-081（续）补记与守门人 SL-327 粗评（仅作对照）。
2. **时序**：报告 mtime 须晚于本复核单（R11.1）。
3. **自落 DONE**：复核完成后由执行方会话自己落盘 `sessions/qa/DONE_SL-QA-125.md`（front-matter 必含 `task_id` / `role: qa`）。
4. **取证**：独立复跑取证放 `data/dsqa125/`（不覆盖 `data/dsqa123/`、`data/dsqa124/` 与架构取证 `data/slar031/`）。
5. **报告**：`虚拟团队/流转/复核报告-SL-QA-125-SL-AR-031-六门聚合补正复测第三轮独立复核-测试质量.md`，三层结论（事实独立实测 / 判断 / 建议），逐条对应下述 6 项重点核，明确「红线 n / 约束 n」；登记项单列。
6. **前案对照**：SL-QA-124 的阻断项（六门聚合 KeyError）是否真闭环（重跑你自己的探针 E，不得因架构自述或粗评 PASS 减轻实证）；不得因前案 FAIL 预设本槽 FAIL。

## 重点核（6 项）

1. **六门聚合补正真实性（核心）**：全文件无 `G1_abs_rankic_min` / `G3_ic_win_ratio_min` / `G6_rankic_t_min` / `min_gates_pass` 引用；六门聚合只引用锁死区实有键；用真库成熟期构造 E-2 探针，OFFICIAL 聚合完整产出、无 KeyError。
2. **B-1 真实现保持**：`build_h20` OFFICIAL 逐期按 `mature` 判定、熟则真算（cross_section_h5 horizon=20）、不熟 skip；探针构造成熟/不熟混合期验证。
3. **TRIAL 零桩保留**：TRIAL 分支四判据字段与锚点一致；锚点 `869f402af02801f199441c41e863e1733c8dc3a9f177ac79b25cb1ff46c537e1` 未被覆盖；`--verify-manifest` rc=0。
4. **锁死判据零改动 + 反例**：`--print-config-sha` = `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`；canonical 重算 == 常量；篡改任一锁死值后 `run()` 必 rc=3（R3-GUARD）。注意 `--print-config-sha` 不经过 run() 守卫，反例须直调 run() 或 OFFICIAL 全流程。
5. **fail-closed 五态**：`--official` 裸跑 / 早日期 / 坏格式 / 缺 confirm / confirm 五态 rc=6；confirm 态走成熟度自检拒绝行使、不写产物、R3 未消耗。
6. **diff 边界 + D 登记项**：vs .orig 基线 +225/−18（净+207）=834 行，删除行仅 TRIAL 字面量参数化；D-1 交付件数字真值（:87/:116/:174/:175/:184）；D-2a 回执副本（sessions/ar/ 实测空）、D-3 banner=`SL-AR-031`。

*策略线守门人 · 2026-12-18 · 派 SL-QA-125 · SL-AR-031 六门聚合补正复测（第三轮）*
