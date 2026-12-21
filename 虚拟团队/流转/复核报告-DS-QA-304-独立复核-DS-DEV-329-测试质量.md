# 复核报告：DS-QA-304 · 独立复核 DS-DEV-329（writeback.py `_atomic_write` 路由 `guard_write` 加固）

【复核报告】
产出会话：测试/质量（独立会话）
独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑命令与落盘输出。
复核对象：DS-DEV-329（索引 #654 / PM-1376 派单）交付件 `虚拟团队/流转/交付-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`（10,492 B，mtime 2026-12-14 17:21:39 +0800）+ `虚拟团队/流转/DS-DEV-329.patch`（4,283 B，MD5 `0eb6aa8c965f354ee6aa61aa81ffb4df`，mtime 17:06:40）+ 代码 `orchestrator/v1/writeback.py`（patch 后）+ `orchestrator/v1/tests/test_writeback.py`
对应复核单：`虚拟团队/流转/复核单-DS-QA-304-独立复核-DS-DEV-329-测试质量.md`（mtime 2026-12-14 17:44:58 +0800）
本报告 mtime：见落盘 stat；晚于交付件 17:21:39 与复核单 17:44:58（R11.1 时序通过）
复核性质：R11 独立复核（源码守卫路由加固；不改核心、不写实盘；沙箱副本复跑）
白名单任务：三读一核已完成——① 索引 #654 行已读（状态=待复核，R11 派单已落）② 台账 PM-1376 回合已读（已派发→待复核，DS-QA-304 派单 mtime 17:44:58）③ 交付件 mtime 17:21:39 已读；三源一致。

---

## 〇、复核环境（可复现）

```
mkdir -p /tmp/qa304-clean /tmp/qa304-base
git archive 125f7e3 | tar -x -C /tmp/qa304-clean    # 干净 worktree（基线 125f7e3）
git archive 125f7e3 | tar -x -C /tmp/qa304-base     # pristine 基线（零 diff 比对用）
cd /tmp/qa304-clean && git apply --check <patch>    # CHECK_RC=0
cd /tmp/qa304-clean && git apply <patch>            # APPLY_RC=0；2 文件 13+/26−
python3 -I /tmp/opencode/qa304_probe.py             # 反例探针（QA 自写）
```

探针脚本 `/tmp/opencode/qa304_probe.py`（QA 自写，与交付件自述隔离）；探针读写目标全部指向 `/tmp/qa304-clean` 副本内沙箱路径，未触碰 PM 主仓任何文件。

---

## 一、功能与测试（§五 正向门槛逐项独立复跑）

| # | 判据 | 独立复跑结果 | 判定 |
|---|---|---|---|
| 1 | `_atomic_write` 路由 `guard_write`，`_guard`/`_violation` 无残余引用 | worktree 内 grep `_guard\|_violation`（writeback.py）：零命中；patch diff 确认 `_violation`/`_guard` 删除 + `_atomic_write` 改调 `safeio.guard_write(str(path), op="write", content=content)` | ☑ |
| 2 | 索引写（`writeback.py:133`）与流水写（`writeback.py:143`）均经 `guard_write` | grep `_atomic_write(` 调用点 = 2 个（133/143），唯一写入口 `_atomic_write` → `guard_write`；两写点内容校验（行结构/列数/五列约束）实测生效（见反例 B1/B2） | ☑ |
| 3 | 幂等 + fail-closed | 幂等：重复写同一内容 sha256 不变（`101b1901be4f…`）；fail-closed：`guard_write(str(IDX), op="write")` 无 content → `SafeWriteError: ⛔ 白名单目标未提供内容参数` | ☑ |
| 4 | 边界不破：`DONE_*` / 台账 / 策略线索引行 | B3 `DONE_QA_PROBE.md` → 拒（`safeio.py:137` DONE_* 分支）且文件未创建；B4 台账 → 拒（`FORBIDDEN_PATHS`）且台账 MD5 零改动；SL 入口拒绝保留（`writeback.py:112-113` 抛 `WriteBackError`，`test_e6_sl_row_rejected` 覆盖） | ☑ |
| 5 | 真实 `violations.jsonl` sha256 不回退 | PM 主仓真实文件 sha256 探针前后均 `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`（与复核单登记基线一致）；worktree 沙箱副本探针后变化为探针自身违规留痕（正常行为，非污染主仓） | ☑ |
| 6 | 核心五文件零 diff | 全目录 diff（排除 `__pycache__`）仅 2 文件差异 = patch 边界；`safeio.py`/`wakeup.py`/`adapters/fs_queue.py`/`orchestrator/proto/` IDENTICAL；v1 下实际 yaml 为 `config/agents.yaml`（文档中 `state_machine.yaml` 路径名不存在，见观察项 O1）零改动 | ☑ |
| 7 | 平台 grep 零命中 | `zcode|trae|workbuddy|/home/super|subprocess` 在改动两文件仅命中文档自述行（`writeback.py:15` docstring「无平台专名…」），代码行零命中 | ☑ |

