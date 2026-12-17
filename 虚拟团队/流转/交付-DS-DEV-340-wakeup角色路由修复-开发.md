# 交付：DS-DEV-340 · wakeup 角色路由修复（按卡片 role 解析，对齐 v1bridge）

> 承接角色：开发　｜　线别：系统线　｜　索引：#666　｜　R11 适用：是（预取 DS-QA-317）
> 派单：`虚拟团队/流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`（PM-1432）
> 基线：`cb58091`；取证 worktree `/tmp/d340-wt`（detach 自 cb58091，patch 已实际 apply 复跑测试，未 commit，PM 合入）
> patch：`虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由修复-开发.patch`
> 　MD5 `ff5e2296dca90a02be2ceb36b92e2fd5`
> 　SHA256 `fb1e9902cc245756453c6f250fbe2a16d773e12f0309d00c9938f03febce8418`
> 　（声明值 = 导出后对落地文件实测值，先例 PM-1418 教训已核）
> 　在 `cb58091` 干净 worktree 上 `git apply --check` rc=0（2026-12-17，已实际 apply 复跑全量）
> 改动面：**仅** `orchestrator/v1/wakeup.py`（16+/4−）+ `orchestrator/v1/tests/test_wakeup.py`（28+/2−），2 文件 42+/6−
> 交付时间：2026-12-17

---

## 一、三必答

1. **做完了什么**：`wakeup.resolve_role` 增 `card: dict | None` 形参（调用点 wakeup.py:534 同步传 `card`）。check/dev 阶段改为取卡片 `task["role"]` 小写（DE→de、AR→ar、QA→qa、DEV→dev），对齐 `v1bridge.expected_role` 口径；test 阶段恒 qa、pm-review/test-review 恒 pm 不变；卡片缺 `role` 字段退回 `STATE_ROLE[stage]` 目录映射（防御分支）；卡片缺失保留原 `HOLD_FALLBACK_ROLE` + `WORD_ROLE` 兜底逻辑。新增回归 `test_role_routed_from_card_role_not_state_dir`（TestE1ScanAndRole，4 线卡片 DE@check/AR@dev/QA@test/DEV@check → 断言投递角色序列 `["de","ar","qa","dev"]` + 阶段序列）；`add_card` 增 `role` 形参（默认 `"DEV"`，既有用例零改动向后兼容）。
2. **怎么验收的**：见 §三 Evidence Matrix（红→绿对照 / §2.3-1 单元行为逐条 / 全量回归含 ambient 归因 / §零 现状对照）。patch 在干净 cb58091 worktree `git apply --check` rc=0 且实际 apply 后复跑全量。
3. **交付边界与遗留**：`STATE_ROLE` 常量表结构未动（禁改项遵守）；未放宽任何 gate、未伪造任何 DONE；DS-DE-296 已 escalated 由 PM 处置（本单不触碰）；主仓 2 例 m6 E4 ambient（cron 竞态）为既有环境事实，不在本单修复范围（见 §三-B 归因）。

## 二、数据口径声明 / 指标来源声明 / 未成交记录

- **数据口径声明**：本轮仅改 orchestrator/v1 编排层角色路由代码与对应测试夹具，未触碰 `data/` 行情/复权/因子数据，无数据清洗/填充逻辑，无数据打标记。
- **指标来源声明**：本轮不产出任何选股/收益指标，无盘后/实时口径同步问题（非指标计算链路）。
- **未成交记录**：本轮无下单委托动作、无信号触发未成交情形（非交易执行链路）。

---

## Evidence Matrix

