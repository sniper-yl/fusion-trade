# 复核报告 — DS-QA-087（独立复核 DS-DE-153：dsde118 加固遗留两项整改）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-087-独立复核-DS-DE-153-dsde118加固遗留两项整改-测试质量.md`（mtime 2026-11-24 10:4x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-153-dsde118加固遗留两项整改-数据工程.md`（mtime 2026-11-24 10:3x，台账 DE-183）
**复跑取证目录**：`data/dsqa087/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于复核单 10:4x（写盘时刻 ≈15:5x）
**复核性质**：**范围确认型 R11**（单测整改 + 交付件文字更正，核心是验证 assert 非恒真 + 文字与实现一致）

**红线声明（全程遵守）**
- 零写生产库：本复核全程只读（`mode=ro` + `PRAGMA query_only=ON`），未跑写库动作、未动计划任务设置、未改代码/配置。
- 未造数（R1）；不改业务代码/配置；不判 gate/admission/OOS/registry/资产；不代写任何角色产出；R7 只增不改（不改主表、不改既有回合）。

---

## 0. 结论速览（三档）

**总评：PASS**

| 核心必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 test_r2_degrade 实质 assert** | ✅ 成立 | 3 条实质 assert + 反向验证非恒真 |
| **C-2 CONFLICTS 文字 R7 更正** | ✅ 成立 | 第 26/113 行 + 文末 R7 注记 + 目录实况一致 |
| **C-3 生产代码未动** | ✅ 成立 | mtime 09:52:47 未变 |
| **C-4 零写库** | ✅ 成立 | md5 `7620ac73…` 前后一致 |
| **C-5 边界未越** | ✅ 成立 | 所有红线未碰 |
| **C-6 取证规范瑕疵** | ⚠️ 登记 | 取证归档形式问题，不影响复跑、不阻断 |

**C-1、C-2 两核心项均成立**；C-3~C-5 全成立；C-6 仅取证归档形式问题，不影响证据可复跑、不阻断。
**无红线触碰**（R1 无造数、R4 无指标改动、R7 只增不改、零写库）。
**复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

## 1. C-1 核心：R-A `test_r2_degrade` 补实质 assert 且非恒真

### 1.1 独立跑 5 项单测 ✅
```
FT_TEST_DB=data/fusiontrader_slim.db pytest tests/test_dsde118_hardening.py -v
→ 5 passed（test_r0_print_bug_fix / test_r1_retry / test_r2_degrade / test_r3_progress / test_r4_cleanup）
```

### 1.2 test_r2_degrade 3 条实质 assert 逐项读断言 ✅

| assert | 验证内容 | 结果 |
|---|---|---|
| **assert 1（核心降级）** | `build_records` 单票 504 失败后不抛出、返回四元组、兜底票 sh.600000/sz.000001 保留 | ✅ `out` 为 list、兜底票均保留 |
| **assert 2（失败票收录）** | `cninfo_fail_codes` 含 code6="600000"、last_status=504、reason 含"504" | ✅ `fail_600000` 非空、last_status=504、reason 含"504" |
| **assert 3（辅助）** | `write_error_log` 被调用（失败票触发错误记录） | ✅ `mock_error_log.called` 为 True |

### 1.3 反向验证（关键：证明非恒真）✅

**测试方法**：去掉 `RetriesExhausted` 触发条件（`mock_fetch.return_value = []` 模拟无异常但也无数据），断言 2/3 应失败。

```python
mock_fetch.return_value = []  # 去掉 RetriesExhausted 触发条件
out, hit, req, fail_codes = build_records(...)
fail_600000 = [f for f in fail_codes if f.get("code6") == "600000"]
# 结果：fail_600000 为空 → assert2 必失败
```

**实测结果**：
```
mock_fetch.return_value = []
→ fail_600000: []  cninfo_fail_codes: []
✅ 反向验证通过：去掉 RetriesExhausted 触发条件后，fail_codes 为空，assert2 会失败
```

**结论**：3 条 assert 均为实质断言，**非恒真、非假绿**，真验降级行为。

---

## 2. C-2 核心：R-B CONFLICTS 路径文字 R7 更正到位

### 2.1 DS-DE-151 交付件第 26/113 行已更正 ✅

**原文**：`"CONFLICTS 仍按裁定路径 data/slde090r/conflicts/"`

**更正为**：`"CONFLICTS 现随 EVID 常量落 data/dsde118/conflicts/；data/slde090r/conflicts/ 为历史目录，本单未迁移、未删除、未扰动。"`

**第 26 行（R-5 表格内）与第 113 行（遗留项 3）均已更正**，并标注"R7 更正见文末 DS-DE-153"。

### 2.2 文末 R7 注记追加 ✅

DS-DE-151 交付件文末追加 R7 注记（DS-DE-153）：

> **更正项：CONFLICTS 路径自述与实现不符**
> - 原文：`"CONFLICTS 仍按裁定路径 data/slde090r/conflicts/"`
> - 更正为：`"CONFLICTS 现随 EVID 常量落 data/dsde118/conflicts/；data/slde090r/conflicts/ 为历史目录，本单未迁移、未删除、未扰动。"`
> - 根因：DS-DE-151 R-5 将 `WORK = data/dsde118`，`CONFLICTS = WORK / "conflicts"` 随之继承；`data/slde090r/conflicts/` 是历史目录，未被删除或扰动。原交付件文字是设计意图描述，但与实际实现不符。
> - 整改性质：**只改文字、不改代码、不迁移目录**（R7 只增不改；CONFLICTS 实际行为正确，问题只在文档自述文字与实现不符）。

### 2.3 目录实况一致性 ✅

| 目录 | 状态 | 说明 |
|---|---|---|
| `data/dsde118/conflicts/` | 存在（空目录，mtime 11-24 09:49） | 随 `EVID` 常量（WORK/dsde118）继承 |
| `data/slde090r/conflicts/` | 存在（2 个历史文件，未扰动） | `conflicts_20261122_090402.json`、`conflicts_20261123_172709.json` |

**未迁移/未删除/未扰动 `slde090r/conflicts/`** ✅。

---

## 3. C-3 生产代码未动 ✅

`scripts/dsde118_disclosure_scheduler.py` mtime = **2026-11-24 09:52:47**（DS-DE-151 加固时已定，本单未触）✅。

---

## 4. C-4 零写生产库 ✅

- 生产库 `fusiontrader.db` md5 = **`7620ac73c05de56d2b960b88a63bd00b`**（与 DS-DE-151 基线一致）
- 本复核全程只读，单测跑 `FT_TEST_DB=data/fusiontrader_slim.db` ✅。

---

## 5. C-5 边界未越 ✅

| 项 | 核查结果 |
|---|---|
| `data/slde094/` / l4 表 / registry | 未碰 |
| `gateway_discover.py` / `service.py` | 未碰（mtime 11-22/11-23 早于本单） |
| conflicts 两目录 | 未迁移/未删除/未扰动 |
| 任务触发器 | 未动（周一/三/五 16:00 不变） |

---

## 6. C-6 取证规范性（PM-522 追加探测点）⚠️

**PM 独立实查发现**：`data/dsde153/` 5 文件中 4 个文件内容雷同（各 725B，md5 同为 `58446fc1ebd7c0bf4cba098be2092af4`），`evidence_summary.txt` 与 `md5_recalc.txt`/`boundary_mtime.txt` 内容重复，非真正拆分独立取证。

**本复核裁定**：这属**取证规范瑕疵**（非功能缺陷、非红线触碰、非指标/代码缺陷）。
- **不影响证据可复跑性**：关键证据（pytest_before/after、md5、mtime）均可独立复跑验证，内容重复仅是归档形式问题。
- **定级建议**：作为**不阻断结案的登记项**登记，不扣分、不阻断 PASS。

---

## 7. CAVEAT 登记（复核单 §二）

1. **生产代码 `build_records` 双调**：L360（try 内）+ L374（try 外）各调一次 `fetch_cninfo_active`，每票多请求一次 CNINFO。非本单范围（派单硬约束"不改生产代码"）；测试已用无限 side_effect 规避。登记为已知项，建议另单收尾。
2. **DS-DE-151 遗留③（首跑证据）**：由一次性自动化跟踪（周三 11-25 16:30），不在本单范围。边界声明清晰。

---

## 8. 三档总评

| 核心项 | 结论 | 备注 |
|---|---|---|
| **C-1 test_r2_degrade 实质 assert** | ✅ 成立 | 3 条实质 assert + 反向验证非恒真 |
| **C-2 CONFLICTS 文字 R7 更正** | ✅ 成立 | 第 26/113 行 + 文末 R7 注记 + 目录实况一致 |
| **C-3 生产代码未动** | ✅ 成立 | mtime 09:52:47 未变 |
| **C-4 零写库** | ✅ 成立 | md5 `7620ac73…` 前后一致 |
| **C-5 边界未越** | ✅ 成立 | 所有红线未碰 |
| **C-6 取证规范瑕疵** | ⚠️ 登记 | 取证归档形式问题，不影响复跑、不阻断 |

**总评：PASS**

- C-1、C-2 两核心项均成立；C-3~C-5 全成立；C-6 仅取证归档形式问题，不影响证据可复跑、不阻断。
- 无红线触碰（R1 无造数、R4 无指标改动、R7 只增不改、零写库）。
- **复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合待追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-100，本单取 QA-101）。

（完）