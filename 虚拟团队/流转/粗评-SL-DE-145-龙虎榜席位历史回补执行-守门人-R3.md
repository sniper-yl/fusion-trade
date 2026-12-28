# 粗评：SL-DE-145 · 龙虎榜席位历史回补执行（attempt-10 · R7-9 返工） · 守门人

> **单号**：SL-DE-145（#5064，策略线·数据工程）｜**回合**：SL-408｜**日期**：2026-12-29｜**性质**：守门人粗评（自查，非独立复核；R11 仍由测试/质量独立执行）
> **被评件**：`outbox/SL-DE-145.10/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` 13,830 B / MD5 `130194ac45d0bcde229b09e95f227a5d`（封票 01:01:09，受理 01:01；DONE 251 B / stage=dev / status=done；受理 manifest 2 件：交付 + patch）
> **上游**：派单 `派单-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（含 R7-9）；上一轮粗评 `粗评-SL-DE-145-龙虎榜席位历史回补执行-守门人-R2.md`（attempt-8 FAIL）
> **结论**：**PASS_WITH_CAVEAT**（R7-9 四项全部核销，放行 R11）

## 一、受理检查

- `check_delivery`（de/attempt=10/stage=dev）**9/9 通过**；票面 dev/回执 dev 一致（stage=dev）。
- 交付首行 `# 交付：SL-DE-145`，三必答声明齐全（§一/二/三），无占位符（全件 `<<…>>` = 0）。
- 证据矩阵 9 行（E1–E9）七列齐全，逐行与盘上文件 size/mtime/MD5 复算一致。

## 二、R7-9 四项核销

1. **判据 10 回滚演练实跑并归档 ✅**：`evidence/rollback_drill.json` 1,587 B / `e33ed578fd5428ddb75347b6917e4f9e`（mtime 1798476704，generated_at `2026-12-29T00:51:44+08:00`）；`status=通过`、`quick_check=ok`；`actions`: alias_batch_note `SL-DE-145%`、`alias_rows_before=27749 → alias_rows_deleted=27749 → alias_rows_after=0`、`table_dropped=true`；`new_table_absent_after=true`、`live_tables_unchanged=true`（/tmp 快照演练，生产库只读）。
2. **E8 填实数 ✅**：交付第 54 行 E8 摘要 = `status=通过；alias_rows_before=27749→deleted=27749→after=0；table_dropped=true；new_table_absent_after=true；live_tables_unchanged=true；quick_check=ok`，路径/mtime `1798476704`/size `1587`/MD5 `e33ed578…` 与 JSON/盘上一致；原 `<<E8_SUMMARY>>…` 占位全消。
3. **verify.json 重跑 ✅**：`evidence/verify.json` 5,751 B / `07325623233ddc9eb88f9cfbf9c3cb8e`，`generated_at=2026-12-29T00:52:30+08:00`；`C10_rollback_drill` 嵌入回滚件且字段吻合（`deleted=27749`、`table_dropped=true`、`absent_after=true`、`live_unchanged=true`、`quick_check=ok`、`status=通过`、`generated_at=00:51:44`）；`C11_idempotent` 2024 年 186,537→186,537 行、canonical_md5 前后同 `1bba9231…`、amount_sample 200 不变；`C3_total` 2,561,462 行 / 5,155 日 / 2005-01-19~2026-12-25；`C8_alias` 27,749 行（identity/high/machine，缺证 0）。
4. **patch 可应用 ✅**：`patch-SL-DE-145-slde145-code.patch` 43,635 B / `0e95e221fdc5a38ca8e67ed324c05e44`；`git archive HEAD | tar -x` 空树 `git apply --check` 通过、`git apply` 通过，重建 6 脚本与工作区逐字节一致：
   `sld145_common.py` 2,836 / `1035b84e…`、`sld145_fetch.py` 10,034 / `75b7ee39…`、`sld145_gap_fix.py` 5,734 / `60af42bf…`、`sld145_idempotent.py` 4,022 / `a60d7086…`、`sld145_rollback_drill.py` 5,690 / `a31dc53e…`、`sld145_verify.py` 13,101 / `6e367a76…`。

## 三、守门人独立只读核对（生产库 `mode=ro&immutable=1`）

- `stock_lhb_seat_history`：2,561,462 行 / 5,155 日 / min 2005-01-19 / max 2026-12-25（与 C3 一致）。
- `stock_lhb_seat_alias`：27,749 行，全部 `note='SL-DE-145 machine identity'`（与 C8 一致）。
- 现役表：`stock_lhb_seat` 9,418 / `stock_lhb_seat_alias` 27,749 / `stock_lhb_detail` 259,432（与 C9/baseline 一致）。
- `seat_uid IS NULL 或空` 8,484 行（与 C4 pseudo-null 一致，机构专用席位口径，SL-AR-041 已裁定）。
- 证据文件实算：gapfix 775 / `28f4e5dc…`、raw_buy 248,502 / `14eb4eea…`、raw_sell 248,744 / `0c0b5750…`、idempotent_rerun 623 / `ca000fa2…`、baseline 487 / `7a817c5f…`，与矩阵一致。

## 四、缺陷与注意项（不阻断 R11）

- **P-1（流程瑕疵，必记录）**：`outbox/SL-DE-145.10/` 内混入 `复核报告-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`（4,631 B / `26f07b8525af79f94cc9ae78ac4be4c8`，mtime 00:59，**不在 accepted_manifest**，无票 `SL-QA-148` 仍为暂缓、无派单）。该件自称「测试质量 R11 独立复核 PASS」，但含「主文档 4,5xx B」占位式表述，且无流程凭据 → **守门人不采信，不作为 R11 结论**；交付 §六 把它列为「QA 复核」且文件名少「报告」二字（`复核-SL-DE-145-…`），与首屏「未代写他角色产出」声明不符。R11 必须独立重跑并在报告中记录该件处置（引用/忽略/要求移除）。
- **P-2（轻微）**：矩阵 E1/E3 为「非文件产物」行，其 mtime/size/MD5 复用了 `rollback_drill.json` 指纹（行内已注「非文件产物」）；不阻断，R11 抽核即可。
- **CAVEAT 继承（不阻断）**：pseudo-null uid 8,484 行（机构席位，0.33%）；2026-01-05 缺口修复 16 行（buy+14/sell+2）；O-4 VACUUM 排期、O-5 meta 1,136 日缺口（仅 2023 前旧日）、O-6 alias 人工确认行后续。

## 五、结论与后续

**PASS_WITH_CAVEAT** → 放行 R11（SL-QA-148）：#5064 SL-DE-145 执行中→**待复核**；#5065 SL-QA-148 暂缓→**已派发**（派单件 + 票 `inbox/SL-QA-148.1.md`）。结案评审待 R11 报告返回后进行。