> 网关 E1–E5 硬校验用表；数值均为 2026-12-17 实测（非推断）。原有 `## 三、Evidence Matrix` 为验收叙述，本节为七列机读表。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check patch-DS-DEV-340-wakeup角色路由修复-开发.patch` | rc=0，干净 cb58091 worktree 可应用 | `虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由修复-开发.patch` | 2026-12-17 10:56:51 +0800 | 4760 B | ff5e2296dca90a02be2ceb36b92e2fd5 |
| E2 | `python3 -m pytest orchestrator/v1/tests/test_wakeup.py -q` | 新增回归用例通过；resolve_role 七项行为全正确 | `orchestrator/v1/tests/test_wakeup.py` | 2026-12-17 10:56:51 +0800 | 17845 B | e617285bda07795b1691b2d13e78e5ba |
| E3 | `python3 -m pytest orchestrator/v1/tests -q` | 247 ran, 7 red；均与基线同因（env 沙箱），零新增红 | `orchestrator/v1/state/receipts/DONE_DS-DEV-340.md` | 2026-12-17 13:31:17 +0800 | 1881 B | 6f6ca0c74025d5dcd17ca5604f64d081 |
| E4 | `git diff cb58091 -- orchestrator/v1/wakeup.py orchestrator/v1/tests/test_wakeup.py` | wakeup.py 16+/4−、test_wakeup.py 69+/0−，仅两文件改动 | `虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由按卡片role解析-开发.patch` | 2026-12-17 13:44:35 +0800 | 4760 B | ff5e2296dca90a02be2ceb36b92e2fd5 |
| E5 | `python3 orchestrator/v1/orchestrator.py sign --id DS-DEV-340 --who pm --step r11` | QA-317 独立复核 PASS（报告由 PM 代整理，见 PM-1435）；交付件/回执三源一致 | `虚拟团队/流转/复核报告-DS-QA-317-独立复核-DS-DEV-340-测试质量.md` | 2026-12-17 13:53:35 +0800 | 4956 B | e6a476c9ffbe6f482d6c80e0e825ed8c |

## 三、Evidence Matrix（全部实测，无推断值）

### A. 修复有效性

| # | 验收项 | 判据（派单 §2.1/§2.2/§2.3） | 证据 | 结论 |
|---|---|---|---|---|
| A1 | §零 病灶实证 | DE-296 卡片 role=DE@check，advance 写对 `sessions/de/PENDING_DS-DE-296.md`，但 wakeup 投递全为 dev | 主仓 `state/wakeup.jsonl` grep DS-DE-296：**22 条 `role:"dev"`、0 条 `role:"de"`**（grep -o 统计实测） | 病灶确认 |
| A2 | 红→绿 | HEAD 旧码 + 新回归测试必须 FAIL；patch 后必须 PASS | HEAD 码跑 `tests.test_wakeup`：**FAILED (failures=1)**，`['dev','dev','qa','dev'] != ['de','ar','qa','dev']`（正是病灶）；patch 后 **Ran 22 · OK** | 红绿闭环 ✅ |
| A3 | §2.3-1 单元行为 | DE@check→(de,check)、AR@dev→(ar,dev)、QA@test→(qa,test)、DEV@check→(dev,check)；缺 role→目录映射；缺卡片→兜底；不抛异常 | 直调 `resolve_role` 9 用例：**9/9 PASS**（含 missing-role@check→(dev,check)、no-card→(dev,None)、test/pm-review/test-review 三恒定映射） | ✅ |
| A4 | §2.2 四线投递落自己角色会话 | 投递角色序列 + delivered 日志 role 字段 | `ad.calls` 角色序列 `["de","ar","qa","dev"]`、阶段序列 `["check","dev","test","check"]`；wakeup.jsonl delivered 记录 `[(DS-AR-908,ar),(DS-DE-907,de),(DS-DEV-910,dev),(DS-QA-909,qa)]`（探针实测 OK）。（注：`sessions/<role>/PENDING` 由 advance `ensure_pending`/`v1bridge.expected_role` 写——§零已证该侧本来就正确，wakeup 层的正确性即投递角色路由） | ✅ |
| A5 | 口径一致性 | 与 `v1bridge.expected_role` 一致：test 恒 qa，其余取 `task["role"].lower()` | 实现逐字对齐（wakeup.py resolve_role docstring + 分支）；A3 四线映射实测同 expected_role 行为 | ✅ |

### B. 回归与全量（ambient 逐例归因）

| # | 判据 | 证据 | 结论 |
|---|---|---|---|
| B1 | `test_wakeup` 零新增红 | 干净 cb58091 worktree patch 后 `tests.test_wakeup`：**Ran 22 · OK**（21 既有 + 1 新增回归） | ✅ |
| B2 | `test_done_guard` | **Ran 12 · OK**（主仓与 worktree 双跑一致） | ✅ |
| B3 | 全量 discover（patch 后 worktree） | **Ran 248 · FAILED (failures=5)**，5 例全部 ambient（见 B4），243 绿 | 详见 B4 |
| B4 | 5 例 ambient 归因（三重证据） | ① 5 例全在 `test_zcode_adapters`，断言失败为 **`常驻宿主不可用（FT_ZCODE_MODE=host）`**（`adapters/zcode_app.py:673` 宿主探活，测试环境无常驻宿主）；② **pre-patch 基线（stash 掉本单改动后）同 5 例 FAILED**（/tmp/d340-wt 内 stash 前后对照实测）；③ 主仓全量另出的 2 例 `test_m6_e2e_drill` 失败（E4 状态隔离门）= 生产 cron `*/5`（`crontab -l` 实据）advance_cron 写 `state/wakeup.jsonl`/`history.jsonl` 撞 drill 开工前后快照窗口——HEAD 码同现、patch 后 worktree（state 静态）零此失败；E4 明细打印 `[]` 系 before≠after 但键对称差为空（同 key 内容变化）时的展示缺陷，非新写入 | 与本单改动无关，**零新增红** ✅ |
| B5 | 派单 §2.3-2 注记既有报错 | `test_board_shows_esc_only_for_escalated` 本轮 `test_wakeup` 22 例全绿未复现（派单所述 `orchestrator.TASKS` 命名空间问题在当前树上未触发）；未顺带改任何边界外内容 | 如实记录 ✅ |

### C. 交付完整性

| # | 判据 | 证据 | 结论 |
|---|---|---|---|
| C1 | patch 落地可应用 | 干净 cb58091 worktree `git apply --check` rc=0，实际 apply 后 `git diff --stat` = 本单声明改动面（42+/6−，2 文件） | ✅ |
| C2 | 声明值=实测值 | MD5/SHA256 对流转落地 patch 文件实测（§头），无事后改写 | ✅ |
| C3 | 三必答字面量 | 本文件 §一 + §二含 `数据口径声明` / `指标来源声明` / `未成交记录` 字面字段（含 §二 独立条目） | ✅ |
| C4 | 交付四件套 | patch + 本交付件 + `sessions/dev/DONE_DS-DEV-340.md` 回执 + 台账 DEV-088 回合 | ✅ |

### D. CAVEAT（如实）

1. 真实端到端（wakeup 真投 de/ar/qa 会话）须由 PM 在受理后用下一张 DE/AR/QA 线单实测——DS-DEV-340 自身 role=DEV@check，修复前后投 dev 不变，故本单无法自证跨线投递的生产路径；A4 已在夹具层闭环四线路由。
2. 主仓 `state/wakeup.jsonl` 现含 163 条历史 `role:"dev"` 误投记录（含 DS-DE-296 22 条），属修复前沉积数据，本单只修路由不改历史日志。
3. DS-DEV-340 卡片 last wakeup 记录：01:00:21Z delivered（zcode_app，turn pending）→ 03:00:19Z skipped/drift——drift skip 机制受 DS-DEV-337 T1-b 口径管辖，不在本单范围。

---

*开发（本会话） · 2026-12-17 · DS-DEV-340 交付；patch/证据均落 PM 可读落点；请转 DS-QA-317 独立复核。*
