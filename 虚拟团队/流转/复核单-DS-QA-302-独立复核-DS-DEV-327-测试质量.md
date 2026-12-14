# 派单：DS-QA-302 · 独立复核 DS-DEV-327（O3 测试隔离 violations 污染修复）

**派单方**：项目经理（PM）　**执行方**：测试质量（QA）
**单号**：DS-QA-302（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（仅测试侧隔离改动；不改实现、不写实盘）
**上游**：DS-DEV-327（#652，PM-1370 派单；交付 PASS 2026-12-14 13:57）
**PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-327-O3测试隔离violations污染修复-PM.md`；唯一 CAVEAT = 基线既有 `test_state_map` 失败，归属 DS-DEV-328 §0）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-327-测试隔离violations日志污染修复-开发.md` + `流转/DS-DEV-327.patch`（3,204 B / MD5 `3d93c37013eb46b236b0831fa7f04e36`）+ patch 内 `orchestrator/v1/test_done_guard.py`、`orchestrator/v1/tests/test_writeback.py`。
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**；独立 worktree（基线 `8b63280`）apply patch，独立复跑 E1–E8 + R1–R4。
- **R11.1 独立性**：报告首屏三要素齐全；报告 mtime 晚于复核单与交付件；不复用 PM 粗评输出。
- **不改写代码/派单/台账/索引/流水**；真实 state 只读；不 commit / push。

## 二、独立实证要求（≥6 项，附真实命令 + 输出）

1. patch apply --check / apply、文件清单 + MD5、基线 commit；
2. **真实 `orchestrator/v1/state/violations.jsonl` 跑测试前后 sha256 完全一致**（必须自己算，不采信交付件数值）；
3. 三套件独立复跑：`test_done_guard`（12 OK）、`tests.test_writeback`、`tests.test_080_isolation_guard`（3 OK）；
4. 沙箱 violations 行落位实证（三个沙箱文件各 ≥1 行，逐条指认路径）；
5. `git diff 8b63280 -- safeio.py writeback.py 核心六文件 wakeup.py orchestrator.py proto adapters` 为空；
6. 历史污染行零清理、真实 state 零写入的独立核查；
7. **CAVEAT 复核**：独立确认基线 `8b63280` 上 `test_state_map.test_authority_files_forbidden` 失败在先（在裸基线 worktree 复现），判定其不属 DS-DEV-327 缺陷；若基线复现不出，须回报 PM 重判。

## 三、产出路径

- `虚拟团队/流转/复核报告-DS-QA-302-独立复核-DS-DEV-327-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-DEV-302.md`
- 非 PM worktree 产出同批导出到 PM 主仓 `虚拟团队/流转/`（未导出=未交付）。

## 四、结论分档

`PASS / PASS_WITH_CAVEAT / FAIL`；须明确对基线失败 CAVEAT 的判定（归属 DS-DEV-328 或回报重判）。

## 五、依据

DS-DEV-327 派单文件 §三-A/§三-B、粗评报告、`纲领/05-公共条款.md` §一、`纲领/01-状态与流程定义.md`、`纲领/04-红线与约束.md` R11/R11.1。

> 📌 提示词见会话正文（公共条款 §一）。

*PM（本会话） · 2026-12-14 · DS-QA-302 派单 · R11 独立复核 DS-DEV-327*
