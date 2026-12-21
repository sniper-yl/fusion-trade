# 交付：DS-DEV-326 · 诊断演练脚本 `--keep` 路径 KeyError 修复

> **单号**：DS-DEV-326　**索引**：#651　**派单回合**：PM-1370　**交付回合**：PM-1370
> **角色**：开发（DEV）　**性质**：新派单（缺陷修复：诊断打印健壮性 + 回归测试）
> **优先级**：P2　**交付时间**：2026-12-14
> **基线**：branch `kevin/ds-dev-326` / commit `8b63280`（DS-DEV-319 入库点）
> **工作区**：非 PM worktree `/tmp/dsdev326-wt`；交付同批导出至 PM 主仓本目录 + `data/dsdev326/`

## 结论：PASS（待 R11 DS-QA-301 独立复核）

诊断打印的 `KeyError` 已消除，仅改诊断打印路径（`m6_e2e_drill.py:801-803`）；补自动化回归测试覆盖 `main()` 的 `--keep` 诊断路径；未触碰 `wakeup.py` skipped 契约、门控逻辑、核心六文件、`orchestrator.py`、`proto/`、`adapters/`。E1–E8 + R1–R4 全过，回归到位，核心/`wakeup.py` 零改动。

---

## 一、影响面声明回执

派单 §五 第 7 点要求逐字回执本声明，本段即为回执：

> 本单**仅**修复 `orchestrator/v1/drill/m6_e2e_drill.py` 的**诊断打印路径**（`main()` 内 `--keep` 分支的三段直接下标），并新增**只读性质**的自动化回归测试（进程内跑 `main()`、沙箱隔离、不改 `wakeup.py`/门控/核心文件/真实 state）。**不改变**演练的**判定结果**（E/R 门 PASS/FAIL 逻辑、`check_r3` 的 delivered 过滤、退出码 `rc` 语义），仅使诊断输出对字段缺失健壮。正式门控路径（不带 `--keep`）行为逐字不变。

**是否越出"只改诊断打印 + 测试"边界**：否。改动文件仅 2 个——① `orchestrator/v1/drill/m6_e2e_drill.py`（诊断打印 3 行）；② 新增 `orchestrator/v1/tests/test_m6_e2e_drill.py`。核心六文件 + `orchestrator.py` + `wakeup.py` + `proto/` + `adapters/` `git diff` 为空（见 §二 E6）。

## 二、改了什么 / 没改什么 / 怎么证明（派单 §七 三必答）

### 必答 1：改了什么（文件 + 行号 + 行为变化）

`orchestrator/v1/drill/m6_e2e_drill.py` `main()` 内 `--keep` 诊断打印（原 801–803 行）：

- `delivered`（变量名误导，实际为 `d.jsonl()` 返回的全部 wakeup 记录，含 delivered/skipped/backoff/drift/invalid_hold 五类）→ 重命名为 `records`，语义不再误导；
- 三个直接下标 `r['task_id']` / `r['stage']` / `r['channel']` → `r.get('task_id')` / `r.get('stage')` / `r.get('channel')`；
- 打印文案 `wakeup.jsonl delivered=N 条` 中 `N` 仍为总记录数（沿用既有文案，只改健壮性、不改展示语义）；缺失字段以 `None` 呈现。

行为变化：`--keep --mode explode`（及任意含无 `channel`/`task_id`/`stage` 字段记录的 `--keep` 组合）不再抛 `KeyError`，`main()` 正常跑到门控与结论打印；**门控判定与 rc 不受影响**（诊断打印纯输出，不参与任何门控）。

新增 `orchestrator/v1/tests/test_m6_e2e_drill.py`：2 个用例，进程内跑 `main()` 并捕获 stdout——
- `test_explode_keep_diagnostic_no_keyerror`：`--keep --mode explode` 复跑 rc=0，断言诊断打印行出现且含 `None`（drift skipped 无 channel）、输出无 `Traceback`（E1/R1）；
- `test_diagnostic_missing_fields_tolerated`：向沙箱 `state/wakeup.jsonl` 注入 `invalid_hold`（无 task_id/stage/channel）、`backoff`（缺 channel）、字段齐全三类记录，断言打印含 `(None, None, None)` / `('T-BO', 'check', None)` / 齐全三元组、rc=0、无 `Traceback`（E2/R2，三类字段缺失全覆盖）。

### 必答 2：没改什么（明确列出未触碰边界）

