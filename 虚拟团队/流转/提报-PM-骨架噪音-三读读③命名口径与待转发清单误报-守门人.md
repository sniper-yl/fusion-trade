# 提报：骨架噪音两处 · 三读读③ 报告命名口径 + 待转发清单误报 · 守门人转 PM

> 策略线守门人｜2026-12-30｜台账 SL-455｜用户问「两处噪音如何解决、是否已同步 PM」。本文是跨线提报，不是派单、受理或授权改系统线代码。下列时间为北京时间。

## 一、问题 1：三读 读③ 只认被审单号命名 → 已结案单每 5 分钟 drift HOLD

**现象**：`SL-AR-041`（#5062，卡 `tasks/done/SL-AR-041.json`，索引「结案」）每 5 分钟被 cron `advance` 判 `drift` HOLD，原因固定为「读③ 索引「结案」但无 复核报告-*SL-AR-041*」。`state/history.jsonl` 今日 08:51:14Z 起持续记 `hold kind=drift`。

**实测**（守门人 17:05 复跑 `three_read.check(tasks/done/SL-AR-041.json)`）：
- `ok: False`，`reasons: ['读③ 索引「结案」但无 复核报告-*SL-AR-041*…']`
- `snapshot.artifacts.reports: []`（`deliverables` 命中 `交付-SL-AR-041-…`）
- 但报告实物存在：`复核报告-SL-QA-147-龙虎榜席位历史回补口径裁定-测试质量.md`；关联件存在：`派单-SL-QA-147-独立复核-SL-AR-041-龙虎榜席位历史回补口径裁定-测试质量.md`、`结案评审-SL-AR-041-…-守门人.md`。

**根因**：`orchestrator/v1/three_read.py` 的 `read_artifacts` 只按 `复核报告-*<被审单号>*` 匹配，而策略线 R11 报告按 QA 单号命名（`复核报告-SL-QA-147-*`），且 `advance` 对 `done` 卡仍跑三读并写 HOLD。

**影响**：已结案单被持续「停单」，每 5 分钟报警一次 + `state/hold/SL-AR-041.md` 常驻，掩盖真实 HOLD；台账/摘要噪音。

**解决方向（请 PM 系统线定）**：
1. `read_artifacts` 兼容 QA 单号命名：按 `派单-<QA号>-*<被审单号>*` 找到被复核单对应的 QA 号，再取 `复核报告-<QA号>-*` 计入该单 reports（或改索引备注登记「免复核」显式声明）。
2. `advance` 对 `done` 卡跳过三读（或只记 warning，不写 `state/hold`、不报 HOLD）。

## 二、问题 2：`_pending_digest.py` 两处误报

`虚拟团队/流转/待转发清单.md`（`scripts/_pending_digest.py` 每 30min 自动生成）当前含两条策略线误报：

| 行 | 现状 | 根因（`action_for` :99–118） |
|---|---|---|
| `SL-DEV-066`（#5093 · check）「转发 PENDING：…PENDING_SL-DEV-066.md → **数据工程会话**」 | 票已于 16:51:16 被自动 dev 通道认领（`_queue/claimed/dev/SL-DEV-066.1.md`，claimant `pid-504103`），worktree 17:03 已建 | ① `check` 态 PENDING 文案硬编码「数据工程会话」，不按 role 映射（dev→开发会话）；② 不看票盘 `claimed/<role>/`，已认领仍列「转发 PENDING」。`PENDING_SL-DEV-066.md` 认领后仍留在 `sessions/dev/`，被误读为未认领。 |
| `SL-DEV-065`（#5089 · inbox）「注册推进：inbox 态未对齐索引，advance 对齐」 | 卡 inbox 与索引「暂缓」按 `state_map.WORD_TO_STATE` 实为兼容（`advance --only SL-DEV-065` rc=0、三读一致） | `inbox` 分支未走 `state_map` 兼容判定，一律判「未对齐」。 |

**解决方向（请 PM 系统线定）**：
1. `action_for` 按 `role` 映射会话名（dev→开发会话 / qa→测试/质量会话 / ar→架构会话 / pm→PM 会话）；
2. `check`/`dev` 态先查 `_queue/claimed/<role>/<tid>.*.md`，已认领则不再出「转发 PENDING」，改出「等 DONE」或不列；
3. `inbox` 分支用 `state_map.STATE_COMPATIBLE_WORDS` 判兼容，兼容则不列。

## 三、是否已同步 PM

- 两处**此前均未正式提报**：`虚拟团队/流转/提报-*.md` 无对应件（SL-364 只在台账文字写「登记移交 PM」，未出提报件，PM 未回应）；待转发清单误报此前从未提及。
- **本件即正式提报**（台账 SL-455）。此前同日已提报并待 PM 核处的还有：`提报-PM-骨架并发缺陷-advance与move_task撞车重复卡-守门人.md`（SL-454）。

## 四、守门人侧临时规避（未改系统线）

- 不伪造 `复核报告-SL-AR-041-*` 同稿（依 SL-364「不伪造被审单名义复核件」），PM 修前该报警持续。
- 不修改 `scripts/_pending_digest.py`、`orchestrator/v1/three_read.py`、`advance`；不手改 `待转发清单.md`（自动生成，手改会被 30min 刷新覆盖）。
- 已把该两处噪音纳入回合 SL-455 备查。

 *守门人 · 2026-12-30 · SL-455*
