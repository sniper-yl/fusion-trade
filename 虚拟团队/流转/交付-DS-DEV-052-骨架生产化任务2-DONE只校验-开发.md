# 交付：DS-DEV-052 · 骨架生产化任务2（DONE 执行方落盘 + 脚本只校验不代写）

【交付】
- 任务对应：DS-DEV-052（索引 #539，派单 PM-941）——立项单 §三 项2 全部范围
- 线别：系统线（开发承接）
- 改了什么（git 改动文件清单；`orchestrator/` 整体未跟踪，结案按本表显式 add）：

| # | 文件 | 性质 | 说明 |
|---|---|---|---|
| 1 | `orchestrator/v1/v1bridge.py` | **新增** | DONE 收取器：定位/front-matter 解析/四项校验（单号一致·角色自证目录·署名角色段·mtime≥PENDING 登记）；**只读+校验+重命名归档，零 DONE 写入路径**；拒收→tasks/rejected/（时间戳不覆盖）+state/rejected_*.json，绝不补写/占位 |
| 2 | `orchestrator/v1/safeio.py` | 修改 | 新增 `DONE_*` 文件名绝对禁写（含 v1 内部，机械保证 §一.1）；新增 `guard_move`（移动≠写内容：仅约束两端在 v1 内）——区分「代写」与「归档搬移」两个语义 |
| 3 | `orchestrator/v1/orchestrator.py` | 修改 | advance 接入阶段语义：三读一核门→仅前进对齐→dev/test 收取流转（accepted→pm-review/test-review；rejected→拒收 hold；none→投 PENDING/await_done hold，**绝不伪造完成**）；新增 `repoint`、create/repoint 支持三类 override；修复冒烟发现的**内存态滞后重复文件缺陷** |
| 4 | `orchestrator/v1/three_read.py` | 修改 | 读②按本单派单 §一.2 原文「取**末回合结论**」修正（任务1 实现为历史峰值，属偏差，本单校正，`peak_level` 降为登记字段）；新增 `flow_override` 测试钩子 |
| 5 | `orchestrator/v1/test_done_guard.py` | **新增** | 12 用例：DONE 禁写×3 / 校验矩阵×6 / 收取流×2（拒收零污染+收取纯移动） |
| 6 | `orchestrator/v1/tests/fixtures/索引样例-052执行中.md`、`索引样例-052待复核.md`、`台账样例-052交付.md`、`台账样例-052粗评.md`、`flow-sample/交付-样例-DS-DEV-052-开发.md` | **新增** | E2/E4 活体夹具（v1 内，不入权威） |
| 7 | `orchestrator/v1/tests/run_evidence_task2.sh` | **新增** | E1~E5+C1~C3+x1/x2 一键取证（QA 复跑入口） |

运行时目录不入 git：`orchestrator/v1/{tasks,sessions,state}/`；取证 `data/dsdev052/`（data/ 永不进 git）。原型 `orchestrator/proto/` 零改动（E5 实证）。

- 怎么验收：
  1. `cd orchestrator/v1 && python3 -m unittest -v test_state_map test_done_guard`（27 用例）
  2. `bash tests/run_evidence_task2.sh`（自清重置后全链活体，输出重生成 `data/dsdev052/` 11 件）
  3. 逐件核 `EXIT` 行与 `*-OK` 断言行（本单全部为真命令原样输出，无摘录改写）

- 自查结果（E1~E5 + 反例 C1~C3，实测全过，取证 `data/dsdev052/`，`wc -c` 11 件全非零共 14,868B）：