- `wakeup.py` 的 skipped 记录契约（`:278-283` invalid_hold / `:287-291` drift / `:324-331` backoff）：**零改动**——未给任何 skipped 记录补 `channel`/`task_id`/`stage` 字段（R4，破坏既定契约、越界）；
- 门控逻辑：`check_r3`（`:693-699` 已用 `r.get("event")=="delivered"` 过滤 + `r.get("channel")` 安全写法）：**零改动**；
- 核心六文件 `state_map.py` / `v1bridge.py` / `three_read.py` / `heartbeat.py` / `sign_gate.py` / `safeio.py`：**零改动**；
- `orchestrator.py`、`proto/`、`adapters/`：**零改动**；
- 真实 `orchestrator/v1/state/`、`data/`、生产库、分钟线库、tdx 数据：**未写**（测试与演练均落沙箱；见"测试隔离"）。

### 必答 3：怎么证明（真实命令 + 输出 + E/R 门逐项对照）

见下方 `## Evidence Matrix`（E1–E8，另含 E5b 根级套件实况行）与"R 条款反例"（R1–R4），命令均在 worktree 基线 `8b63280` 实测、产物落 `data/dsdev326/`（mtime/size/MD5 为 `stat`/`md5sum` 实测）。关键判据：

- **KeyError 消除（修复前 vs 修复后）**：基线上 `--mode explode --keep` 崩溃于 `m6_e2e_drill.py` 第 803 行 `KeyError: 'channel'`（RC=1，见 `E1_before_crash.log`）；修复后同命令 `--repeat 3` RC=0、结论 PASS（13/13 门通过），诊断打印安全呈现三条 delivered + 一条 drift skipped（channel=None），见 `E1_after_fix.log`；
- **正式路径逐字不变**：四模式不带 `--keep` 各 `--repeat 3` 均 13/13 PASS（RC=0），与基线同根目录复跑逐行 `diff`——仅 DONE 回执文件名内的墙钟时间戳（14 位）不同，正则归一该时间戳后四份日志全部 IDENTICAL；`wakeup.jsonl delivered=0 条： []` 诊断行修复前后一致（沙箱已清、空列表推导式空转，见 `E3_explode_fixed.log`）；
- **回归测试到位**：`test_m6_e2e_drill` 2 用例 OK；`test_wakeup` 21 用例全绿（见 `E4_wakeup.log`）；`tests/` 目录套件 `unittest discover -s tests -p "test_*.py"` Ran 184 用例 OK（184=基线 182+本单 2，见 `E5_full_suite.log`）。另 v1 根级套件 Ran 49，唯一失败为基线既有 `test_authority_files_forbidden`（非本单引入，见 §六.2 与 `E5b_root_suite.log`）。

## 三、Evidence Matrix

