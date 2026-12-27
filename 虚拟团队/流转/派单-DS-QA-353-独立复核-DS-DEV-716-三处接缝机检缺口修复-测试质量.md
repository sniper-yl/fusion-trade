# 派单 · DS-QA-353 · 独立复核 DS-DEV-716 三处接缝/机检缺口修复（A/B/C） · 测试质量

> **单号** DS-QA-353｜**索引** #721｜**派单回合** PM-1654（2026-12-27 18:08）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-716（#720）attempt 1｜**基线** `bd122c5`
> **前序**：PM-1654 粗评 PASS_WITH_CAVEAT（C-1 并行会话两笔同单提交失真已被本次增量修复；C-2 已路由单 B 接缝不触发、PM 已补写 session DONE；C-3 受理漂移已由 A 冻结）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-353`（票 `_queue/inbox/DS-QA-353.1.md`，领票后核对 attempt）；
2. **被复核件**：`_queue/outbox/DS-DEV-716.1/交付-DS-DEV-716-开发.md`（5,256 B / MD5 `396374b2c9d8b29e1f484779527b7aed`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`_queue/outbox/DS-DEV-716.1/patch-DS-DEV-716-1.patch`（29,016 B / MD5 `a9cdc14e27f9f7f858ae07f3809ac54c`，5 文件 / `queue_ticket.py +95 −76`、`queue_monitor.py +10 −6`、`test_dev715_matrix_gate.py +88 −3`、`test_dev716_seam_gates.py +183 −0`（新）、`R11_DS-DEV-716.md 0/62`（删并行会话失真报告））；
4. **回执**：`_queue/outbox/DS-DEV-716.1/DONE_DS-DEV-716.md`（255 B / `26686ad96484a06d2de6161446812737`，stage=check / status=done）；`.accepted_manifest.json` 已冻结受理时 size/MD5/mtime；
5. **前序件**：粗评 `虚拟团队/流转/粗评-DS-DEV-716-三处接缝机检缺口修复-PM.md`；派单 `虚拟团队/流转/派单-DS-DEV-716-三处接缝机检缺口修复-开发.md`。

## §二 复核必核项 C1–C9

| # | 必核项 |
|---|---|
| C1 | 四件齐：交付件 + patch + 回执 + 证据 `_evidence/DS-DEV-716/T16-{1..5}.md` 5 件；MD5/size/mtime 逐件复算与 Evidence Matrix 5/5 相符 |
| C2 | patch 解出物：`git apply --numstat` 与上述 5 文件一致；无 `^+@@` 坏行 |
| C3 | 仅 A/B/C 增量：新增行 `data/`、`fusiontrader.db`、`store_str_minute`、`SL-*` 零命中；不碰 `虚拟团队/**` |
| C4 | clean HEAD（`bd122c5`）`git apply --check` rc=0 → apply rc=0；与工作区内容一致（反向 check） |
| C5 | **A**：`check_delivery` 全过时原子写 `.accepted_manifest.json`，只收 `交付-<单号>-*.md` + `patch-<单号>-*.patch`，不含清单自身与回执；写失败不静默 |
| C6 | **B**：`route_round` accepted 分支在 `sessions/<role>/DONE_<单号>.md` 缺失时调 `_write_session_done(role, tid, stage)` 补写；已存在不覆盖；stage 缺失跳过；写错不打断 route |
| C7 | **C**：`_check_matrix` 对 E1–E5 行逐行校验 mtime（>=0 时间戳）/size（非负整数）/MD5（32 位小写 hex），拒绝括号占位/见下/见log/tbd/xx:xx；修复「数据行被整体排除导致校验空转」 |
| C8 | 双树回归：tree A（HEAD `bd122c5`）与 tree B（+patch）`orchestrator/v1/tests` 全量 pytest，`^FAILED`/`^ERROR` diff 为空（PM 粗评实测 536 vs 552 passed, 89 subtests） |
| C9 | 零写库（`data/fusiontrader.db` / `store_str_minute_history.db` mtime 未变）+ 零越权 + CAVEAT 核对 |

## §三 输出要求

- **报告格式**：首行 `# 复核报告：DS-QA-353`；含 `## Evidence Matrix`（七列，size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 判 PASS_WITH_CAVEAT 时，**每条 CAVEAT 必须写明是否阻断结案**。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`。

*PM · 2026-12-27 · PM-1654 · 派单 DS-QA-353（R11）*