### E1/E5 独立复跑

- E1：`python3 -m unittest tests.test_writeback test_done_guard test_state_map` → **Ran 40 OK**（与交付件登记一致）
- E5a：`python3 -m unittest discover -s . -p 'test_*.py'` → **Ran 50 OK**
- E5b：`python3 -m unittest discover -s tests -p 'test_*.py'` → **Ran 198 OK**
- 复核单 §四 基线固有问题（`SignCloseIntegration` 的 `orchestrator.V1_ROOT` namespace AttributeError）：QA 复跑中未遇到（discover 模式未触发该集成路径）；若遇到按复核单口径处理，不归本单。

### 反例独立实测（探针 13 项，全 PASS）

| # | 反例 | 实测结果 |
|---|---|---|
| B1 | 索引状态格「待复核」→「已闭环」（非受控六词） | `SafeWriteError: ⛔ 索引状态值非法或非状态格变化（'待复核'->'已闭环'，DS-DEV-328）`；索引 MD5 前后一致 `98898b387c82…` 零改动 |
| B2 | 流水追加 6 列 / 4 列 | 均 `SafeWriteError: ⛔ 流水追加列数非 5（ got 6/4，DS-DEV-328）`；流水 MD5 零改动 `c16d0741fd51…` |
| B3 | `_atomic_write` 传 `DONE_*` 路径 | `SafeWriteError: ⛔ DONE_* 回执骨架禁写…`；文件未创建 |
| B4 | `_atomic_write` 传台账路径 | `SafeWriteError: ⛔ 权威文件禁写（骨架不持状态权…）：05-台账.md`；台账 MD5 零改动 `ed5679b344a6…` |
| 幂等 | 重复写同一内容 | sha256 前后一致 |
| fail-closed | 白名单目标无 content | `SafeWriteError` 拒 |
| 自举 | 违规留痕写 `violations.jsonl` | 留痕落盘（MD5 `f02aabe3…`→`768632…`）、记录结构完整（`op=write`、guard 字段）、无递归死锁——`_violations_log` 用 `Path.open` 直接写，不经 `guard_write`（`safeio.py:35-38`），自举风险不成立 |

### 取证件 Evidence Matrix 独立核对

`data/dsdev329/` 5 文件实测 MD5 与交付件矩阵逐项一致：`E1_through_E8.log` `d418d45ea3bb…` / `E2_through_E4.log` `c7cd139bbdde…` / `E5_full_suite.log` `ab14c54038f9…` / `E6_through_E8.log` `ef7a263e5a56…` / `patch_diff_stat.txt` `0eb6aa8c965f…`（= patch MD5）。

---

## 二、红线与约束

| 项 | 核查 | 判定 |
|---|---|---|
| R1–R12 红线 | 写路径守卫路由加固使白名单内容校验对 writeback 生效（强化而非削弱）；`data/` 未触碰；无 `git add .`（本会话零 commit/push）；无复制生产库（worktree 为 git archive 导出）；不碰在办任务副本（无同名工作副本）；复权口径无关本单；检索后裁决（PM 粗评已先行，本报告独立复核） | 无触碰 |
| R11.1 | 报告首屏三要素（复核单号 DS-QA-304 / 被复核单号 DS-DEV-329 / 复核人角色=测试质量）齐备；报告 mtime 晚于交付件 17:21:39 与复核单 17:44:58 | 通过 |
| C1–C8 约束 | C1 边界：仅改 `writeback.py` + `tests/test_writeback.py`（全目录 diff 实证）；C2 回执权属：DONE_* 仍被拒（B3）；C3 patch 三源一致（见下）；C4 无残留 patch.new；C5–C8 平台无关/文档同步等：无违反 | 无违反 |