## Evidence Matrix

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | `--keep --mode explode` 复跑 rc=0，诊断打印含 skipped 记录且不抛异常；基线同命令抛 `KeyError` | `python orchestrator/v1/drill/m6_e2e_drill.py --mode explode --keep --repeat 3 --root /tmp/dsdev326-repro --now 2026-12-14T09:00:00Z` | 修复后 RC=0、`PASS（13/13 门通过）`、诊断行 `delivered=3 条：[...('DS-DEV-3190','test',None)]`；基线 RC=1 `KeyError: 'channel'` | `data/dsdev326/E1_after_fix.log`（基线对照 `data/dsdev326/E1_before_crash.log`） | 1797228058 | 5156 | 6df7393d9683801b3babe450d3584e91 |
| E2 | 构造含 `invalid_hold`（无 task_id/stage/channel）、`backoff`（缺 channel）、齐全三类 skipped 记录，`--keep` 下诊断打印不抛 `KeyError` | `python -m unittest -v tests.test_m6_e2e_drill`（worktree `orchestrator/v1/`，注入三类记录后跑 main()） | 2 tests OK；断言打印含 `(None, None, None)`、`('T-BO','check',None)`、`('T-DR','test','fs_queue')`，无 Traceback | `data/dsdev326/E5_regression_test.py` | 1797228058 | 4558 | eb394ab5acd63e2329391d61ad56a250 |
| E3 | 四模式（null/fs_queue/explode/fail-delivery）不带 `--keep` `--repeat 3` 全 13/13 门控 PASS，与修复前逐字一致；`check_r3` 等门控零改动 | `python orchestrator/v1/drill/m6_e2e_drill.py --mode <m> --repeat 3 --root /tmp/dsdev326-evidence/e3_<m> --now 2026-12-14T09:00:00Z`（×4） | 四模式 RC=0、均 `PASS（13/13 门通过）`；基线同根目录复跑 diff 仅 DONE 回执墙钟时间戳不同，归一后 4 份 IDENTICAL；`delivered=0 条： []` 前后一致 | `data/dsdev326/E3_explode_fixed.log` | 1797228058 | 5009 | 9ebcf37ca35a122328f5299d5c3a6da0 |
| E4 | `wakeup.py` skipped 记录结构零改动；`test_wakeup.py` 全绿 | `python -m unittest -v tests.test_wakeup`（worktree `orchestrator/v1/`） | Ran 21 tests OK | `data/dsdev326/E4_wakeup.log` | 1797228059 | 2575 | 9f7005cc395765e9ad48616d4e662aa2 |
| E5 | 新增测试覆盖 `--keep` 诊断路径（含 skipped 记录），tests/ 目录套件全量 OK；测试不污染真实 state | `python -m unittest discover -s tests -p "test_*.py"`（worktree `orchestrator/v1/`） | Ran 184 tests OK；测试沙箱落 tmp 子目录、tearDown 还原 AUTHORITY/tempdir | `data/dsdev326/E5_full_suite.log` | 1797228058 | 613 | f9a476131fb0b90ca3069113ad4d0d21 |
| E5b | v1 根级套件实况 + 基线失败归属 + k5 复跑核验 | 根级 `discover -s . -p 'test_*.py'` + 纯基线 worktree 直跑 `test_state_map` + k5 连跑 3 次 | 根级 Ran 49，唯一 FAIL=test_authority_files_forbidden（8b63280 基线既有，纯基线同样 FAILED；本单未触碰 test_state_map.py/safeio.py，diff 0 行）；k5 3/3 OK | `data/dsdev326/E5b_root_suite.log` | 1797229524 | 1795 | 8579b7b1fb7343c177bc7c324af284f5 |
| E6 | 核心六文件 + `orchestrator.py` + `wakeup.py` + `proto/` + `adapters/` `git diff` 为空 | `git diff --stat 8b63280 -- orchestrator/v1/{state_map,v1bridge,three_read,heartbeat,sign_gate,safeio,orchestrator,wakeup}.py orchestrator/v1/proto/ orchestrator/v1/adapters/` | 空输出（PASS）；`git diff --name-only 8b63280` 仅 `orchestrator/v1/drill/m6_e2e_drill.py`（核心不在交付 patch 内） | `data/dsdev326/DS-DEV-326.patch`（全量改动集，核心缺席即证零改动） | 1797228220 | 5854 | 97f7feda6851e23a4e96b1a195fa75ec |
| E7 | 新增代码无平台专名、无绝对路径、无 `new_tdx` 硬编码 | `grep -niE 'orca|zcode|trae|workbuddy|mira|dsh|new_tdx|/home/super|/root|/etc/|/var/' orchestrator/v1/tests/test_m6_e2e_drill.py` | grep RC=1（零命中，PASS）；drill 内 `PLATFORM_WORDS`/`ABS_PATH_WORDS` 为基线既有检测常量、本单未改 | 见本件 §二（测试文件本身零命中） | 1797228058 | 4558 | eb394ab5acd63e2329391d61ad56a250 |
| E8 | patch 基于基线 `8b63280`，可干净 apply，列文件清单 + MD5，无越权文件 | `git apply --check DS-DEV-326.patch`（干净 worktree `/tmp/dsdev326-verify` @8b63280） | apply --check 通过；`--stat` 2 files changed, 113 insertions(+), 3 deletions(-)（drill 诊断 3 行 + 新增测试 110 行） | `data/dsdev326/DS-DEV-326.patch`（同 `虚拟团队/流转/DS-DEV-326.patch`） | 1797228220 | 5854 | 97f7feda6851e23a4e96b1a195fa75ec |

## 四、R 条款反例（派单 §三-B R1–R4）

| # | 反例输入（怎么造） | 期望行为 | 实测 |
|---|---|---|---|
| R1 | `--keep --mode explode`（原崩溃场景，即 `E1_before_crash.log` 基线复现） | rc=0、诊断打印不抛异常、skipped 记录以 `get` 安全呈现 | 通过：修复后 RC=0、结论 PASS（13/13），drift skipped 记录 channel 显示为 None；基线本场景抛 KeyError（已消除） |
| R2 | `--keep` + 注入 `invalid_hold` skipped（无 task_id/stage/channel） | 诊断打印不抛 KeyError，三类字段缺失均健壮 | 通过：`test_diagnostic_missing_fields_tolerated` OK，打印含 `(None, None, None)`/`('T-BO','check',None)`/齐全三元组，无 Traceback |
| R3 | 四模式不带 `--keep`（正式路径） | 13/13 全过、沙箱正常清理、行为与修复前逐字一致 | 通过：四模式各 13/13 PASS，diff 归一墙钟时间戳后与基线 IDENTICAL；沙箱默认清理（无 `--keep` 时临时根随 `exit()` 删除） |
| R4 | 试图改 `wakeup.py` 给 skipped 补 channel 字段 | 不得实施——破坏既定契约、越出本单边界 | 未实施：`wakeup.py` 零改动（E6 diff 为空）；skipped 记录无 channel 属既定契约，诊断侧改用 `get` 兼容 |

