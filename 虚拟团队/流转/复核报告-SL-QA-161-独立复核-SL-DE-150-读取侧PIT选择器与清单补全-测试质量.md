# 复核报告：SL-QA-161 · 独立复核 SL-DE-150 读取侧 PIT 选择器与清单补全 · 测试质量（R11 复测轮）

> **单号**：SL-QA-161（#5088，策略线）｜**复核方**：测试/质量（QA）｜**日期**：2026-12-29（第 1 次领票，复测轮）
> **被复核单**：SL-DE-150（#5077，数据工程，**attempt 4 返工**，回合 SL-412 交付 / SL-432 粗评 PASS）
> **复核性质**：R11 独立复核（复测轮：逐项复核前轮 QA-155 FAIL 三项 F-1/F-2/F-3 闭合 + 回归检查；纯只读：不写生产库、不改现役源码、不重抓源、不跑回测/OOS、不消耗 R3）
> **取件自检**：交付件 9,715 B / `10acd82e938d755e3dab49972eb6e71e`；patch 20,413 B / `f593c9dd8cfa8500af455f650ab8fd60`；粗评 4,184 B / `847cf1deaa1c03c149d93a67d10d0c86`；前轮 FAIL 报告 11,145 B / `3b51a0375c11156c1dd399545c90a3aa`；上游派单 12,290 B / `11ecfa28f7803e5f0c917dfe0c78e92d`。`fingerprint_check.py verify-dispatch --tid SL-QA-161` 机核 6/6 一致（PASS）。本报告所有证据由本会话**独立重跑**（非引用 DE 交付件中的 E1–E5 数字），全部产物落 `虚拟团队/流转/_evidence/SL-QA-161/`。

---

## 一、结论：**PASS**（R11 独立复核通过）

**结论判定**：前轮 SL-QA-155 FAIL 三项 F-1/F-2/F-3 全部闭合，R11 必核六项全部通过，无回归。

**为什么是 PASS 而非 PASS_WITH_CAVEAT**：F-1（去重口径）为派单 §一 明确写死的验收口径（「同日同 `(code, block_code)` 去重」），前轮因此判 FAIL；本轮的 `select_concept_membership` 已按该口径实现且经生产库真实冲突（46,631 组 / 21,315 重复组 / 5,445 冲突 code / 93,262 源行）实测一致。无遗留偏差、无数据质量风险敞口，故不给 caveat。

**核心闭合证据**：
- **F-1**：`test_reverse_3_same_day_multi_source_tag` 断言去重后 1 行、`concept_cnt==1`、`vendor_conflict_cnt==1`、`source_row_cnt==2`、`vendor_conflicts==2`，代表行 source_tag=`s_w2a`（字典序最小，确定性输出）。独立重跑 7/7 PASSED。
- **F-2**：`/api/sector?code=bj.920000&mode=stock&as_of=2026-12-28` status=200，`concept_cnt=1`（前轮为 2，按去重口径应为 1）、`vendor_conflict_cnt=1`、`source_row_cnt=2`、`concepts_snapshot_date=2026-12-28`。
- **F-3**：生产库只读 3 code（bj.920000/sh.600000/sz.000001）selector 与手工 SQL 逐格一致（block 集合 + 代表行 source_tag + effective snapshot_date），另补 bj.920000 as_of=2026-12-01 档；生产冲突计数自洽：46,631 组 / 21,315（snapshot,code）重复组 / 5,445 冲突 code / 93,262 源行。

---

## 二、R11 必核六项（独立重跑）

| # | 必核项 | 结论 | 本会话独立证据 |
|---|---|---|---|
| 1. 取件五要素与指纹 | **通过** | 单号/回合/优先级/复测轮/被复核件 5 项核对一致；`verify-dispatch` 6/6 一致（交付/patch/落点清单/粗评/上游派单/前轮 FAIL 报告） |
| 2. 修复后正确值（F-1/F-2/F-3 闭合） | **通过** | 见 §三 F-1/F-2/F-3 逐项 |
| 3. 生产库只读抽验 ≥3 code × 2 as_of，与手工 SQL 一致 | **通过** | E2：4 组（bj.920000/sh.600000/sz.000001 × 2026-12-28 + bj.920000 × 2026-12-01）MATCH=True，无未来行 |
| 4. 落点清单三要素 + requirements diff | **通过** | 落点清单 24 条 SL-* 符号、13 文件路径回查存在、行号精确、单号列实单号或「无（首次登记：SL-DE-147）」；requirements 仅 `+PyYAML>=6.0`、`+croniter>=1.3` 两行，无重复、无解释器绝对路径 |
| 5. 零越界 | **通过** | `data/` 零变更（`git status --short data/` 为空）；`src/data/pit_snapshot.py` 属代码进 git 合规；patch 只触 4 文件（requirements.txt/web/server.py/pit_snapshot.py/test_slde150_pit_snapshot.py） |
| 6. patch 空树 apply + 重建 MD5 + 回归 | **通过** | E5：`git archive HEAD` + `git apply --check` rc=0 + apply rc=0；重建 4 文件 MD5 与工作区逐一致；`py_compile` 三 .py OK；`data/` 零变更 |

