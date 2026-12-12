# 复核报告：DS-QA-268 · 独立复核 DS-DEV-295（orchestrator代码变更补单）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`虚拟团队/流转/交付-DS-DEV-295-orchestrator代码变更补单-开发.md`（#618 / PM-1298 派发）
**对应复核单**：`虚拟团队/流转/复核单-DS-QA-268-独立复核-DS-DEV-295-orchestrator代码变更补单-测试质量.md`（mtime 2026-12-11 13:45:22）
**本报告 mtime**：2026-12-11 13:53 (+0800)；晚于复核单 13:45:22、派单 13:01:14、交付 13:27:06（R11.1 满足）
**独立性声明**：按复核单 C1~C5 独立重跑，禁止采信 PM 粗评与交付自述（05§四 真实性硬规则）；QA 自跑四条基线命令 + 自构造 C2/C3 反例 + 契约用例；取证落 `data/qa268/`；QA 未改代码/数据/交付原文/派单/粗评/纲领、未 commit/push、未改台账/索引/流水。

## 结论：**PASS（放行）**

| 判据 | 结论 |
|---|---|
| C1 sign close 交付在场校验 | 通过 |
| C2 sign_gate 结构化判定（R1/R2） | 通过 |
| C3 doc_maintenance_check 日期解析（R4） | 通过 |
| C4 无行为回退 | 通过 |
| C5 范围与零越权 | 通过 |
| DS-DEV-295 E1~E5 / R1~R4 | 全过 |
| 红线 R1~R12 + R11.1 + 约束 C1~C8 / 三必答 | 0 违反 |

**一层结论**：四条最低基线命令全绿——`pytest orchestrator/v1 + doc 测试` **135 passed + 8 subtests**；`pytest test_sign_gate.py` **21 passed + 2 subtests**；`doc_maintenance_check.py` 台账新鲜度 ✅ OK（末回合 2026-12-11，0 天前）；`git diff --check` 退出 0 无 whitespace 错误。

**二层结论**：QA 自构造反例确证结构化判定与日期解析——C2 中 PASS+说明性 FAIL/BLOCK（含结论段后正文/字段名/引用）不阻断、显式 FAIL/BLOCK 结论值（FAIL（…）/BLOCK:/FAIL(…)）阻断、无结论但正文含 FAIL/BLOCK 不误拦；C3 中末回合标题日期 2026-12-11 正确采取、正文历史日期/伪标题/标题无约定日期均不污染。

**三层结论**：改动严格限本单作用域 6 文件（sign_gate.py / orchestrator.py / test_sign_gate.py / test_min_loop_contract.py / doc_maintenance_check.py / test_doc_maintenance_check_dsdev295.py），与交付 §4.1 逐项吻合；web/ 与 bak 等改动属 pre-existing 他单（交付 §4.2/4.3 声明，非本单产生）；未改业务策略/库数据/纲领正文/既有结案记录/data 生产取证；未 commit/push；三必答齐；R11.1 时序满足。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa268/`）

### 基线四命令（§三 最低基线）
```
$ .venv/bin/python -m pytest -q orchestrator/v1 tests/test_doc_maintenance_check_dsdev295.py
  → 135 passed, 8 subtests passed in 1.35s              [CMD1_EXIT=0]  data/qa268/cmd1.log

$ .venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py
  → 21 passed, 2 subtests passed in 0.96s               [CMD2_EXIT=0]  data/qa268/cmd2.log

$ .venv/bin/python scripts/doc_maintenance_check.py
  → 【3. 台账新鲜度】✅ OK
    结论：台账末回合 2026-12-11（0 天前），新鲜
    纲领 9 份指纹与 VERSION.md 登记一致                 [CMD3_EXIT=0]  data/qa268/cmd3.log

$ git diff --check
  → (空输出)                                            [CMD4_EXIT=0]  data/qa268/cmd4.log
```

### C1 close 交付在场校验（契约用例，全量上下文执行）
```
$ pytest -q orchestrator/v1 tests/test_doc_maintenance_check_dsdev295.py -k '295'
  → 5 passed, 130 deselected in 0.43s                    data/qa268/c1_all295.log
  收集到的 5 个 295 专属用例：
  - test_min_loop_contract.py::test_dsdev295_r1_pass_with_explanatory_fail_block_not_blocked
  - test_min_loop_contract.py::test_dsdev295_r2_real_fail_or_block_verdict_is_blocked
  - test_min_loop_contract.py::test_dsdev295_r3_close_requires_delivery_and_review_evidence
  - test_doc_maintenance_check_dsdev295.py::test_check_ledger_uses_last_round_heading_date_not_body_dates
  - test_doc_maintenance_check_dsdev295.py::test_check_ledger_warns_when_only_body_has_dates
