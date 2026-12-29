# 复核报告：SL-QA-155 · 独立复核 SL-DE-150 读取侧 PIT 选择器与清单补全 · 测试质量

> **单号**：SL-QA-155（#5080，策略线）｜**复核方**：测试/质量（QA）｜**日期**：2026-12-29（第 2 次领票）
> **被复核单**：SL-DE-150（#5077，数据工程，回合 SL-412 交付 / SL-416 粗评）
> **复核性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不重抓源、不跑回测/OOS、不消耗 R3）
> **取件自检**：交付件 6,978 B / `455de22d0015bb57224878cd52edf7e2`；粗评 5,462 B / `eee35be61df56ecd9657d2a200a0767b`；派单原文 12,290 B / `11ecfa28f7803e5f0c917dfe0c78e92d`；patch 17,485 B / `566713e400ef559be3278b9ef0c4a0ed`；附件 7,962 B / `03954059a744c150abb550e2ed9b93f7` —— 全部与派单 §一 一致（MD5 复算通过）。粗评为「自查，非独立复核」，本报告结论不采信其 PASS 判词，全部判据/门槛独立重跑。

---

## 一、结论：**FAIL**（R11 独立复核未通过）

**结论判定**：不满足判据 1 子项 4、判据 3「修复后正确值」、§三-B 反例门槛 3。核心原因是 `select_concept_membership` 未按派单 §一「同日同 `(code, block_code)` 去重」实现，`concept_cnt` 为线性行数而非去重后计数，且未留 vendor 冲突计数；该语义偏差在**生产库有真实影响**（46,631 组同日同 (code,block_code) 多 source_tag 冲突，覆盖 21,315 个 code），非合成夹具才出现的边缘情形。

**为什么不是 PASS_WITH_CAVEAT**：偏差指向派单明确写死的验收口径（§一 任务目标 1「同日同 `(code, block_code)` 去重」、判据 1 子项 4「去重后计数 1」、§三-B 门槛 3「去重后 1 行且 vendor 冲突计数留档」），且本单自带的单测把「全收线性计数」断言为正确行为，**测试固化的是与派单相反的语义**——属功能性缺陷而非可接受瑕疵。

---

## 二、独立复跑证据（本会话，不复用 E1–E5，不采信粗评）

