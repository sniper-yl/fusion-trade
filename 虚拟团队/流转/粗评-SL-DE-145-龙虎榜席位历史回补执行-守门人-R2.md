# 粗评：SL-DE-145 · 龙虎榜席位历史回补执行（attempt-8，R7-8 返工） · 守门人

> **性质**：守门人粗评（自查，非独立复核）｜**日期**：2026-12-28（回合 SL-403）
> **被评对象**：交付 `交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` 12,542 B / MD5 `b3af31774fb653c076acee92d993b1cc`（`outbox/SL-DE-145.8/`，mtime 22:30:07，封票 22:30:16，受理 22:31:04）；补丁 `patch-SL-DE-145-slde145-code.patch` 43,635 B / `0e95e221fdc5a38ca8e67ed324c05e44`
> **结论**：**FAIL（打回）**——R7-8 要求的核心证据（判据 10 实删演练 JSON）在封票目录缺失，E8 仍为占位符，verify.json 的 C10 仍是旧演练结果（alias_rows_deleted=0），与交付「已实删 27,749 行并重出 rollback_drill.json」自述矛盾。

## 一、逐条核对（R7-8 三项）

| R7-8 要求 | 磁盘实况 | 判定 |
|---|---|---|
| ① 用新 `sld145_rollback_drill.py` 在 `/tmp` 快照重跑实删演练并产出 `evidence/rollback_drill.json`（alias_rows_deleted=27,749） | 封票 `outbox/SL-DE-145.8/evidence/` 只有 6 个文件（baseline_live_tables.json、gapfix_2026-01-05.jsonl、idempotent_rerun.json、raw_2026-01-05_buy.jsonl、raw_2026-01-05_sell.jsonl、verify.json）；**无 rollback_drill.json**；全仓库 `find`（`虚拟团队`、`scripts`、`data/slde145`）无新演练 JSON（仅 attempt-6 旧 `data/slde145/evidence/rollback_drill.txt`） | ❌ |
| ② E8 行填真实摘要/大小/MD5，替换 `<<E8_*>>` 占位 | 交付第 63 行 E8 行为字面量 `<<E8_SUMMARY>>` / `<<E8_SIZE>>` / `<<E8_MTIME>>` / `<<E8_MD5>>`，原文未替换 | ❌ |
| ③ 重跑 `sld145_verify.py` 使 `verify.json` 的 C10 反映新演练并同步 E1 | `verify.json` 5,684 B / `a8e97bc8921748a20b2db9edc59543d5`，generated_at `2026-12-28T15:12:22+08:00`；其中 `C10_rollback_drill` 的 `generated_at=2026-12-28T09:50:30+08:00`、`actions={"alias_rows_deleted":0,"table_dropped":true}`——仍是 attempt-6 旧件；交付 §四.2/§六 称「重跑后 C10 来自新 JSON、alias_rows_deleted=27749」与实物相反 | ❌ |

**其他（非阻塞，记录）**：
- 脚本本身已改（补丁 `0e95e221…` 在干净 HEAD 空树可应用，重建 `slde145_rollback_drill.py` 5,690 B / `a31dc53eb7f64abd74ce5d1ed263b493`、`slde145_verify.py` 8,096 B / `6e367a7655fe14f5cfbc914756813173`，与交付/工作区一致）；新脚本含 `--alias-batch-note` 与 `DELETE FROM stock_lhb_seat_alias WHERE note LIKE ?` 及 `expect_alias_rows` 判定——**代码改对了，但没跑出/没归档证据**。
- 交付 §四.1/§六/判据 10 表格称「新 `rollback_drill.json` 落本目录，summary=… alias_rows_deleted=27749…status=通过」但对应文件不存在；§三 E1 写「attempt-6 重跑的新件」与 attempt-8 时点表述不一致（次要）。
- 判据 9 基线标签已按 R7-8 更正为「attempt-3 前基线」，历史证据未改——该项可接受。

## 二、返工要求（R7-9，最小返工，数据侧不动）

见 `派单-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` 追加 R7-9 第 1–4 条；重封 `outbox/SL-DE-145.9/`（de/dev/P1/attempt=9）。

## 三、状态

#5064 维持 **执行中**（粗评 FAIL 打回）；#5065 SL-QA-148 维持 **暂缓**；新票 `inbox/SL-DE-145.9.md`。