**C3 裁决**：patch MD5 独立重算 `0eb6aa8c965f354ee6aa61aa81ffb4df`（4,283 B）= 交付件 Evidence Matrix = 复核单登记，三源一致，无 stale 字段。

**偏差 1 独立裁决（_guard 删除安全性）**：删除安全。① `guard_write` 完整继承 `_guard` 两项拦截（`DONE_*`→`safeio.py:137`、台账→`FORBIDDEN_PATHS` 实测 B3/B4 拒）；② 异常类型变更（`WriteBackError`→`SafeWriteError`）的唯一调用方 `orchestrator.py:751-755` 捕获子句为 `except (writeback.WriteBackError, safeio.SafeWriteError, OSError…)`，双类型同时覆盖；全库 grep 无其他 `writeback.` 调用方；③ `writeback_close` 的 SL 入口拒绝保留（`writeback.py:112-113`，抛 `WriteBackError`，`test_e6_sl_row_rejected` 覆盖「SL 行拒绝」）。`_guard`/`_violation` 删除后零残余引用（grep 实证）。

**偏差 2 独立裁决（test_r3 断言语义）**：非覆盖退化。原三层语义：① 抛异常——异常类型由 `WriteBackError` 改 `SafeWriteError`（路由后真实行为，测试如实跟进）；② 台账零改动——`assertEqual(md5(REAL_LEDGER), self.ledger0)` 保留；③ 违规留痕含"台账"——`vlog.exists()` + 留痕记录断言保留。`writeback_close` 自身仍抛 `WriteBackError` 的语义（入口拒绝类：SL 行、索引行找不到）由 `test_e6_sl_row_rejected`、`test_r2_index_row_missing` 等覆盖，且 `orchestrator.py:755` 双捕获兼容。判定：测试语义完整，无退化。

---

## 三、观察项（不构成打回）

- **O1（文档口径）**：复核单 §五-6 与交付件 §一 引用 `state_machine.yaml`，该文件在仓库与 git 树 125f7e3 中均不存在（v1 下实际 yaml 为 `config/agents.yaml`，零改动）。系文档路径笔误，不影响"核心文件零 diff"实质判据（全目录 diff 仅 patch 两文件）。建议 PM 修正文档路径写法。
- **O2（grep 模式差异）**：交付件 E8 用 5 词模式（`orca|zcode|workbuddy|mira|dsh`），QA 用更宽模式（含 `trae|/home/super|subprocess`），仅命中文档自述行——实质结论一致（代码零平台专名），模式宽窄差异不影响判定。

---

## 结论：PASS（放行）

复核单 §五 正向 7 项全 ☑；反例 B1–B4 + 幂等 + fail-closed + 自举 13/13 PASS；E1 40 OK / E5 根级 50 OK + tests/ 198 OK；PM 主仓真实 violations sha256 前后一致；核心文件零 diff；两偏差独立裁决均为安全/无退化。**放行 DS-DEV-329 进入结案评审**。

---

## 四、复现命令与证据

```bash
# 干净 worktree + patch
git archive 125f7e3 | tar -x -C /tmp/qa304-clean
cd /tmp/qa304-clean && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-329.patch
# E1 / E5
cd /tmp/qa304-clean/orchestrator/v1
python3 -m unittest tests.test_writeback test_done_guard test_state_map   # Ran 40 OK
python3 -m unittest discover -s . -p 'test_*.py'                          # Ran 50 OK
python3 -m unittest discover -s tests -p 'test_*.py'                      # Ran 198 OK
# 反例探针（QA 自写）
python3 -I /tmp/opencode/qa304_probe.py                                  # 13/13 PASS
# 核心零 diff
diff -rq /tmp/qa304-base /tmp/qa304-clean | grep -v __pycache__          # 仅 2 文件
# violations 前后
sha256sum orchestrator/v1/state/violations.jsonl                          # be31ee82… 前后一致
```

证据落盘：`/tmp/qa304-evidence/b_counterexamples.log`（探针全输出）。

## 五、本复核产生文件

1. `虚拟团队/流转/复核报告-DS-QA-304-独立复核-DS-DEV-329-测试质量.md`（本报告）
2. `orchestrator/v1/sessions/qa/DONE_DS-DEV-329.md`（QA 执行方自落盘回执，front-matter `task_id` / `stage: test` / `role: qa`）

未改动任何交付代码、既有文档、索引、台账、流水、卡片；未 commit/push。
