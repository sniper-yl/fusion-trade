# 交付：DS-DEV-341 · wakeup QA 阶段投递指针按 stage 选择（pointer_for stage-aware）

> 承接角色：开发　｜　线别：系统线　｜　索引：#667　｜　R11 适用：是（预取 DS-QA-318）
> 派单：`虚拟团队/流转/派单-DS-DEV-341-QA阶段投递指针按stage选择-开发.md`（PM-1438）
> 基线：`cb58091`；取证 worktree `/tmp/d341-wt`（detach 自 cb58091，patch 已实际 apply 复跑测试，未 commit，PM 合入）
> patch：`虚拟团队/流转/patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch`
> 　MD5 `2f21340e5156f884ac7a72f1463de6b9`
> 　SHA256 `ac45675cbce74635971a9b9fad3b978a96ed95d890e895d2a403f252e4d0a0b0`
> 　（声明值 = 导出后对落地文件实测值，先例 PM-1418 教训已核）
> 改动面：**2 文件**——`orchestrator/v1/wakeup.py`（+11/−3，仅 `pointer_for` 签名与调用点）+ `orchestrator/v1/tests/test_wakeup_pointer_stage.py`（新建 96 行）
> 交付时间：2026-12-17

---

## 一、三必答

**必答一 · 改了什么、为什么**：`orchestrator/v1/wakeup.py` `pointer_for(task_id)` 只按 `派单-{task_id}-*.md` glob 取排序末项，不接收 stage；QA 复核单命名是 `派单-{task_id}-R11-*.md`，glob 排序末项规则下 test 阶段永远拿不到 QA 件（DS-DEV-340 实证：`05:37:20Z stage=test role=qa` 投递的是开发派单，QA 会话拒承）。修复：`pointer_for(task_id, stage=None)` 增 stage 形参，`stage == "test"` 优先匹配 `派单-{task_id}-R11-*.md`（排序末项），无命中回退通用 glob；非 test 行为不变。调用点（`:579`）把 `stage` 传入。

**必答二 · 边界与禁改**：patch 仅触碰 `pointer_for` 签名/函数体与调用点一行。`STATE_ROLE`、`resolve_role`、`HOLD_TYPES`、`PUSH_TYPES`、backoff 参数零改动（patch 全文 grep 禁改符号仅命中注释行，无代码行）。未放宽 gate、未伪造 DONE、未改索引状态列、未自行 commit。

**必答三 · 遗留风险**：① QA 阶段验证（R11 派单件落地后 `pointer_for` 选 QA 件）需 PM 派单 DS-QA-318 并创建 `派单-DS-DEV-341-R11-*.md` 后实测，交付时该件尚不存在，故用沙盒夹具证明分支逻辑；② PM 会话 14:10 前直接在工作区落的 `params isinstance(dict)` 防护改动**不在本 patch 内**（patch 自 cb58091 导出），按台账尾部 PM 备注须在本单 R11 复核中如实并入核对；③ 主树同时含 340 未提交改动，PM 合入时注意两单 patch 顺序。

---

## 二、口径声明

- **数据口径声明**：本单为 orchestrator 投递路由代码，无行情/持仓数据口径；测试数据全部为沙盒临时目录夹具（`safeio.V1_ROOT` 打补丁），实盘 `state/` 只读零触碰。
- **指标来源声明**：Evidence Matrix 全部数值为 2026-12-17 14:17–14:25 CST 实测命令 stdout，非推断；红→绿对照为同机同刻双跑。
- **未成交记录**：无未成交项。ambient 红（zcode 宿主探活 5 例 + m6 cron 竞态 2 例）与本单改动无关，证据见 E4。

---

## Evidence Matrix（原三节）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime (CST) | size (B) | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 -c "import wakeup; print(wakeup.pointer_for('DS-DEV-341','test')); print(wakeup.pointer_for('DS-DEV-341','dev'))"`（沙盒夹具含 R11 件） | **行为验收（test 选 QA 件 / dev 选通用件）**：test→`…R11-独立复核-测试质量2.md`、dev→`…QA阶段投递指针按stage选择-开发.md`、None→通用件；真机现态（无 R11 件）test→通用件（回退分支正确） | `orchestrator/v1/wakeup.py` | 14:17:19 | 27499 | `135be44ab9ff310635896e35849130e9` |
| E2 | `python3 -m unittest tests.test_wakeup_pointer_stage -v`（6 用例：test 有 R11 / test 无 R11 回退 / dev 忽略 R11 / 无命中模式串 / 多 R11 取末项 / 默认 None 不变） | **新测试全绿**：`Ran 6 tests … OK` | `orchestrator/v1/tests/test_wakeup_pointer_stage.py` | 14:17:10 | 4005 | `cbe9d73002a6bcb9b707b3e024a78d5b` |
| E3 | 主树备份修复版后 `git checkout HEAD -- wakeup.py`，同跑新测试 | **红→绿对照（RED 证据）**：`Ran 6 tests … FAILED (errors=5)`（HEAD 旧签名不接受 stage 形参）→ 恢复修复版后 `OK` | `/tmp/d341-wakeup-fixed.py`（备份） | 14:17 | — | — |
| E4 | `python3 -m unittest discover -s tests`（主树 341 修复在树） | **全量零新增红**：`Ran 258 tests … FAILED (failures=7)`：zcode 宿主探活 5 例（`/tmp/d340-wt` pre-341 同现 5 例）+ m6 cron 竞态 2 例（340 已归因）→ **零新增红** | 主树全量输出 | 14:2x | — | — |
| E5 | `/tmp/d341-wt`（pristine cb58091）`git apply --check` → `git apply` → `python3 -m unittest tests.test_wakeup_pointer_stage tests.test_wakeup` | **patch 干净可用**：`CHECK_OK`；apply 后 `Ran 27 tests … OK` | `虚拟团队/流转/patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch` | 14:19:55 | 6141 | `2f21340e5156f884ac7a72f1463de6b9`（SHA256 `ac45675c…4d0a0b0`） |

**E4 ambient 归因明细**：
- `test_zcode_adapters` 5 例（e5_deliver_accepted / e6_approval_signal / e6_session_not_found_permanent / hold_after_delivery_max_is_bounded / hold_after_delivery_waits_for_idle）：断言「常驻宿主不可用（FT_ZCODE_MODE=host）」，环境探活失败；`/tmp/d340-wt`（含 340 patch、无本单改动）同刻同跑同样 5 例红 → 与本单无关。
- `test_m6_e2e_drill` 2 例（diagnostic_missing_fields_tolerated / explode_keep_diagnostic_no_keyerror）：生产 crontab `*/5` advance_cron.sh 写 `state/wakeup.jsonl`+`history.jsonl` 与 drill E4 快照竞态（340 已归因，静态 worktree 通过）→ 与本单无关。

---

*开发（本会话） · 2026-12-17 · DS-DEV-341 交付；patch/证据均落 PM 可读落点；请转 DS-QA-318 独立复核。*
