# 复核单｜DS-QA-330（独立复核 DS-DEV-349）· 测试/质量

> **单号**：DS-QA-330 · **被复核单**：DS-DEV-349（#676，状态「待复核」；基线 `f270dc0` → 合入 `1b52e40`）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-21 · **索引**：#676（待复核）· **台账**：PM-1501

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.md`（16:25:53）
- patch：`虚拟团队/流转/patch-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.patch`（MD5 `03ae93e72202bd7fad9eb467c1caa61f`）
- DONE：`orchestrator/v1/sessions/dev/DONE_DS-DEV-349.md`（16:21:03）
- 代码改动：`scripts/doc_maintenance_check.py`（+233/−8，已合入 `1b52e40`）
- 基线：`f270dc0`（patch 基线）
- 复核单号源：DS-QA-330（台账 PM-1501 立项；DS-QA-329 因 DS-DEV-350 撤销占用，取实时水位 330）
- 无专门派单文件说明：本复核以用户点名授权执行，判据从 DS-DEV-349 派单公开验收门槛 + 索引 #676 结案判据重建，**不扩大、不缩小、不自造判据**

## 二、PM 粗评结论（PM-1501，供 R11 参考，不替代独立复核）

**转待复核**——交付件真实、范围仅 `scripts/doc_maintenance_check.py`（+233/−8）+ 台账/索引落盘，R11 适用单（代码改动），按流程独立复核。

## 三、R11 独立复核要点（测试/质量亲跑，不采信 PM 粗评与开发自述）

1. **判据 1：A/B/C 自动分类（正向）**：真实仓复跑 `python3 scripts/doc_maintenance_check.py` 第 4 项 → `A 36｜B 0｜C 112｜U 4`；A 类游离→WARN 并点名（36 条）、C 类 churn→INFO（112 处）、U 类诚实登记（4 条），**A/B/C/U 自动区分生效**。
2. **反例 R1/R2/R3（必核）**：R1（A 类未跟踪→WARN 点名）、R2（B 类机器态泄漏→WARN）、R3（C 类仅→INFO，A/B=0），均沙箱复跑通过。
3. **patch 一致性**：patch MD5 `03ae93e7…` 与交付件声明一致；patch 目标仅 `scripts/doc_maintenance_check.py` 单文件。
4. **全量回归（必跑）**：本单改动无新引入失败（既有基线全绿）。
5. **范围边界**：未改 policy 正文、未改 numbering（6→4 项按语义定位）、未改豁免名单。

## 四、裁定结论

**PASS**——无保留意见（报告 `复核报告-DS-QA-330-独立复评-DS-DEV-349-测试质量.md`）。

## 五、报告边界

- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。
- 若 R11 判 FAIL / 需补证 → 报告写清补证动作清单，PM 回边派单（或补证并入本单）。
- 若 R11 判 PASS_WITH_CAVEAT → PM 结案评审时裁定。
