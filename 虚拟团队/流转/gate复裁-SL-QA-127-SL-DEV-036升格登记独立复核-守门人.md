# gate 复裁 · SL-QA-127 · SL-DEV-036 ④ 升格登记独立复核（补派 R11）· 守门人

> **单号**：SL-QA-127　**索引**：#5027（主体 #5026 SL-DEV-036）　**台账回合**：SL-333（本回合）
> **承接**：测试/质量（QA 真独立会话）　**复核报告**：`复核报告-SL-QA-127-SL-DEV-036升格登记独立复核-测试质量.md`（9934B / mtime 2026-12-22 09:35:38）
> **裁定依据**：`派单-SL-QA-127-SL-DEV-036升格登记独立复核-测试质量.md`（AR-095，补派 R11 非 PM）　**复裁时间**：2026-12-22

---

## 一、受理检查

| 项 | 结果 | 证据 |
|---|---|---|
| 复核报告落盘 | ✅ | `复核报告-SL-QA-127-…md` 9934B / 09:35:38（落点与派单 §六 一致） |
| R11.1 时序（报告 mtime > 派单） | ✅ | 09:35:38（12-22）> 08:30:00（12-19） |
| DONE 回执 | ✅ | `orchestrator/v1/sessions/qa/DONE_SL-QA-127.md`（本回合补齐，格式同 QA-126） |
| 三必答在位 | ✅ | 三层结论（事实实测 A1–A8 / 红线逐条 / 结论）+ 取证明细 + D 项登记 |
| 执行人身份 | ✅ | 测试/质量真独立会话（报告首部明示非 PM、非守门人、非开发代笔） |
| 零越权 | ✅ | 全程 `mode=ro` 只读；未跑 `--official`；临时取证仅 `/tmp/slqa127_*`（已删） |
| 三源一致 | ✅ | 索引 #5027 已派发 / 台账 AR-095 / 报告与派单对象吻合 |

## 二、守门人独立亲核（不采信报告自述，复核其客观值）

| 项 | 亲核方法 | 结果 |
|---|---|---|
| A1 registry 目标行实写 | 只读直查 `custom_factor_registry`（`file:...?mode=ro`） | ✅ schema=`[name,expr,ts,holding_period]`（无 status 列，合 §四口径）；**行数=1**；行=`('gtja191_171','((-1*((LOW-CLOSE)*(OPEN^5)))/((CLOSE-HIGH)*(CLOSE^5)))','2026-12-19T02:35:36','h5')` |
| A2 expr 同源 + 复权无第三套 | 库内 expr vs `gtja191_source_map.json` formula 逐字比对 + 复权关键字扫描 | ✅ 逐字一致；expr sha256[:12]=`d05a3a458eb4`（符派单）；expr 无「前复权/后复权/adj/qfq/hfq」任一关键字；registry 无 `level_tag` 列；全库无 adj 表被改（仅 registry 变，见 A3） |
| A3 指纹 diff 零越界 | 调脚本自身 `diff(fp_before,fp_after)` 复跑（不覆写证据文件）；原文同算法复算 | ✅ 67 表覆盖（69 总表 − 2 sqlite 内部表）；`changed_tables=['custom_factor_registry']`、`unexpected=[]`、`target_changed=['custom_factor_registry']`；`factor_validation_results` 1941 行 md5 `9a0eff17…` 前后不变 |
| A4 写前快照 quick_check | `PRAGMA quick_check`（`mode=ro&immutable=1`，4.6G） | ✅ ok（14.1s） |
| A5 fv 基线 | 只读查 id=1335（`gtja191_171`@h5） | ✅ `passed=1`、ic=0.030660275925312463、icir=0.6462949、t=9.1399904、`level_tag=advice`，与 `data/sl-dev029/gate1_results_v2.json` 171 IS 数字吻合 |
| A6 脚本零越权 | 通读 `scripts/sldev036_registry_promote.py` 157 行 | ✅ 仅目标表单行 INSERT + 幂等；无改 LOCKED_CONFIG/期集/门槛/口径；无 `--official`/R3 消耗路径；MD5 `d974ca57…` 与交付一致 |
| A7 ③ 配额前提 | registry/040/144/active 只读核 | ✅ registry 仅 171 一行；040/144 未写入 registry（未误计入 active）；active=2 << N=30，不触发退役/暂停；⚠ 附 D-1 上游账务口径 |
| A8 时序/独立性 | mtime 链 + 会话性质 | ✅ 本报告 mtime 09:35:38 晚于派单 08:30:00；测试/质量真独立会话；全程只读、临时取证仅 /tmp |

## 三、红线裁定复核（R1–R12 + R11.1）

报告逐条裁定**零 FAIL**；守门人抽查关键三处无异议：

- **R3 一次性判定权**：QA 侧未跑 `--official`，R3 已由 #409 消耗，本单未再消耗 ✅；
- **R7 复权口径无第三套**：expr 与 source_map formula 逐字同源、无复权关键字、registry 无 `level_tag`/adj 表变更 ✅；
- **R11 独立复核成立**：本单即补派 R11 本身，由测试/质量独立会话出具，报告 D-1 独立发现（上游账务口径）超出自述范围 ✅。

## 四、结论与放行

**gate 复裁 PASS**。SL-DEV-036 ④ 升格登记（registry 写 `gtja191_171@h5`，行数 0→1）经独立复核成立。

**放行执行**：

> **📌 口径更正（守门人 2026-12-22，R7，据 PM 对账结论 SL-DEV-056/AR-104）**：下文「有效因子 1→2」系同因子双重计数——registry 写前 0 行、写后仅 171 一行，040/144 从未准入，库内不存在「既有第 1 因子」；**正确口径 = 有效因子仍为 1（171@h5 完成 registry 登记动作，非第二因子）**。原文保留不改。

1. **#5027 状态** 已派发 → **结案**（本单为补派 R11 单）。
2. **#5026 状态** 待复核 → **结案**（④ 升格登记 R11 PASS；有效因子 1→2、权重引擎按 h5 口径消费 171@h5 已入 registry）。
3. **观察项处置**（按报告 §四 D-1，不阻断、不推翻结论）：
   - **D-1(a)** 上游账务口径：`factor_validation_results` id=1336/1337（040/144）`gates` 字符串「gate1 h20 六门全过 + Bonferroni 显著」与 SL-AR-034 §5.1 冲突——已在 SL-AR-034 §六 D-5 登记；
   - **D-1(b)** AR-093「既有第 1 因子」在 registry 无独立可查落点（写前 0 行）；
   - 两处均为**策略线账务口径**，建议后续 PS 单/对账单中一并对账（本单只读，不代改）。
4. **R3 终局**：本单未跑 `--official`，R3 #409 已消耗不复跑。

## 五、本回合边界

- 只读核验 + 文档结案：**未写库、未改判据、未改锁死配置、未消耗 R3、未代 QA 出结论、未回改 #5026/#5027 状态列**；
- 台账取号 **SL-333**；gate 复裁件 `gate复裁-SL-QA-127-SL-DEV-036升格登记独立复核-守门人.md`。

---

*策略线守门人 · 2026-12-22 · SL-QA-127 · gate 复裁 PASS（#5027 结案 / #5026 主体 ④ 升格登记 结案，有效因子 1→2）*
