---
task_id: DS-QA-339
stage: test
role: qa
status: done
line: DS
index_row: 695
delivered_at: 2026-12-23
verdict: PASS_WITH_CAVEAT
---

# 完成回执：DS-QA-339（test 阶段，角色 qa）—— R11 独立复核 DS-DEV-356（任务单自动流转实现）

- **复核对象**：DS-DEV-356（索引 #694，`待复核`/PM 已置「暂缓」防自动投递）——F2 通道链序 + E1 dev 链恢复 / F3 `ensure_pending` `pointer_path` / F4 claims 认领 / F7 结构门 / F8 单层判定 / E6–E8 L0–L4 + 三类熔断 + nonce 幂等。
- **复核单**：`虚拟团队/流转/派单-DS-QA-339-R11-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md`（PM-1560 派、PM-1561 追加 C-4/C-5、PM-1564 追加落盘硬要求）。
- **复核报告（唯一详版）**：`虚拟团队/流转/复核报告-DS-QA-339-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md`（25,368B / 258 行，mtime 2026-12-23 15:51 前后；本回执落盘晚于报告 → 三查顺序合规）。
- **独立产出声明**：独立会话产出，不采信开发/PM 自述；数字均由本轮命令重跑或自造探针取得；取证物 `/tmp/r11_qa339/`（`wt_qa3_r3` 基线 worktree、`probe/probe_qa3_r3|c7|c10.py`、A/B 日志、`qa3_patch_files.txt`）。
- **总评**：**PASS_WITH_CAVEAT**（C1–C11 全部成立；无 FAIL 级实现缺陷，登记 4 项 CAVEAT/观察项，均不阻断结案评审链）。

## 判据结论一览

| 判据 | 结论 | 关键证据 |
|---|---|---|
| C1 三件齐/MD5/patch apply | ✅ | 3/3 MD5 对（`ecc68a94…`/`8c788d66…`/`c97942e4…`）；`766a25d` 干净 worktree `git apply` rc=0；15 文件 |
| C2 E1 dev 链 | ✅ | `agents.yaml:55-58` = `[zcode_oneshot, zcode_app, fs_queue]` |
| C3 E2 pointer_path 两段 | ✅ | `probe_c3b.py`：无派单 `pointer_path=''`+note；有派单命中；已有 PENDING 复用 `False` |
| C4 E3 claims | ✅ | O_EXCL / TTL 7200 / 心跳续期 / 三态；`test_claims_356` 含在 58 用例套件全绿 |
| C5 E4 structure_gate | ✅ | `verdict` 恒 `None`；未配 `STRUCTURE_GATE_SINCE` → `enforced=False`（dormant），配置后 `True` |
| C6 E5 F8 单层 | ✅ | `pm-review`/`test-review` → `None`；`selfcheck`=`[]`；冲突取卡片用例绿；VERSION 9/9 = `v2026-12-23.3` |
| C7 E6–E8 分级/熔断/幂等 | ✅ | `L0/L1/L3/L4` + L2 结构退回；三类熔断用例绿；nonce `True/False/True`，escalations 2 行可核 |
| C8 E9 零越权 + 回归 | ✅（口径差 1） | 15 文件全 `orchestrator/v1`，零 `data/`/零 `SL-*`；A/B：pristine 392/10F+2E → patched 435/7F+2E，**NEW=[]、FIXED=3**；顶层 50→91 全 OK |
| C9 C-1 卡损 | ✅ 流程/隔离缺陷（非交付 FAIL） | 分身 pid 4155260（02:15:46Z）+ 卡片消失 02:45:54–02:50:01Z + PM 二次重建 `tasks/test`；删除命令无法定影 |
| C10 C-2 测试隔离 | ✅ 成立（CAVEAT） | S2 rc=3 复现；**实测真卡被改写/从树上删除**（`save_task`→沙箱后 `src.unlink()`）；S1 修法 rc=0、真卡逐字节不变 |
| C11 C-3 回执 stage 口径 | ✅ 成立（观察项） | PENDING 正文只要求 `task_id`/`role`；AR-076 `rejected` 同类；本单 `stage:dev` 与卡片一致 |
| C-4 wakeup 盲投 | ✅ 根因成立（CAVEAT） | `claims.py` 已接入 wakeup（冲突跳过）；DONE 只按当前 stage 判；索引「暂缓」后 `delivered=0` |
| C-5 F3 命名口径 | ✅ 观察项 | 只认 `派单-*`；历史 `复核单-*` → `None`；本单 pointer_path 命中 |

## 需 PM 承接的 CAVEAT / 建议

1. **C-2（阻断级·测试件）**：`tests/test_dev356_auto_flow.py` Sandbox 只 patch `safeio.V1_ROOT` + 真实单号 `DS-DEV-356` → 在带真实卡的树跑会改动/删除真卡（E5 两例 rc=3）。修法：合成 TID（`DS-TEST-*`）+ 同时 patch `orchestrator.TASKS/SESSIONS/STATE/HOLD`（双保险）。**在修复前，任何人跑该套件须先备份真卡**。
2. **C-4（系统级）**：后续修复单收口「已 DONE（跨阶段）即不重投 / 在办 claims 优先 / 同单已在办不重投」；本单继续以索引 694「暂缓」为运行期守卫（实测 05:45Z 后零 delivered，#695 不受影响）。
3. **C-3（口径）**：PENDING 正文补 `stage: {stage}` 必含指令，防 AR-076 型拒收回执。
4. **C-5（口径）**：规范写明新单统一 `派单-<tid>-R11-*`，历史 `复核单-*` 以 `pointer_path` 兼容。
5. **C8 口径差**：复核单括注「6 测试」实为 8（非阻断）。

## 三必答声明

- **独立产出**：本报告/回执由测试/质量独立会话产出，未采信开发/PM 自述结论；所有数字均独立重跑或探针取得。
- **不采信自述**：交付 §〇「528 用例全绿」仅作对照，本轮独立计数为 `435 + 91`（差异已在报告 §C8 注明）；PM 粗评 A/B 结论只作对照，rc=3 已本轮独立复现。
- **可复跑**：命令、工作目录、输出摘录与取证物见报告 §五（`/tmp/r11_qa339/`）。

## 边界 / 零副作用声明

未改代码、未写生产库、未 commit/push、未触 `SL-*`、未碰 `data/`、未代写 `DONE_DS-DEV-356.md`；未在主仓工作区跑 `test_dev356_auto_flow.py`（全部隔离副本执行）。

*测试/质量 · 2026-12-23 · DS-QA-339（#695）· R11 独立复核 · PASS_WITH_CAVEAT*
