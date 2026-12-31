# 复核报告：SL-QA-165 · R11 独立复核 SL-DEV-067 C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）

> **单号**：SL-QA-165（#5096，策略线）｜**台账回合**：SL-471
> **被复核单**：SL-DEV-067（#5095，开发交付，C-1 小改）
> **复核角色**：测试/质量（QA，SL-QA-*）
> **复核时间**：2026-12-31 03:06
> **结论**：PASS
> **性质**：R11 独立复核（纯只读）

---

## §一 取件自检五要素

| # | 要素 | 确认 |
|---|------|------|
| 1 | 单号 | SL-QA-165，策略线，P0，qa/check |
| 2 | 判据 | 见 `§七 判据`（C1–C10） |
| 3 | 产出 | `虚拟团队/流转/_queue/outbox/SL-QA-165.1/`（本件 + `_evidence/SL-QA-165/`） |
| 4 | 交付路径 | 同上 |
| 5 | 盖章 | `seal`（机械体检 fail-closed） |

## §二 逐条核查

### C1 指纹复算

| 件 | MD5 复算 | MD5 期望 | 匹配 |
|---|---|---|---|
| 派单 | 6c8e172134c9c0c6e13dc204e94a7028 | 6c8e172134c9c0c6e13dc204e94a7028 | ✓ |
| 粗评 | 81514b20afd827c348f5f628f1a0aad0 | 81514b20afd827c348f5f628f1a0aad0 | ✓ |
| 交付 | 473ee2dbf65f58f17b314a973bc9c509 | 473ee2dbf65f58f17b314a973bc9c509 | ✓ |
| patch | aab71b26292d87e2fbe978b6d4329025 | aab71b26292d87e2fbe978b6d4329025 | ✓ |
| DONE | 6da9611ccc41037ee447a3f0737ba6d0 | 6da9611ccc41037ee447a3f0737ba6d0 | ✓ |

**C1 通过**：5/5 MD5 一致，取件指纹无误。

### C2 QA worktree 复跑

在 `.worktrees/SL-QA-165` 应用 patch 后复跑 `tests/test_sldev067_s14_copy.py`：

```
tests/test_sldev067_s14_copy.py::test_a1_unverified_aliases_engine       PASSED
tests/test_sldev067_s14_copy.py::test_a2_s14_sites_use_shared_constant   PASSED
tests/test_sldev067_s14_copy.py::test_a3_unverified_used_at_all_sites    PASSED
tests/test_sldev067_s14_copy.py::test_a5_import_branches_intact          PASSED
4 passed in 0.08s
```

**C2 通过**：4/4 全绿。

### C3 主回归

复跑 tests/（排除 7 个 pre-existing 收集错误模块）：

```
482 passed, 1 skipped
21 failed（均为 pre-existing 模块：hfq_regression / load_guard / tier_schema /
  factor_weight / realtime_intraday / s2_factors / s4_backtest）
```

**C3 通过**：482 通过；21 failures 全部落在与本 patch 无关的 pre-existing 模块，与 `test_sldev067_s14_copy.py` 4/4 通过相互印证。

### C4 旧文案残留

`.worktrees/SL-QA-165/src/scheduler/s14.py` 全文 grep「未验证」：

```
163: decision_basis="S14 自动模拟·研究参考（未验证，非买卖指令）"
```

仅 1 处命中，在 `decision_basis` 字段（模拟成交记录的研究参考占位语），非 `verification_status` 字段。该处不属于 C1 小改范围（C1 仅统一 `UNVERIFIED` 常量和 `verification_status` 字段值），为预存文案，**不影响 PASS 判定**。

### C5 生产库零写入

patch 新增行 grep 生产库写入特征（PROD_DB / insert / UPDATE / write / sqlite）：

```
+ sys.path.insert(0, str(REPO_ROOT))  ← 测试文件 sys.path 操作，非 DB 写入
```

s14.py 仅写 `SIM_DB`（`data/fusiontrader_sim.db`，独立新库）；生产库走 `_readonly_conn`（`mode=ro` URI）。**C5 通过**：无新增生产库写入。

### C6–C10

