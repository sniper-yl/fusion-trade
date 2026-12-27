# 交付：DS-DEV-716 · 三处接缝/机检缺口修复（A/B/C） · 开发 · 第 1 次

> **单号** DS-DEV-716｜**索引** #720｜**票** `_queue/claimed/dev/DS-DEV-716.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **基线** 派单基线 `178a4ef`；实测 HEAD 已在 `178a4ef` 之上多出并行会话的两笔同单提交
> `13d824a` / `bd122c5`（代码不完整、回执与台账回合内容失真）。本单 patch 为 `bd122c5` 之上的
> 增量修复；seal 的基线告警属预期，已在 §五 说明。
> **零写库**：本单全程未碰运行库与分钟线库；所有真跑均在 `/tmp` 队列根与临时目录。

---

## §一 三必答

1. **数据口径声明**：本单不改任何复权/口径逻辑，不读不写任何行情库；无第三套复权口径引入。改动只涉及自流转队列的受理冻结清单、accepted 补接缝与证据矩阵机检，与行情数据无关。
2. **指标来源声明**：无指标计算改动；判据证据全部来自沙箱真跑的测试输出、seal 机械闸门输出与目录状态，见 §六 Evidence Matrix。
3. **未成交·未执行记录声明**：无交易执行；沙箱不起真实会话，不涉及真实 claimant 进程。

## §二 改了什么（文件/模块）

- `scripts/queue_ticket.py`
  - **A 受理时冻结清单**：`check_delivery` 全部通过后，在 outbox 目录原子写 `.accepted_manifest.json`，含交付件 + patch 的 `size` / `MD5` / `mtime`；只收录 `交付-<单号>-*.md` 与 `patch-<单号>-*.patch`，不含清单自身与回执；写失败不静默。
  - **C 矩阵值机检**：`_check_matrix` 修复「数据行被过滤条件整体排除导致校验空转」的缺陷；对 E1–E5 行逐行校验 `mtime` 为有效 Unix 时间戳（>=0）、`size` 为非负整数、`MD5` 为 32 位小写 hex，并拒绝括号占位 / 见下 / 见log / tbd / xx:xx 等占位值。
  - 补 `import hashlib`（A 的 MD5 计算依赖，原实现缺失会直接 NameError）。
- `scripts/queue_monitor.py`
  - **B accepted 补接缝**：`route_round` 判定 accepted 后，若 `orchestrator/v1/sessions/<role>/DONE_<单号>.md` 缺失，调用 `queue_ticket._write_session_done(role, tid, stage)` 补写；写失败记 warning，不影响本轮路由结论。
- `orchestrator/v1/tests/test_dev715_matrix_gate.py`
  - 既有 E 行样例改为真实 mtime/size/MD5（原样例 `mtime`/`md5` 字面量在新值校验下应被拒）。
  - 新增反例：占位 mtime / 非整数 size / 非 32 位 hex MD5 / 负 mtime / 缺 E 行。
- 删除并行会话误放在 `orchestrator/v1/sessions/dev/R11_DS-DEV-716.md` 的 dev 自审文件（R11 属测试质量独立复核，开发不自审）。

## §三 怎么验收

1. `cd orchestrator/v1 && .venv/bin/python -m pytest tests/test_dev715_matrix_gate.py -v`：全部通过。
2. `cd orchestrator/v1 && .venv/bin/python -m pytest tests/test_dev715_t16_route_idempotency.py -v`：既有 T16 幂等不回归。
3. `cd orchestrator/v1 && .venv/bin/python -m pytest tests/test_dev716_seam_gates.py -v`：A/B 接缝用例全过。
4. `.venv/bin/python scripts/queue_ticket.py seal --tid DS-DEV-716 --role dev --repo-root /home/super/workbuddy/fusion-trade --baseline 178a4ef`：机械闸门全绿并写回执。

## §四 自查结果

- 见 §六 Evidence Matrix（真实命令 + 输出摘要 + 产物路径 + mtime/size/MD5）。
- seal 机械体检 9 项全绿（含 `accepted_manifest` 冻结 2 件：交付件 + patch），回执已写 `_queue/outbox/DS-DEV-716.1/DONE_DS-DEV-716.md` 与 `orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md`。
- 已知风险：并行会话两笔提交已进 HEAD，patch 只能按增量交付；PM 结案时需在 `bd122c5` 之上合入。

## §五 遗留/风险

- 基线漂移：`178a4ef` → `bd122c5` 的两笔同单提交含缺陷（A 缺 `hashlib`、C 校验空转、测试未同步），本单以增量 patch 修复，不回滚已推历史。
- 并行会话的 `虚拟团队/05-台账.md` 回合 72.2 内容失真，需 PM 在结案回合校正；本单不代写台账。
- 并行会话误放在 `虚拟团队/交付/DS-DEV-716.1|3/` 的交付/DONE 件为无效产物，未纳入本单交付；本单有效交付以 `_queue/outbox/DS-DEV-716.1/` 为准。

## §六 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | pytest TestAcceptedManifest -v | 4 passed | 虚拟团队/流转/_evidence/DS-DEV-716/T16-1.md | 1798356281 | 1041 | 516eeba811d30ba83e5b03253bce662b |
| E2 | pytest TestAcceptedSessionDone -v | 4 passed | 虚拟团队/流转/_evidence/DS-DEV-716/T16-2.md | 1798356282 | 1077 | 252a5ad65bca9decb42fa9385e6839da |
| E3 | pytest test_dev715_matrix_gate.py -v | 11 passed | 虚拟团队/流转/_evidence/DS-DEV-716/T16-3.md | 1798356282 | 1755 | 422c2fde726782f074eaf94389f94609 |
| E4 | pytest 5 files -q | 71 passed | 虚拟团队/流转/_evidence/DS-DEV-716/T16-4.md | 1798356284 | 404 | 074493d81c42671e0d667b5e74476d64 |
| E5 | git apply --check（clean HEAD 归档） | apply-check OK | 虚拟团队/流转/_evidence/DS-DEV-716/T16-5.md | 1798356360 | 279 | 76e3d71c0a7c5d6261418e808d0590ef |


---

## R7 追加注记 · PM-1655（2026-12-27）

- **C-1（R11 DS-QA-353 发现）**：§六 Evidence Matrix E3 行「输出摘要」写 `11 passed`，实测 `12 passed`（T16-3.md 与 R11 独立复跑均为 12 passed）。元数据（size/mtime/MD5）正确，不影响判定。正文前段未改动，以本注记为准。
- **C-4（R11 DS-QA-353 发现）**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md` 曾被并行会话清理；PM 已于 18:26 用 `queue_ticket._write_session_done('dev','DS-DEV-716','check')` 补写。
- **C-2/C-3/C-5**：R11 建议另立后续单（B 的 repo_root 透传、A 对非 dev 角色清单空转、台账既有 NUL 污染），PM 登记入结案评审 §四 观察项。