| 项 | 实证（原样摘录） | 判定 |
|---|---|---|
| E1 无 DONE 写路径 | `(v1_write\|write_text\|.open w/a)…DONE_` 生产模块 grep=0；全部 DONE 字样行审计清单在案（均为读/校验/移动/文档） | ✅ `e1_no_done_write_path.log` |
| E2 执行方落盘→收取→推进 | 活体：shell 以 dev 角色落 DONE（骨架外写入）→ advance → `✅ DONE 校验通过（执行方自落盘）→ dev→pm-review（回执归档 state/receipts/…）`；test 段同法 qa→test-review | ✅ `e2_executor_done_accept.log` |
| E3 缺失不伪造 | 无 DONE 二跑 advance → `⏸ 等执行方 DONE（hold=await_done，不推进不伪造）`；`find sessions -name DONE_*` = 0（骨架零生成占位） | ✅ `e3_missing_done_hold.log` |
| E4 校验不过拒收 | 三连：错署名 `role: pm`、错投目录 `sessions/dev/`、mtime 早于 PENDING（2020-01-01）→ 逐条 `🚫 拒收 receipt_rejected，停在 test（不补写）`；归档三件时间戳不覆盖 | ✅ `e4_reject_matrix.log` |
| E5 原型不继承 | `proto/zcode_bridge.py done_path.write_text` 命中 2 处（原型既有代写）vs v1 同型调用 0 → `E5-OK 代写行为清零，未继承`；proto mtime 全程零变化 | ✅ `e5_proto_vs_v1.log` |
| C1 脚本代写 DONE→拒 | 活体 `v1_write("sessions/dev/DONE_C1TRY.md")`/`v1_write("state/DONE_anything.md")` → 双双 `⛔ DONE_* 回执骨架禁写` + violations.jsonl 留痕 | ✅ `c1_skeleton_done_write_refused.log` |
| C2 缺失仍推进→拒 | E3 同轮断言：`C2-OK 仍在 dev` | ✅ 含于 e3 件 |
| C3 校验不过仍收→拒 | 三拒后 `C3-OK 校验不过未推进` + `C3-OK 拒收未生成收取记录`（done_inbox 空） | ✅ 含于 e4 件 |
| x1 制度前提回归 | 权威三件（索引/台账/流水）md5 全程零变化 | ✅ `x1_authority_zero_touch.log` |
| x2 任务1 回归 | 真单 #535/#538 末回合口径下三源一致、对齐 `结案→done`；单测 27/27（含任务1 全 16 用例） | ✅ `x2_task1_regression.log` + `u1_unit.log` |

**开发过程缺陷自证（如实登记）**：冒烟阶段实测发现并修复两处——①advance 内 `move_task` 后内存 task 滞后，`ensure_pending` 以旧态 in_place 写回导致任务文件重复（修：move 后同步内存态 + 落盘前重读）；②guard_write 的 DONE_* 禁写误伤合法**归档移动**（修：移动走新增 `guard_move`，语义分离）。两者均有回归断言在取证件内。

**三必答声明**
- 数据口径声明：未动任何数据清洗/填充逻辑；零写库（全程无 DB 连接）；权威三件 md5 零变化（x1 实证）。不涉复权口径。
- 指标来源声明：未动指标计算，未触碰 `src/indicators/`；编排层与双管线无交集（R4/R5 不适用）。
- 未成交/未执行记录：不涉回测/信号。骨架语义零假设执行：DONE 缺失/校验不过一律停单（E3/E4/C2/C3 实证），无「假设完成」路径。

**遗留/风险**
1. **读②口径校正声明**：本单按派单原文「取末回合结论」修正任务1 实现的「历史峰值」口径（three_read docstring 已注记）。两口径对已结案真单结论一致（x2 回归实证），但**语义上末回合更贴 05 §三「事实认台账」时序精神**——请 R11 复核重点抽验 DS-DE-256/257 与任一多批分单号。
2. 测试钩子三个（`index/ledger/flow_override`）均限 v1 内路径 + 存在性校验，仅夹具用；真实链路不带钩子即走权威路径（x2 实证）。
3. `state/done_inbox/` 记录按单号命名（最新待流转回执）；同单多阶段并发收取需改 (单号,阶段) 键——任务3 若扩展 PM 态再处理，已在此登记。
4. E2/E4 活体用 fixture 索引（真实 #539 仍「已派发」）；真实全链验证=任务4 范围。
5. approve 签字闸门/PM 态扩展（任务3）、定时器（任务5）未做，属派单 §五 边界外。
6. R11.1 既判倒挂（QA-175 补落）仍为警告不 hold——豁免名单机制归 PM 裁定（任务1 遗留项延续）。

*开发 · 2026-12-03 · DEV-049 · DS-DEV-052 交付待 PM 受理*