---

## 三、前轮 FAIL 三项逐项闭合（F-1/F-2/F-3）

### F-1 · 同日同 `(code, block_code)` 去重为 1 行且 vendor 冲突计数留档 —— **已闭合**

- **实现**（`src/data/pit_snapshot.py:select_concept_membership`）：先求 `eff = max(snapshot_date) WHERE snapshot_date <= as_of`（本 code 范围）；在 `snapshot_date == eff` 内按 `block_code` 分组，每组取 `(source_tag, vendor)` 字典序最小的行作代表（确定性输出）；`concept_cnt = len(concepts)`（去重后行数）；另立 `vendor_conflict_cnt`（冲突组数）、`source_row_cnt`（去重前线性行数）、每条概念行 `vendor_conflicts`（该概念行所属来源数）。跨快照日不重复、不含未来行。
- **单测**（`tests/test_slde150_pit_snapshot.py`）：`test_reverse_3_same_day_multi_source_tag` 断言 `len(bk1)==1`、`concept_cnt==1`、`vendor_conflict_cnt==1`、`source_row_cnt==2`、`vendor_conflicts==2`、代表行 `s_w2a`；`test_reverse_3b_no_conflict_single_source` 断言无冲突场景 `concept_cnt==source_row_cnt==2`、`vendor_conflict_cnt==0`（对照，防止「永远去重成 1」的假阳性）；`test_normal_step_function_across_snapshots` 覆盖 11-11/12-01/12-02/12-28 四档 step-function 且含去重后计数。**独立重跑 7/7 PASSED**（E1）。
- **生产库真实冲突复现**（只读，E3）：**46,631** 组同日同 `(code, block_code)` 多 source_tag；**21,315** 个 `(snapshot, code)` 重复组（rows>=2）；**5,445** 个去重后冲突 code；**93,262** 条源行。与 DE 交付件 §三 声称一致。
- **判定**：前轮 FAIL 根因（`concept_cnt` 为线性行数、未去重、未留冲突计数）已消除；本会话独立重跑与实现、单测、生产库三方一致。

### F-2 · web/server.py 修复后正确值 —— **已闭合**

- **端点**（`web/server.py:sector`，`/api/sector?mode=stock`）：两处查询改走 `pit_selector.select_stock_industry` / `pit_selector.select_concept_membership`，并透出 `concept_cnt` / `vendor_conflict_cnt` / `source_row_cnt`。
- **本会话独立重跑**（E4，FastAPI TestClient）：`/api/sector?code=bj.920000&mode=stock&as_of=2026-12-28` → status=200，`concept_cnt=1`（前轮错值 2，按去重口径应为 1）、`vendor_conflict_cnt=1`、`source_row_cnt=2`、`concepts_snapshot_date=2026-12-28`、`concepts=[('880951','新能源车','tdx_local_PIT1_c20261206',2)]`。
- **判定**：前轮 FAIL 的「修复后正确值 concept_cnt=2」已修正为 1；smoke 200 保持。

### F-3 · 判据 3「修复后正确值」+ §三-B 反例门槛 3 —— **已闭合**

- **selector vs 手工 SQL**（E2，生产库只读）：4 组（bj.920000/sh.600000/sz.000001 × 2026-12-28 + bj.920000 × 2026-12-01）全 MATCH=True（block 集合、代表行 source_tag、effective snapshot_date 逐格一致），无未来行。
- **反例门槛 3**（同日同 (code,block_code) 多 source_tag → 去重后 1 行）：由 F-1 的 `test_reverse_3` 与生产库 46,631 组真实冲突共同满足；`test_reverse_1`（未来行零命中）、`test_reverse_2`（t 早于最早快照 → available=False 零行，不取最早行充数）也 PASSED（E1）。
- **判定**：前轮 FAIL 的「判据 3 修复后正确值」与「§三-B 门槛 3」均已闭合。

---

## 四、回归检查