```
实现核验：`orchestrator.py` cmd_sign close 分支（L556-600）先 `find_deliverable(...)`，缺交付 → `close_rejected_no_delivery`；非免复核单再核 R11 报告与 `has_blocking_verdict`；免复核单只豁免复核要求、不豁免交付。缺交付/缺复核/显式 FAIL 均 `move_task(...,'test')` 打回并给明确原因，不进 done。（QA 未跑真实 sign 以免改生产状态，以契约用例 + 代码只读核验为证。）

### C2 sign_gate 结构化判定（QA 自构造反例探针）
```
$ QA 自写探针调用 sign_gate._conclusion_value / has_blocking_verdict   data/qa268/c2_probe.txt
R1_PASS_with_explanatory_FAIL_BLOCK: value='**PASS（放行）**' blocking=False
R1_PASS_value_field:                value='**PASS**'       blocking=False
R1_PASS_then_body_FAIL:             value='PASS'           blocking=False
R2_explicit_FAIL:                   value='**FAIL（数据造假）**' blocking=True
R2_explicit_BLOCK:                  value='BLOCK: gate未过'     blocking=True
R2_FAIL_paren:                      value='**FAIL(...)**'       blocking=True
R3_no_conclusion_but_FAIL_body:     value=''               blocking=False
```
实现核验：`sign_gate.py` L110-149，`_conclusion_value` 仅取约定 `## 结论` 值/段落首行或「结论：」字段；`has_blocking_verdict` 用 `re.match(r"(?:FAIL|BLOCK)(?![A-Za-z0-9_])", value, re.IGNORECASE)` 仅判结论值开头，PASS 后说明性 FAIL/BLOCK、引用、字段名不误拦。交付 §7 R1/R2 表与本探针一致。

### C3 doc_maintenance_check 日期解析（QA 自构造反例探针 + 契约）
```
$ QA 自写探针调用 doc_maintenance_check._last_round_date（Path 传参）  data/qa268/c3_probe.txt
C3_last_round_date    2026-12-11  EXPECT 2026-12-11  ✓
C3_no_heading_date    None        EXPECT None        ✓
C3_fake_heading       None        EXPECT None        ✓
```
实现核验：L113-133 `_last_round_date` 正则 `^##\s+回合\s+\S+\s+·\s+(20\d{2}-\d{2}-\d{2})(?=\s|$)` 只取约定的最后一条回合标题行日期，正文日期/`## 不是回合 …` 伪标题/标题无约定日期均不参与；实跑 doc 脚本台账新鲜度 ✅ OK 与探针一致。

### C4 无行为回退
CMD1 全量 `pytest orchestrator/v1`（135 passed）已覆盖 three_read（077/078/085）、accept 路由、state_map、done_guard、r11_exempt（083）、min_loop 契约（含 K2 PASS 放行 / K2b 缺复核拒绝）等既有关键路径，无跳过；#616 PM-1295 误拦场景由 C2 R1 探针（PASS+说明性 FAIL/BLOCK 不阻断）独立确证仍为放行；R11.1 本报告 mtime 13:53 > 复核单 13:45 > 交付 13:27 > 派单 13:01。

### C5 范围与零越权
```
$ git status --short -- <6 个作用域文件>
 M orchestrator/v1/orchestrator.py
 M orchestrator/v1/sign_gate.py
 M orchestrator/v1/test_sign_gate.py
 M scripts/doc_maintenance_check.py
?? orchestrator/v1/tests/test_min_loop_contract.py
?? tests/test_doc_maintenance_check_dsdev295.py
$ git diff --check → 0
```
与本单交付 §4.1 清单逐项吻合。`web/server.py` 等 152 行改动为 DS-DEV-294 他单（前序已由 DS-QA-266 复核结案）pre-existing；`.bak-2026121x` 为既有备份未改；策略线/库数据/纲领正文/既有结案记录/data 生产取证未改；未 commit/push；未声称已结案。

---

## 二、登记项 / 观察（不阻断）

1. **单独跑 `test_min_loop_contract.py` 报 `No module named 'safeio'`**：pytest 单文件调用的 rootdir/import 路径差异所致；按复核单 §三 全量命令（`pytest -q orchestrator/v1 …`）运行则 135 passed、5 个 295 用例全过。属测试调用方式问题，非交付缺陷（已按 §三 基线口径执行并确证）。
2. **QA 自构造 C2/C3 探针为独立验证**：不采信交付自带 `data/dsdev295/*.log` 的自报结论；QA 自写探针输出落 `data/qa268/c2_probe.txt` 与 `c3_probe.txt`，与交付结论一致。
3. **C1 未跑真实 sign close**：真实 close 会改生产任务状态，QA 全程只读；以契约用例（全量上下文 5 passed）+ 代码只读核验为证，符合「不改生产状态」约束。
4. **三必答**：交付 §1 数据口径声明 / §2 指标来源声明 / §3 未成交未执行记录齐备；QA 以代码/测试实跑复验，不采信自述。

---

## 三、边界声明

- QA 全程不改代码、不改数据、不改交付原文、不改派单/粗评/纲领、不改 `虚拟团队/05-台账.md` / `00-任务闭环索引.md` / `01-任务变更流水.md`、未 commit/push。
- 台账取号由 PM 处理（本回合 QA 不取 PM 号、不改台账/索引/流水）；结案预取 PM-1298 以实际结案回合为准。
- QA 不判结案、不代签 PM close；结论 PASS 供 PM 结案评审对照。

---

*测试/质量 · 2026-12-11 · DS-QA-268 · DS-DEV-295 R11 独立复核 PASS*
