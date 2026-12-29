# 派单 · SL-QA-161 · 独立复核 SL-DE-150 attempt4 读取侧 PIT 选择器与清单补全 · 测试质量（R11 复测轮）

> **单号**：SL-QA-161（#5088，策略线）｜**新取**：2026-12-29（回合 SL-432，SL-DE-150 attempt4 粗评 PASS 放行 R11 复测轮；前轮 SL-QA-155 #5080 已结案——对 attempt3 判 FAIL）｜**承接角色**：测试/质量（QA，R11 独立复核，报告唯一产出者）
> **被复核单**：SL-DE-150（#5077，策略线，数据工程，**attempt 4 返工**；代码 patch 4 文件 + 交付件 + 落点清单终稿）
> **R11**：适用（复测轮：逐项复核 QA-155 FAIL 三项 F-1/F-2/F-3 是否闭合 + 回归检查）
> **票**：`虚拟团队/流转/_queue/inbox/SL-QA-161.1.md`（qa/check/P1/attempt=1）

---

## §一 取件自检五要素

1. **单号**：SL-QA-161（#5088，策略线，测试/质量）｜**回合**：SL-432｜**优先级**：P1｜**复测轮**：是（前轮 SL-QA-155 判 FAIL）。
2. **被复核件**：`虚拟团队/流转/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（9,715 B / MD5 `10acd82e938d755e3dab49972eb6e71e`，`_queue/outbox/SL-DE-150.4/` 同稿）；patch `虚拟团队/流转/patch-SL-DE-150-pit-selector.patch`（20,413 B / `f593c9dd8cfa8500af455f650ab8fd60`）；附件 `_queue/outbox/SL-DE-150.4/attach-前视落点清单-终稿.md`（7,962 B / `03954059a744c150abb550e2ed9b93f7`）。
3. **粗评**：`虚拟团队/流转/粗评-SL-DE-150-读取侧PIT选择器与清单补全-守门人.md`（4,184 B / `847cf1deaa1c03c149d93a67d10d0c86`，attempt4 结论 PASS）。
4. **前轮 FAIL 报告**：`虚拟团队/流转/复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md`（11,145 B / `3b51a0375c11156c1dd399545c90a3aa`，F-1/F-2/F-3）。
5. **上游依据**：派单 `虚拟团队/流转/派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（12,290 B / `11ecfa28f7803e5f0c917dfe0c78e92d`）；用户 2026-12-29 指定 attempt4 手动执行、交付后守门人粗评、R11 复测轮五步照常。

## §二 取件指纹（机核：`python3 scripts/fingerprint_check.py verify-dispatch --tid SL-QA-161`）

| 件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` | 9,715 | `10acd82e938d755e3dab49972eb6e71e` |
| `虚拟团队/流转/patch-SL-DE-150-pit-selector.patch` | 20,413 | `f593c9dd8cfa8500af455f650ab8fd60` |
| `虚拟团队/流转/_queue/outbox/SL-DE-150.4/attach-前视落点清单-终稿.md` | 7,962 | `03954059a744c150abb550e2ed9b93f7` |
| `虚拟团队/流转/粗评-SL-DE-150-读取侧PIT选择器与清单补全-守门人.md` | 4,184 | `847cf1deaa1c03c149d93a67d10d0c86` |
| `虚拟团队/流转/派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` | 12,290 | `11ecfa28f7803e5f0c917dfe0c78e92d` |
| `虚拟团队/流转/复核报告-SL-QA-155-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md` | 11,145 | `3b51a0375c11156c1dd399545c90a3aa` |

## §三 R11 复测必核（逐条给判定 + 证据，须独立复跑，不复用 E1–E5）

1. **F-1（前轮 FAIL）去重判据**：同日同 `(code, block_code)` 多行去重为 1；`test_reverse_3` 断言 `concept_cnt==1`、`vendor_conflict_cnt==1`、`source_row_cnt==2`、`vendor_conflicts==2`；无冲突对照用例存在且通过；独立复跑 `pytest tests/test_slde150_pit_snapshot.py`。
2. **F-2（前轮 FAIL）web 端点正确值**：修复后 `/api` 端点对 bj.920000 as_of=2026-12-28 返回 `concept_cnt=1`（非 2）；smoke status=200；独立复测（可用 TestClient）。
3. **F-3（前轮 FAIL）判据 3 修复后正确值**：selector 与手工 SQL 对 3 code（bj.920000 / sh.600000 / sz.000001）逐格 MATCH；生产只读复现冲突计数（46,631 组 / 5,445 codes / 93,262 行）与去重后结果自洽。
4. **patch 与工作区一致性**：clean HEAD 临时副本 `git apply --check` / `git apply` rc=0；应用后四文件（`src/data/pit_snapshot.py`、`tests/test_slde150_pit_snapshot.py`、`web/server.py`、`requirements.txt`）MD5 与交付件 E5 一致；`py_compile` 三文件通过。
5. **回归（前轮 PASS 项不得退化）**：selector 五项中无未来行、t 早于最早快照 `available=false`、跨快照 step-function 语义、同日多 block_code 去重后计数 1 全仍成立；落点清单三要素齐（附件 7,962 B）；`requirements.txt` 补 PyYAML/croniter 仍成立；零写（未写生产库、未改 `data/`）。
6. **形态与诚实性**：交付件首行/证据矩阵合规；无「未查证·待核」漏标；结论与证据一致；如发现新问题列 FAIL 项并给可执行返工清单。

## §四 判据与结论格式

- 必核 1–6 全过 = **PASS**（或 PASS_WITH_CAVEAT，caveat 须列明不阻断结案依据）；任一实质项不成立 = **FAIL**。
- 报告须含：首行 `# 复核报告：SL-QA-161 …`、`## 结论` 节（明确 PASS/FAIL）、`## Evidence Matrix`（E1–E5 七列，E1 size 整数）、R11 必核 1–6 逐条判定表、独立复跑证据指针（命令 + output 摘要）。
- 产出：`虚拟团队/流转/复核报告-SL-QA-161-独立复核-SL-DE-150-读取侧PIT选择器与清单补全-测试质量.md`；同稿放 `_queue/outbox/SL-QA-161.1/` 并落 `DONE_SL-QA-161.md`（stage=check）。

## §五 边界

- 只读零写：禁写库、禁改 `data/`、禁改代码/schema、禁改被复核交付件/粗评/patch。
- 不改索引/台账/`纲领/`；只产出复核报告与 DONE。
- 读不到 = 报错停止，不按文件名猜；查不到依据标「未查证·待核」并附证据链。

---

*守门人（本会话） · 2026-12-29 · SL-432 · 派单 SL-QA-161（#5088，R11 复测轮）*