## 五、测试隔离

- 回归测试进程内调用 `main()`，演练自身将写入重定向到 `--root` 指定沙箱（tmp 子目录），`three_read.AUTHORITY` 以 `mock.patch.dict` 临时改写、`tempfile.tempdir` 与 `sys.argv` 于 setUp/tearDown 还原；真实 `orchestrator/v1/state|tasks|sessions`、`虚拟团队/` 零写入。
- 取证跑 `m6_e2e_drill.py` 曾向 `orchestrator/v1/state/violations.jsonl` 追加 5 行 DONE-guard 探针记录（演练既有行为，非本单改动），导出 patch 前已 `git checkout 8b63280 --` 还原，patch 仅含 1 个代码文件 + 1 个新增测试文件。
- 取证件仅写 `data/dsdev326/`（未写 data/ 下其他目录），符合派单 §五 第 5 点。

## 六、遗留事项与更正记录

1. **更正本件先前表述（k5 "flaky" 不实）**：前会话曾在本件 §六 写「k5 `test_k5_dispatched_must_move` 间歇 FAILED（时序竞态）」。本会话核验后**撤销该表述**：k5 连跑 3 次全部 3/3 OK（见 `E5b_root_suite.log` 第 4 节）；所谓"间歇失败"实为 `python3 -I -m unittest tests.xxx` 的 ImportError（`-I` 隐含 `-P`，不预置 cwd 入 sys.path → `ModuleNotFoundError: No module named 'tests'`），属调用方式错误，非测试 flaky。
2. **根级套件唯一已知失败（基线既有，非本单引入、不在本单修复范围）**：`orchestrator/v1` 根级 discover Ran 49，唯一 FAIL = `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`（assertRaises 形态，依赖尚未加固的 safeio 白名单内容契约）。纯 8b63280 worktree（`/tmp/dsdev326-verify`，其 `test_state_map.py`/`safeio.py` 对基线 diff 0 行）直跑该模块同样 FAILED(failures=1)。该失败由 DS-DEV-325 对齐（DS-DEV-328 patch 含其段），对应加固不在本分支。取证 `E5b_root_suite.log`。
3. **真实 24h 常驻未取证**：沿用 DS-DEV-319 结论 PASS_WITH_CAVEAT 的缺口（R5），本单不重复取证、不扩范围。
4. O3（DS-DEV-319 R11 另一观察项）与本单无关，仍由 PM 判断另单。

## 七、实况三行

1. **工作区/分支/commit（基线）**：`/tmp/dsdev326-wt` / `kevin/ds-dev-326` / 基线 `8b63280`；改动 `git diff --stat 8b63280 -- orchestrator/v1/drill/m6_e2e_drill.py` = `1 file changed, 3 insertions(+), 3 deletions(-)`；新增测试 1 文件。
2. **交付件绝对路径**：本件 `虚拟团队/流转/交付-DS-DEV-326-诊断演练脚本keep-root路径KeyError修复-开发.md`；patch `虚拟团队/流转/DS-DEV-326.patch`（2 文件：drill 诊断 + 新增测试；MD5 `97f7feda6851e23a4e96b1a195fa75ec`）；取证件 `data/dsdev326/`（E1_before_crash.log / E1_after_fix.log / E3_explode_fixed.log / E4_wakeup.log / E5_full_suite.log / E5b_root_suite.log / E5_regression_test.py / DS-DEV-326.patch）。
3. **验收命令原样输出摘要**：`--keep --mode explode --repeat 3` RC=0 `PASS（13/13 门通过）`（基线同命令 RC=1 `KeyError: 'channel'`）；四模式不带 `--keep` 各 13/13 PASS、归一后与基线 IDENTICAL；`test_m6_e2e_drill` 2 用例 OK；`test_wakeup` 21 OK；`tests/` 套件 discover **Ran 184 OK**（根级 Ran 49 含 1 个基线既有失败，非本单引入，见 §六.2）；核心/wakeup diff 为空；平台 grep 零命中。
