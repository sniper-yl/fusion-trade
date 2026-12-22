---
task_id: SL-QA-127
stage: qa
role: qa
---
# DONE · SL-QA-127 · SL-DEV-036 ④ 升格登记独立复核（补派 R11）

- R11 复核单：派单-SL-QA-127（索引 #5027，台账回合 AR-095）
- R11 报告：虚拟团队/流转/复核报告-SL-QA-127-SL-DEV-036升格登记独立复核-测试质量.md
- 复核对象：SL-DEV-036 ④ 升格登记——`custom_factor_registry` 写 1 行 `name=gtja191_171` / `holding_period=h5` / `ts=2026-12-19T02:35:36`；写库脚本 `scripts/sldev036_registry_promote.py`（157 行，MD5 `d974ca578dd94672a752da7963358878`）；交付件 6772B/02:42
- 结论：PASS（A1–A8 全过、R1–R12 + R11.1 无一 FAIL）
- 核心理由：①registry 仅 1 行 `gtja191_171@h5`（行数 0→1，零越界）；②expr 与 `src/factors/gtja191_source_map.json` formula 逐字同源（sha256[:12]=`d05a3a458eb4`）；③指纹 67 表 diff `unexpected=[]`、`factor_validation_results` 1941 行 md5 不变；④写前快照 4.6G 独立 `PRAGMA quick_check=ok`（immutable 只读）；⑤fv id=1335 基线（ic/icir/t）与 gate1_results_v2 数字逐字吻合；⑥脚本 157 行零越权、不改 LOCKED_CONFIG/门槛/口径、无 R3 消耗路径；⑦active=2<N=30 不触发退役/暂停；⑧R11.1 时序成立（报告 mtime 09:35:38 > 派单 12-19 08:30:00）
- 锁死判据零改动：`LOCKED_CONFIG_SHA256` `4e6e6c93…95a7` 不变；复权口径无第三套（R7 PASS）
- R3 未消耗：全程只读，未跑 `--official --confirm-execute`
- 只读自证：全程 `mode=ro`；临时取证仅 `/tmp/slqa127_*`（结案同批删）
- 观察项：D-1（上游账务口径，非本单引入）：(a) `factor_validation_results` id=1336/1337（040/144）的 `gates` 字符串仍写「gate1 h20 六门全过 + Bonferroni 显著」，与 SL-AR-034 §5.1「040/144 h20 仅初筛、正式六门未跑、admission pending」冲突——已在 SL-AR-034 §六 D-5 登记；(b) AR-093「既有第 1 因子」在 registry 无独立可查落点（registry 写前 0 行）。两处均不阻断 operative 结论，建议策略线在 PS 单/对账单中一并对账
- 取证：`/tmp/slqa127_a1a5a7.txt`、`/tmp/slqa127_a3.txt`、`/tmp/slqa127_a4.txt`（只读直查输出 + 快照 quick_check；结案同批删）
- 主单 #5026：gate 推进由守门人按 PASS 执行；有效因子 1→2，权重引擎按 h5 口径消费（171@h5 已入 registry）