| 判据 | 结论 | 本会话独立证据 |
|---|---|---|
| 1. selector 五项 | **不通过** | 4/5 过；子项 4「同日多 block_code 去重后计数 1」**不满足**（见下 F-1） |
| 2. 生产库只读抽验 ≥3 code（含 bj.920000）×2 as_of，与手工 SQL 一致 | 通过 | 6 组全部 MATCH=True（bj.920000/sh.600000/sz.000001 × as_of 2026-12-01/2026-12-28），`max(snapshot_date<=t)` 无未来行（future_rows 被排除） |
| 3. web/server.py 修复前复现 + 修复后正确值 + smoke | **不通过** | smoke 通过（/api/sector status=200）；但「修复后正确值」concept_cnt=2 按去重口径应为 1（见下 F-1/F-2） |
| 4. 落点清单三要素 | 通过 | `grep -c "SL-"`=24>0；源码符号泛称=0；13 文件路径全部回查存在（src/factors/*.py、scripts/*.py）；行号精确（如 L207-231/L138-156/L1031）；单号列实单号或「无（首次登记：SL-DE-147）」 |
| 5. requirements.txt diff | 通过 | 仅 `+PyYAML>=6.0`、`+croniter>=1.3` 两行，无重复 |
| 6. 零越界 | 通过 | patch 仅 4 文件（pit_snapshot.py / test_slde150 / web/server.py / requirements.txt）；生产库全程 `mode=ro&immutable=1`；`git diff --cached` 空（无 staged，符合 R7「de 不得 git add」）；`data/` 零变更；`src/data/pit_snapshot.py` 属代码（进 git 合规） |
| 7. patch 空树 apply + 重建 MD5 一致 | 通过 | `git archive HEAD` 抽 2 文件 + `git apply` rc=0 重建全部 4 文件，与盘上 MD5 逐一致（requirements.txt/web/server.py/pit_snapshot.py/test_slde150_pit_snapshot.py） |
| 8. Evidence Matrix 七列 + mtime 整数 + 三必答 + 指纹机出 | 通过 | 七列（E项/命令/输出摘要/产物路径/mtime/size/MD5）；mtime 为 10 位整数；E1–E5 实际 MD5 与矩阵一致；指纹 `fingerprint_check.py dump --tid SL-DE-150` 机出且入交付 §五；三必答三字段齐（数据口径/指标来源/未成交未执行） |

| 反例门槛 | 结论 | 独立证据 |
|---|---|---|
| 1. 注入 `snapshot_date > t` → 零命中 | 通过 | `test_reverse_1_no_future_rows` PASSED；生产抽验 future_rows>0 但 selector 仅取 ≤t |
| 2. t 早于最早快照 → `available=false` 零行 | 通过 | `test_reverse_2_t_before_any_snapshot` PASSED |
| 3. 同日同 (code, block_code) 多 source_tag → **去重后 1 行且 vendor 冲突计数留档** | **不通过** | `test_reverse_3` 断言 `len(bk1)==2`、`concept_cnt==2`（全收线性），与「去重后 1 行」相反；生产实测见 F-1/F-2 |
| 4. bj.920000 两快照日 → 取 2026-12-28 不再取 2026-11-11 | 通过 | bj.920000 as_of=2026-12-28 ind_sd=2026-12-28（非 2026-11-11）；as_of=2026-12-01 ind_sd=2026-11-11 |

---

## 三、Evidence Matrix（本会话独立复跑产物，七列）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -v` | 6 passed；但 reverse_3 / normal（as_of=2026-12-02）断言 `concept_cnt==2`，与派单「去重后 1 行」相反 | `虚拟团队/流转/_evidence/SL-QA-155/E1_pytest_rerun.txt` | 1798511352 | 942 | bc2e6842aa8228de73d4783e5bd1d38d |
| E2 | `python selector vs manual SQL cross-check read-only prod` | 6 组（bj.920000/sh.600000/sz.000001 × 2026-12-01/12-28）ind/con 全 MATCH=True，无未来行；生产冲突 46,631 组 / 21,315 code | `虚拟团队/流转/_evidence/SL-QA-155/E2_prod_crosscheck.txt` | 1798511357 | 1035 | b272a62bd9442d60567868d090b3f6d1 |
| E3 | `python TestClient /api/sector?mode=stock before-after` | OLD（无 PIT 全行）bj.920000 concept_cnt=6；NEW status=200 concept_cnt=2（两行 block_code 均 880951 新能源车），去重后应为 1 | `虚拟团队/流转/_evidence/SL-QA-155/E3_web_before_after.txt` | 1798511427 | 382 | 9cf3f7ab7014cbf72072e16109f962e2 |
| E4 | `grep checklist + requirements diff + patch replay` | `grep -c "SL-"`=24>0；源码符号泛称=0；requirements diff 仅 +PyYAML>=6.0 / +croniter>=1.3 两行 | `虚拟团队/流转/_evidence/SL-QA-155/E4_checklist_req.txt` | 1798511370 | 607 | 8fe638e1df1b422079be64f56ece38d5 |
| E5 | `git apply --reverse --check` + `git archive HEAD` 空树重建 | 反向核验 rc=0；空树重建 4 文件 MD5 与盘上逐一致（requirements.txt 5e66867f…、web/server.py e0dbb11f…、pit_snapshot.py 2f06aa56…、test 6480B） | `虚拟团队/流转/_evidence/SL-QA-155/E5_patch_replay.txt` | 1798511385 | 852 | c039935f4e86d8f55e0cc77f60b6b399 |

---

## 四、不通过项详解

### F-1（核心）：`select_concept_membership` 未去重，违反派单 §一 / 判据 1 子项 4 / §三-B 门槛 3

- **实现**（`src/data/pit_snapshot.py:38-97`）：对给定 `(code, as_of)` 先求 `eff=max(snapshot_date<=t)`，再取 `snapshot_date==eff` 的**全部行**（同日多行全收），`concept_cnt = len(concepts)`（线性行数）。**未按 (code, block_code) 去重，无 vendor 冲突计数字段**。
- **与验收口径冲突**：
  - 派单 §一 任务目标 1：**「`concept_membership` 同日同 `(code, block_code)` 去重」**；
  - 判据 1 子项 4：**「同日多 `block_code` 去重后计数 1」**；
  - §三-B 门槛 3：**「同日同 `(code, block_code)` 多行（不同 `source_tag`/vendor）→ 去重后 1 行且 vendor 冲突计数留档」**；
  - §零-A：**「同日同股同概念按 `(code, block_code)` 去重；……vendor 冲突显式计数留档」**。
- **自检断言方向相反**：`tests/test_slde150_pit_snapshot.py:77-88` `test_reverse_3` 明确断言 `len(bk1)==2`（两来源全收）、`res["concept_cnt"]==len(res["concepts"])==2`（线性计数）；`test_normal_step_function_across_snapshots`（L94-105）在 `as_of=2026-12-02`（BK001 两来源）断言 `concept_cnt==2`。**这些断言把「未去重」当成正确行为，与派单「去重后 1 行」相反**，测试固化的是错误语义。

### F-2（生产影响实测）：web 端点 concept_cnt 虚高

- `bj.920000` `as_of=2026-12-28`：`concept_membership` 该快照日两行，`block_code` 均为 **880951**（source_tag=`tdx_local_PIT1_c20261206` / `tdx_local_asof2026-10-08`）→ selector 返回 `concept_cnt=2`，**去重后应为 1**；`web/server.py` `/api/sector?mode=stock` 实测 `concept_cnt=2`、`concepts=[(880951,PIT1),(880951,asof)]`。
- E3 声称「修复后正确值 concept_cnt=2」——按去重口径该「正确值」本身**错误**（应为 1）。step-function 部分正确（ind_sd=2026-12-28、无未来行），仅去重计数偏差。
- **生产冲突规模**（本会话只读实测，`concept_membership` 265,337 行）：同日同 `(code, block_code)` 多 source_tag 冲突组 **46,631 组**，涉及 **21,315 个 code**——非边缘情形。
- 原始 bug（SL-DE-147 QA-150 报告 D-2/L-1）即「`fetchone()` 跨多快照日取旧行 + 无 `source_tag` 去重 + 概念计数跨快照日重复」；本交付修了「跨快照日」一半（step-function 生效），**未修「同日同概念多 source_tag」一半**，`concept_cnt` 仍会虚高。

### F-3（连带）：判据 3「修复后正确值」不成立

判据 3 要求「修复后正确值证据」。因 F-1 未去重，修复后 bj.920000 的 concept_cnt=2 不是「正确值」（正确=1），判据 3 在概念计数这一维度不成立（smoke 与 ind_sd 维度成立）。

---

## 四、复跑命令与结论（本会话，交付列复跑命令）

- `python3 /tmp/slde150_r11_check.py`（生产只读 selector 对拍 + 冲突统计）：见 F-1/F-2；
- `.venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -v`：6 passed（但其中 reverse_3 与 normal 的 concept_cnt 断言方向与派单相反）；
- `git apply --reverse --check patch`：rc=0；`git archive HEAD` + `git apply` 空树重建 4 文件 MD5 一致；
- `/api/sector?mode=stock&code=bj.920000&as_of=2026-12-28`：status=200，concept_cnt=2（应为 1）。

---

## 五、三必答

- **数据口径声明**：本复核全程走生产库只读 URI `file:...?mode=ro&immutable=1`，未写任何数据行，未改源码，未改文件；结论基于本会话独立复跑，不采信粗评 PASS 判词。
- **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标仅为 selector 单测重跑、生产库只读对拍、web 端点只读 smoke、patch 空树重建与 grep 核验。
- **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。

---

## 六、复核人处置建议

1. **返工**：`select_concept_membership` 须按「同日同 `(code, block_code)` 去重」实现——同一快照日内同一 (code, block_code) 只保留 1 行，且显式留 vendor 冲突计数（如 `concept_cnt` 用去重后计数、另立 vendor 冲突计数留档字段）；相应修正 test_reverse_3 / test_normal 的 concept_cnt 期望值（2→1），使测试断言与派单口径一致。
2. 返工后重走交付链（R11 独立复核重派）；本报告未消耗 R3，未写库。
3. 返工单号由策略线守门人按流程重立（本 R11 结论不替代守门人结案评审）。
