# 派单 · SL-QA-148 · 独立复核 SL-DE-145 龙虎榜席位历史回补执行 · 测试质量

> **单号** SL-QA-148｜**索引** #5065｜**派单** 策略线守门人（2026-12-29，回合 SL-408）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改现役表、不重抓外部源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-145（#5064，数据工程，attempt-10）｜**台账** SL-408｜**票** `_queue/inbox/SL-QA-148.1.md`

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-148`（票 `_queue/inbox/SL-QA-148.1.md`，领票后核对 attempt=1）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-145.10/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（13,830 B / MD5 `130194ac45d0bcde229b09e95f227a5d`；主仓 `流转/` 同稿）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-145.10/粗评-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（R3，5,422 B / MD5 `c5ee7390fc512dfeb36c66e985b9a047`；**粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原件（含 R7-9）**：`虚拟团队/流转/派单-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`；**回执**：`_queue/outbox/SL-DE-145.10/DONE_SL-DE-145.md`（stage=dev / status=done / attempt=10）；**patch**：`outbox/SL-DE-145.10/patch-SL-DE-145-slde145-code.patch`（43,635 B / `0e95e221fdc5a38ca8e67ed324c05e44`）；**证据**：`outbox/SL-DE-145.10/evidence/` 7 件；
5. **边界**：只读复核，零写生产库（只准 `file:...?mode=ro&immutable=1`）；回滚/幂等复跑只准在 `/tmp` 临时快照；禁改派单/交付/台账/索引/纲领；禁代写守门人/PM 产出；不消耗 R3。

## §二 复核范围

- 被复核对象：attempt-10（R7-9 最小返工后的重新交付），含交付件、7 份 evidence、patch 与空树重建后的 `scripts/slde145/` 6 脚本（`sld145_common.py` 2,836/`1035b84e…`、`sld145_fetch.py` 10,034/`75b7ee39…`、`sld145_gap_fix.py` 5,734/`60af42bf…`、`sld145_idempotent.py` 4,022/`a60d7086…`、`sld145_rollback_drill.py` 5,690/`a31dc53e…`、`sld145_verify.py` 13,101/`6e367a76…`）。
- 前轮 FAIL（attempt-8）打回项即 R7-9，重点核销四项：回滚演练 JSON 归档、E8 填实数、verify 重跑（C10 `alias_rows_deleted=27749`）、patch 可应用。
- 遗留 CAVEAT（SL-AR-041 已裁定，不重议）：pseudo-null uid 8,484 行（机构专用）、2026-01-05 缺口 16 行补修、O-4/O-5/O-6。
- **异常件声明**：`outbox/SL-DE-145.10/复核报告-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`（4,631 B / `26f07b8525af79f94cc9ae78ac4be4c8`，00:59，不在 accepted_manifest、无票无派单）**不是 R11 产出、不得采信**；其自称「测试质量独立复核 PASS」及「主文档 4,5xx B」占位表述均无效。R11 须独立另写报告，并在报告中登记该件处置。

## §三 必核项（逐项给证据/命令/结论）

1. **输入校验**：交付/patch/7 evidence/粗评逐件 size+MD5 复算；`check_delivery` 9/9；accepted manifest 仅 2 件（交付+patch）；DONE stage=dev。
2. **补丁重放**：`git archive HEAD` 空树 `git apply --check` + `git apply`；重建 6 脚本 MD5 与上表一致。
3. **R7-9 核销**：① `evidence/rollback_drill.json`（1,587 B / `e33ed578…`）字段与 `status=通过`、`quick_check=ok`；② E8 行（交付第 54 行）与 JSON 一致、全件无 `<<>>` 占位；③ `verify.json`（5,751 B / `07325623…`，00:52:30）`C10_rollback_drill` 含 `alias_rows_deleted=27749`、`table_dropped=true`、`new_table_absent_after=true`、`live_tables_unchanged=true`；④ patch 指纹 `0e95e221…`。
4. **生产库只读实测**（`mode=ro&immutable=1`）：`stock_lhb_seat_history` 2,561,462 行 / 5,155 日 / 2005-01-19~2026-12-25；`stock_lhb_seat_alias` 27,749 行全 `note='SL-DE-145 machine identity'`；现役表 9,418 / 27,749 / 259,432；`seat_uid IS NULL/空` 8,484 行；与 `verify.json` C1–C11 一致。
5. **回滚演练独立复跑**：用重建的 `sld145_rollback_drill.py`（`--alias-batch-note 'SL-DE-145%' --expect-alias-rows 27749`）在 `/tmp` 一致快照重跑（禁触生产库），核验 `actions`（deleted 27,749→after 0、dropped true）、`quick_check=ok`、`live_tables_unchanged=true`、快照目录自动清理；或说明不复跑原因并给替代核验。
6. **幂等独立复跑**：`sld145_idempotent.py --year 2024`（/tmp 快照或只读）对拍 `evidence/idempotent_rerun.json`：186,537 行不变、canonical_md5 `1bba9231…` 前后同、amount_sample 200 不变。
7. **11 条验收判据逐条复核**（派单 §五，1–11）：覆盖率、行数对账、uid 唯一性、伪码处置、as_of 正确率、多原因完整性、未归一占比 ≤0.5%、别名表流程、零写现役表、可回滚、幂等重跑；重点抽核 4/7/8。
8. **异常件与文档核验**：确认交付 §六「QA 复核：`复核-SL-DE-145-…`」与实际文件名/流程不符，登记为 P 项（不阻断）；确认交付首屏/三必答/E 矩阵七列合规。
9. **红线**：R1–R12 + R11.1 + C1–C8；不写库、不造数、不改历史行；确认复权第三口径未引入（本单不涉复权，N/A 也须写明）。

## §四 产出与回执

- 复核报告：`outbox/SL-QA-148.1/复核报告-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`，首行 `# 复核报告：SL-QA-148`，含独立性声明、三必答声明、必核项逐条结果、Evidence Matrix 七列（产物路径/size/mtime/MD5）、结论 **PASS / PASS_WITH_CAVEAT / FAIL**（FAIL 须给可复现缺陷编号与最小返工项）。
- 同稿复制 `虚拟团队/流转/复核报告-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`，证据件（E1…En）存 `虚拟团队/流转/_evidence/SL-QA-148/`。
- 回执：`DONE_SL-QA-148.md`（stage=check / status=done / attempt=1）随复核报告一起封票。
- 禁止写库/改代码/改他人产出；不代写守门人粗评/结案评审。
