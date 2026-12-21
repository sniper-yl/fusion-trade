---
task_id: SL-AR-031
stage: ar
role: architect
---

# DONE · SL-AR-031 · OOS 正式行使变体（OFFICIAL 模式）准备（架构）

> **单号**：SL-AR-031　**索引**：#5021
> **台账回合**：SL-314（派单）/ AR-081（交付）/ SL-316（第二次打回）
> **派发角色**：守门人　**承接角色**：架构　**派发时间**：2026-12-18
> **性质**：#409 SL-AR-006-OOS-FULL-R 正式行使的内前置件——备 OFFICIAL 行使入口，不执行正式判定、不消耗 R3、不写库、不改 #409。
> **R11**：必派（代码改动），预取 SL-QA-123。

## 交付件

`虚拟团队/流转/交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md`

## 改动面

- `data/sl-ar006/run_sl_ar006_oos_full_r.py`（TRIAL 重建脚本 → 加法式增 OFFICIAL 行使入口）：
  - `EXIT_OFFICIAL_STANDBY=6` / `OFFICIAL_EXERCISE_CLAIM`（含 `exercise_date` 占位）/ `build_exercise_claim()`
  - `official_entry()` 闸门（窗口地板 2026-12-18、格式校验、缺声明/缺 `--confirm-execute` → STANDBY rc=6）
  - `run()` 参数化 `run_nature`/`exercise_claim`/产物名；OFFICIAL 产物 `oos_scorecard_full_r_OFFICIAL.json`（不覆盖 TRIAL 锚点）
  - `LOCKED_CONFIG` / `LOCKED_CONFIG_SHA256=4e6e6c93…95a7` **一字未动**
- 取证：`data/slar031/review/`（prove_1~8）；`data/sl-ar006/*_OFFICIAL.json` 未生成（STANDBY 不写产物）

## 两次打回补完

- 第一次：① `exercise_date` 注入产物 ✅ ② DONE 回执 ✅（本节文件）③ 首行格式 ✅（`# 交付：`）④ §六 澄清 ✅（6.0）
- 第二次（SL-316）：① DONE 回执落位 `orchestrator/v1/sessions/ar/DONE_SL-AR-031.md` ✅ ② 交付件首行 `# 交付：`（全角冒号）✅

## 自证

- TRIAL 锚点 sha 未动：`oos_scorecard_full_r.json` `869f402a…` / `manifest.json` `f1588d15…`
- 判据锁死：`--print-config-sha` = `4e6e6c93…95a7`；反例改判据字段 → `EXIT_CONFIG=3`
- 未消耗 R3 / 未写库 / 未判 gate / 未改索引状态列 / 未提交 git（结案由守门人）

*架构（本会话 sess_b78d7ac2）· 2026-12-18 · AR-081*
