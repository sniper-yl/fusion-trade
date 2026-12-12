# 粗评：DS-DEV-303 · 证据闸门硬校验（PM 亲跑）

> **单号**：DS-DEV-303｜**索引**：#627｜**回合**：PM-1332｜**日期**：2026-12-12
> **粗评依据**：05 §四 真实性硬规则（不采信提交方自述）+ 05 §十.3（无自跑证据＝未验证）
> **结论**：**FAIL → 打回开发（返工）**，不得签字、不得 close、不得入库。

## 一、亲跑证据（PM 本机，沙箱 /tmp，未在仓库内跑 v1 整套，PM-1136）

环境：仓库自带 `.venv/bin/python`（Python 3.14.10），`cp -r orchestrator/v1 <沙箱>/v1` 后跑 `pytest -q tests/`。

| 跑次 | 内容 | 结果 |
|---|---|---|
| 基线 | HEAD 版 `sign_gate.py` + `orchestrator.py`（git show HEAD 覆盖回原版） | **9 failed, 84 passed, 6 subtests passed** |
| 改后 run1 | 当前工作区两文件 | **18 failed, 77 passed, 4 subtests** |
| 改后 run2 | 当前工作区两文件 | **18 failed, 77 passed, 4 subtests** |
| 改后 run3（差分用） | 当前工作区两文件 | **16 failed** |

失败集差分（改后 vs 基线）新增失败含：
- `test_min_loop_contract.py::TestMinLoop::test_dsdev295_r1_pass_with_explanatory_fail_block_not_blocked`
- `test_min_loop_contract.py::TestMinLoop::test_dsdev295_r3_close_requires_delivery_and_review_evidence`
- `test_min_loop_contract.py::TestMinLoop::test_k4_accept_advances_step_order`
- `test_r11_exempt_channel_083.py::TestJ1ExemptChannel::test_ar_segment_exempt_with_keyword`
- `test_r11_exempt_channel_083.py::TestJ1ExemptChannel::test_ar_segment_requires_keyword`
- `test_r11_exempt_channel_083.py::TestJ1ExemptChannel::test_exempt_keyword_goes_straight_to_test_review_then_close`
- `test_r11_exempt_channel_083.py::TestJ2NoRegression::test_no_keyword_keeps_old_path`
- （另含 three_read 相关若干）

## 二、硬缺陷（逐条可复现）

1. **P0 · NameError：函数被调用但未定义**
   - 实据：`orchestrator/v1/orchestrator.py:598` 调用 `validate_evidence_matrix(deliverable)`；
     `grep -rn "def validate_evidence_matrix" orchestrator/v1/` **零命中**；
     `.venv/bin/python -c "import orchestrator; hasattr(orchestrator,'validate_evidence_matrix')"` → **False**。
   - 报错原文：`NameError: name 'validate_evidence_matrix' is not defined`（orchestrator.py:598）。
   - 判定：代码不可运行，E1 不成立（不是「非死代码」，是「无法执行」）。

2. **P0 · sign_gate L145 检查仍误拒合规交付件（回归）**
   - 实据：6 处失败明确报 `证据缺口(L145): 未成交未执行记录；→ 打回 dev（派单 §三 E5）`
     （如 `⛔ DS-AR-903: 受理检查不过（交付-DS-AR-903-x.md）：证据缺口(L145)…`、
      `⛔ DS-QA-901: 受理检查不过（交付-DS-QA-901-x.md）：证据缺口(L145)…`）。
   - 根因：`ACCEPT_REQUIRED_MARKERS` 只要 `未成交`，而 L145 追加检查要求 `未成交未执行记录`（或其两种变体），
     只写 `未成交` 的既有 fixture 被追加第四条 fails → 破坏了既有语义。
   - 判定：E5「全量单测绿/不劣于基线」不达标（基线 9 → 改后 16~18）。

3. **P1 · 交付件未导出 PM 主仓（未导出=未交付）**
   - 实据：`find` 流转区仅见 `复核报告-DS-QA-278-…`，无 DS-DEV-303 的交付件（也无粗评件/派单件）。
   - 依据：05 §一 2/3/6（未导出到 PM 可读落点 = 未交付给 PM，不得粗评/签字/close/入库）。
   - 本粗评仅依据仓库内可读代码作出，交付件缺失本身即不通过项。

4. **P2 · E3 / E4 未兑现**
   - E3：行号/符号可定位校验无实现代码可考；
   - E4：`exempt_mtime` 参数无调用点传入，不生效。

## 三、打回要求（返工单只补未过项）

- 修复 ①：在 `orchestrator.py` 内**定义** `validate_evidence_matrix(path, exempt_mtime=None) -> (bool, list)`，并在 close/sign 路径调用；确保 `import orchestrator` 后该符号存在。
- 修复 ②：sign_gate 的 L145 检查必须**不增加既有用例的 fails 条数**；以「基线失败集不扩大」为验收（基线 9 failed 保持不变，不得新增）。
- 修复 ③：交付件导出 PM 主仓 `虚拟团队/流转/交付-DS-DEV-303-证据闸门硬校验-开发.md`，首行 `# 交付：DS-DEV-303`，附 patch、`git diff --stat`、沙箱单测原始输出（基线 vs 改后）、每文件 path/mtime/size/MD5。
- 已过的口径禁改禁重做（若后续复核对本单其他项已判过）。

## 四、亲跑未覆盖/保留项
- 线上 8788 渲染：本单非 UI 单，不适用。
- 全量单测在仓库内实跑：按 PM-1136 红线禁止，本次以 /tmp 沙箱代替。
