# 复核单 · SL-QA-123 · SL-AR-031 OOS 正式行使变体（OFFICIAL 模式）准备 · 独立复核

【复核单】
派单方：策略线守门人（受理 + 粗评 PASS，E-1~E-7 亲跑全过，回合 SL-317）
复核方：测试/质量（独立会话，不采信守门人粗评与架构自检）
复核对象：SL-AR-031（索引 #5021）交付件 `虚拟团队/流转/交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md` + 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py` + 取证 `data/slar031/` + 库内只读实测
对应粗评：粗评-SL-AR-031-守门人.md（SL-315 FAIL → SL-316 仍 FAIL → SL-317 PASS）
编号自证：SL-QA 段前最大 SL-QA-122（2026-12-10），本单取 **SL-QA-123**；复核单不另占策略线索引号（只记台账 SL-318 + 流水，主单 #5021 待复核）。

## 要求

1. **独立性**：报告须由测试/质量独立会话产出，首屏注明「产出会话：测试/质量」，所有结论由 QA 自跑脚本或自写探针得到，不采信架构 §六「独立复核补强」与交付件自述（仅作对照）。
   - **特别提醒**：交付件 §六 是架构自己另起上下文的"复核补强"，**不是 R11**——本单才是 R11。QA 不得因 §六 存在而减轻独立实证。
2. **时序**：报告 mtime 须晚于本复核单（R11.1）。
3. **自落 DONE**：复核通过后由执行方会话自己落盘 `sessions/qa/DONE_SL-AR-031.md`（front-matter 含 task_id/role:qa），守门人绝不代写。
4. **不越权**：QA 不判 gate/admission、不触 #409 OOS 一次性行使权、不改索引/台账/复核单/粗评、不写库。

## 重点核（7 项）

1. **fail-closed 实证（E-1）**：QA 自跑四态——`--official`（裸）、`--official --exercise-date 2026-12-18`（缺 `--confirm-execute`）、`--official --exercise-date 2026-12-17`（早于窗口地板）、`--official --exercise-date 2026/12/18`（格式非法）——**rc 全=6 且不读库、不写产物、不产判定**。注意 `$?` 测量陷阱（守门人上轮曾误测 rc=0，实为 `tail` 退出码），QA 须以 `command; echo $?` 直测。
2. **run_nature=OFFICIAL 落地（E-2）**：`run()` 签名参数化（`run_nature`/`exercise_claim`/产物名）；OFFICIAL 时 scorecard/manifest 记 `run_nature="OFFICIAL"` + `official_exercise_claim`（含 exercise_date 占位/注入）；TRIAL 默认路径行为零变更（原 TRIAL 重建可复现 / config-sha 一致）。
3. **锁死判据零改动（E-3）**：`LOCKED_CONFIG`、`LOCKED_CONFIG_SHA256`、期集/因子/门槛/口径/QA-GUARD 一字未动；QA 独立重算 config-sha 与锁死常量 `4e6e6c93…95a7` 三重一致；反例：QA 自构篡改判据字段 → R3-GUARD 拒跑退出码 3。
4. **TRIAL 证据不被覆盖（E-4/E-5）**：OFFICIAL 产物独立路径（`oos_scorecard_full_r_OFFICIAL.json`/`manifest_OFFICIAL.json`）；TRIAL 锚点 `oos_scorecard_full_r.json` sha `869f402a…` 前后一致；STANDBY 不读库（`mode=ro`）、零写库、R3 判定权未消耗、样本外使用计数仍 0。
5. **期集/未熟期沿用（E-6）**：期集仍锁死 `{2026-10-30, 2026-11-13, 2026-11-20}`；未熟期仍 `skipped·fwd_h_not_mature`；窗口地板 2026-12-18 硬闸（早于→拒绝）；日期参数只允许「行使日声明」，不得改期集/持有期。
6. **diff 边界（E-7）**：patch/改动仅命中 `data/sl-ar006/run_sl_ar006_oos_full_r.py` + `data/slar031/` 取证；未碰 `src/`、纲领、索引状态列、#409；交付件首行 `# 交付：` + 三必答。
7. **环境异常留痕核实（§二）**：架构交付件 §二 记录"首次 Read/nl 呈现与磁盘字节不符（假 sha c7065c39、不存在的 docstring）"。QA 独立核验当前磁盘真值，评估该留痕是否可信、是否影响本次交付判定（工具呈现层问题 vs 数据污染）。

## 证据与结论格式

- 独立复跑取证放 `data/dsqa123/`（QA 独立目录，不覆盖架构取证 `data/slar031/`）。
- 报告出具三层结论（事实独立实测 / 判断 / 建议），逐条对应上述 7 项重点核，明确「红线 n / 约束 n」。
- 登记项（不阻断 gate 的观察）单列，供守门人 gate 复裁定性。

*策略线守门人 · 2026-12-18 · 派 SL-QA-123 · SL-AR-031 独立复核*