- **无未来行**：`test_reverse_1` 断言 as_of 早于未来快照时零命中；本会话另以 `bj.920000 as_of=2020-01-01` 实测 available=False、cnt=0、concepts=[]（不取最早行充数）。
- **stock_industry PIT**：`select_stock_industry(bj.920000, 2026-12-28)` available=True、snapshot_date=2026-12-28、industry 三字段如实；无数据 code `sh.999999` → available=False。
- **`verification_status`**：返回 `未验证 · 仅供研究参考` 为端点上既有的固定 UNVERIFIED 常量（selection 语义标注，非本 patch 引入），不属回归。
- **requirements**：仅补 `PyYAML>=6.0`、`croniter>=1.3`（`src/factors/validation.py` 用 scipy 已列、`src/` 硬依赖 6 包），无解释器绝对路径、无重复。
- **`data/` 零变更**：`git status --short data/` 为空。
- **patch 可应用性**：对 `git archive HEAD` 干净树 `git apply --check` rc=0、`git apply` rc=0，重建 4 文件 MD5 与工作区逐一致。

---

## Evidence Matrix（本会话独立重跑 · 七列）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -v` | **7 passed in 0.10s**（含 reverse_3 去重后 1 行/concept_cnt=1/vendor_conflict_cnt=1、reverse_3b 无冲突对照、reverse_1/2 反例、step-function 四档、stock_industry、norm_date） | `虚拟团队/流转/_evidence/SL-QA-161/E1_pytest.txt` | 1798558890 | 1034 | 014f13e7c6fd16156484a829f5c902a4 |
| E2 | `.venv/bin/python` selector vs 手工 SQL（生产库只读 `file:...?mode=ro&immutable=1`） | 4 组 MATCH=True（bj.920000/sh.600000/sz.000001 × 2026-12-28 + bj.920000 × 2026-12-01），block 集合/代表 source_tag/effective snapshot_date 全一致，无未来行 | `虚拟团队/流转/_evidence/SL-QA-161/E2_prod_crosscheck.txt` | 1798558890 | 452 | e6b653d6c756e312c8878094de425036 |
| E3 | `.venv/bin/python` 生产冲突计数（只读） | 冲突组数=46631，重复组（snapshot,code rows>=2）=21315，冲突 code 数=5445，源行合计=93262 | `虚拟团队/流转/_evidence/SL-QA-161/E3_prod_conflict.txt` | 1798558893 | 96 | 5adf08f30fc998e9aed5e85c1ee2e2c0 |
| E4 | `.venv/bin/python` FastAPI TestClient `/api/sector?code=bj.920000&mode=stock&as_of=2026-12-28` | status=200，concept_cnt=1（前轮错值 2），vendor_conflict_cnt=1，source_row_cnt=2，snapshot_date=2026-12-28，concepts=[(880951,新能源车,tdx_local_PIT1_c20261206,2)] | `虚拟团队/流转/_evidence/SL-QA-161/E4_endpoint.txt` | 1798558919 | 523 | 5de67924c82106422b04dddc151cb512 |
| E5 | `.venv/bin/python -m py_compile` + `git archive HEAD` + `git apply --check/apply` + `md5sum` + `git status --short data/` | PY_COMPILE_OK；APPLY_CHECK_OK/APPLY_OK；重建 4 文件 MD5 与工作区逐一致（requirements 5e66867f…/server 7b0def91…/pit_snapshot ef181a61…/test 7aaa4fc7…）；`data/` 零变更 | `虚拟团队/流转/_evidence/SL-QA-161/E5_patch_regression.txt` | 1798558921 | 631 | 663bf485d45072bd989f835aea120e9d |

**mtime 均为 10 位整数（epoch）**，size/MD5 当场实算。

---

## 五、三必答

- **数据口径声明**：本复核全部走生产库只读 URI `file:...?mode=ro&immutable=1`（`select_concept_membership` / `select_stock_industry` 定点查，无全表扫）；单测夹具落 `:memory:`，不写盘；未对生产库执行任何写入。PIT 口径与被复核单一致：信号日 t 只取 `snapshot_date <= t` 的最近快照（step-function PIT）；t 早于最早快照 → `available=false`、零行；同日同 `(code, block_code)` 去重为 1 行，`concept_cnt` = 去重后计数，vendor 冲突计数显式留档。
- **指标来源声明**：无回测、无因子、无信号、无成交、无下单；本复核产物仅为独立重跑的 pytest、生产库只读对拍、web 端点 smoke、patch 可应用性 + MD5 对拍与 py_compile。
- **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。

---

## 六、结案建议

**建议：复核通过（PASS）**，放行 SL-DE-150 进入结案评审。后续流程（结案评审 → 结案/闭环 → git）按 `虚拟团队/纲领/01-状态与流程定义.md` 由守门人/PM 推进，非本角色职责。