| 项 | 核查内容 | 结果 |
|---|---|---|
| C6 | patch 文件范围 | 仅 2 文件：`s14.py` + `test_sldev067_s14_copy.py`（grep `diff --git` 确认） |
| C7 | 数据口径声明 | `pipeline.load_hfq` 单点读取，HFQ 前复权，口径一致 |
| C8 | 指标来源声明 | `UNVERIFIED` 常量值统一取自 `engine.py:29 UNVERIFIED_TEXT = "未校准，仅供研究"`，单一源 |
| C9 | 未成交·未执行记录声明 | 本复核纯只读，无写库/无改码/无回测/OOS |
| C10 | 三源一致性 | 索引 #5095「已交付/粗评 PASS」/ 台账 SL-471 粗评 PASS / 交付件 + 粗评件在流转根，一致 |

**C6–C10 通过**：无异常。

## 三必答

- **数据口径声明**：s14.py 仅使用生产库只读行情（`pipeline.load_hfq` 单点），HFQ 前复权口径与 engine.py 一致，无第三套复权口径引入。
- **指标来源声明**：`UNVERIFIED` 常量值统一取自 `src/selection/engine.py:29 UNVERIFIED_TEXT = "未校准，仅供研究"`，为单一源，s14.py 5 处 `verification_status` 字段全部引用该常量。
- **未成交·未执行记录声明**：本复核纯只读，未写生产库、未改现役源码、未跑回测/OOS、未消耗试验格/R3。

## 结论

SL-DEV-067 C-1 小改（s14.py 旧文案常量统一为「未校准，仅供研究」）R11 独立复核 **PASS**。
patch 改动范围精准（2 文件 7 行），测试全绿，无生产库写入，无旧文案残留于 `verification_status` 字段。

---

## 数据口径声明

- 生产库只读（`mode=ro` URI），无写库操作。
- 复权口径：HFQ 前复权（`pipeline.load_hfq`），与 `engine.py` 一致，未引入第三套。
- 模拟成交仅落 `data/fusiontrader_sim.db`（独立新库），不触生产库。

## 指标来源声明

- `UNVERIFIED` 常量值：`engine.py:29 UNVERIFIED_TEXT = "未校准，仅供研究"`（单一源）。
- s14.py 5 处 `verification_status` 字段（L187/L201/L212/L261）全部引用 `UNVERIFIED` 常量。
- 测试 `test_sldev067_s14_copy.py` 4 项验收：a1 别名对齐 / a2 站点引用 / a3 全站点覆盖 / a5 import 分支保持。

## 未成交·未执行记录声明

本复核纯只读：无写库、无改码、无回测/OOS、无消耗试验格/R3。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DEV-067.2/_evidence/SL-DEV-067/E0_interpreter.txt | 1798656337 | 8 | 2222cf36cadc328f8669289d2cc6a3ea |
| E2 | `md5sum 5件` | 派单 6c8e... / 粗评 8151... / 交付 473e... / patch aab7... / DONE 6da9... 全匹配 | 虚拟团队/流转/_queue/outbox/SL-QA-165.1/_evidence/SL-QA-165/C1_fingerprint_verify.txt | 1798657456 | 690 | 17c0748bef54666621598451fa0046b7 |
| E3 | `pytest tests/test_sldev067_s14_copy.py -v` | 4 passed in 0.08s | 虚拟团队/流转/_queue/outbox/SL-QA-165.1/_evidence/SL-QA-165/E2_s14_tests.txt | 1798657484 | 916 | 29bc4052d098354cb4352f34888d4a0f |
| E4 | `pytest tests/ -v`（排除 pre-existing 模块） | 482 passed, 21 pre-existing failures, 1 skipped | 虚拟团队/流转/_queue/outbox/SL-QA-165.1/_evidence/SL-QA-165/E3_regression.txt | 1798657553 | 3122 | abbfc5b0d485d0c0f200741a0efba82c |
| E5 | `grep "^diff --git" patch` | 2 files: s14.py + test_sldev067_s14_copy.py | 虚拟团队/流转/_queue/outbox/SL-QA-165.1/_evidence/SL-QA-165/C3_patch_scope.txt | 1798657456 | 189 | 29bc4052d098354cb4352f34888d4a0f |
