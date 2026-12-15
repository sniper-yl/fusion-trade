# 复核报告｜DS-QA-307（独立复核 DS-DEV-330 返工轮）

- 复核单号：DS-QA-307
- 被复核单号：DS-DEV-330（索引 #655，全自动任务流转架构 P1~P3 收尾 · **返工轮**）
- 复核人角色：测试/质量（QA，独立 R11）
- 产出会话：测试/质量
- 复核时间：2026-12-15 13:50 +0800
- 复核对象：`虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-15 13:10:53 +0800，24036B，返工轮）
- 关联派单：`虚拟团队/流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-14 17:28:15 +0800）
- 关联复核单：`虚拟团队/流转/复核单-DS-QA-307-独立复核-DS-DEV-330-测试质量.md`（mtime 2026-12-15 13:24:51 +0800）
- 前置复核：`虚拟团队/流转/复核报告-DS-QA-305-独立复核-DS-DEV-330-测试质量.md`（FAIL，§7 放行前置）
- 基准 commit：`125f7e3`（PM-1375）；patch `虚拟团队/流转/DS-DEV-330.patch`（sha256 `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327`）

> **独立性声明（R11 必填）**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。本报告不采信 PM-1384 粗评结论（其结论与本报告一致纯属独立复跑同向，非采信所致）。
>
> **结论：PASS_WITH_CAVEAT** —— QA-305 三项阻断（B1/B2/B3）经独立复跑**全部归零**，B1 立法边界经逐行+实测核验**未被突破**；余 2 项 CAVEAT 均为**交付件文案与事实不符**（证据口径），非代码缺陷、非阻断。

---

## 一、复核环境与复跑命令（可复现）

| 项 | 值 |
|---|---|
| 解释器 | `/home/super/workbuddy/fusion-trade/.venv/bin/python`（repo venv，Python 3.14.10） |
| pytest | 9.2.0（`configfile: pytest.ini`，`rootdir` = worktree 根） |
| 独立 worktree | `/tmp/dsqa307_wt`（`git worktree add --detach` @ `125f7e3`），patch 后 |
| 对照 worktree | `/tmp/dsqa307_base`（pristine `125f7e3`）、`/tmp/dsqa307_head`（pristine `5e401c1` = 当前 HEAD，含 DS-DEV-331、不含 DS-DEV-330） |
| 复跑命令 | `cd <wt>/orchestrator/v1 && $PY -m pytest tests -q` |

> **⚠️ CWD 口径说明（复跑者必读）**：`orchestrator/v1/tests/` 内 4 个测试文件用**裸 import**（`import safeio` / `import v1bridge`），故 suite **必须在 `orchestrator/v1/` 目录下**以 `python -m pytest tests -q` 运行（`python -m` 会把 CWD 置于 `sys.path[0]`）。在 worktree **根目录**跑 `pytest orchestrator/v1/tests` 会以 `ModuleNotFoundError: No module named 'safeio'` **在 collection 阶段失败**（本复核首轮即踩此坑，已复现并纠正）。交付件 §六 复现步骤给的正是 `cd .../orchestrator/v1 && $PY -m pytest tests -q`，**口径正确**；此处仅为复跑者提示，不构成交付件缺陷。

---

## 二、QA-305 三项阻断逐项复核（B1/B2/B3）

### B1 · 4 守卫测试回归 —— ✅ 归零（独立复跑）

| 阶段 | 命令 | 复核方实测结果 | 与 QA-305 基线对照 |
|---|---|---|---|
| 基线（pristine `125f7e3`） | `pytest tests -q` @ `orchestrator/v1` | **207 passed, 6 subtests passed**（12.30s） | ✅ 与 QA-305 基线数字**完全一致** |
| 打 patch 后 | `git apply DS-DEV-330.patch` → 同命令 | **207 passed, 6 subtests passed**（11.81s） | ✅ 零新增失败、零丢失用例 |

4 个守卫测试**逐项**复跑（patch 后）：

| 守卫测试 | 结果 |
|---|---|
| `test_adapters.py::TestLoader::test_real_config_file_loads` | PASSED |
| `test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file` | PASSED |
| `test_zcode_adapters.py::TestLoaderWiring::test_e8_platform_names_only_in_zcode_modules` | PASSED |
| `test_zcode_adapters.py::TestLoaderWiring::test_unknown_type_still_placeholder` | PASSED |

（`4 passed in 0.24s`，pytest 9.2.0）

**B1 立法边界硬核查（PM-1382 §五 授权边界）—— 逐条实测，均未被突破：**

| PM-1382 §五 硬边界 | 复核方实测方法 | 结果 |
|---|---|---|
| **不得删测试** | 两测试文件 `def test_` 名称集合 `diff`（基线 vs patch 后） | `test_adapters.py` 41→41、`test_zcode_adapters.py` 25→25，**集合 diff 为空**（NO_TEST_REMOVED_OR_ADDED）—— 零删除、零改名、零新增 |
| **不得放宽其他断言** | 断言**种类**普查（`assertEqual/assertIn/assertNotIn/assertIsInstance/...`）前后对比 | `test_adapters.py` 断言行数 103→103、种类计数**逐项不变**；`test_zcode_adapters.py` 80→83，且为**净增强**：`assertNotIn` 10→**11**、`assertIsInstance` 2→**3**、`assertEqual` 11→**12**。**无任何断言种类被降级**（无 `assertEqual→assertTrue`、无 `assertIn→assertTrue` 等弱化） |
| **白名单仅 `zcode_*` + `orca_cli`** | 读 patch 后 e8 守卫源码 + 实测全目录 | `allow = {"zcode_cli.py", "zcode_app.py", "orca_cli.py"}`；实测 `adapters/` 下仅 `zcode_app.py`/`zcode_cli.py` 两个 `zcode_*` 文件——**收窄 `startswith("zcode_")`→显式 `allow` 未丢失任何现有覆盖** |
| **其余 PLATFORM_WORDS 强度不降** | 6 词全目录实测 | `PLATFORM_WORDS = ("orca","zcode","trae","workbuddy","mira","dsh")`。e8 对非白名单文件全 6 词零命中；白名单 `orca_cli.py` **二次回查**其余 5 词，实测 `trae/workbuddy/mira/dsh/zcode` 命中均为 **0**。非白名单文件 `base.py`/`fs_queue.py`/`__init__.py`/`loader.py`/`null.py` 全 6 词 **clean**。**强度实质不降**（`orca_cli.py` 仅豁免 `orca` 一词，其余 5 词仍须零命中） |
| **改动行逐文件列明 + 立法依据** | 读交付件 §1.2 | §1.2 对 **4 处授权断言逐条**给出「改动文件 / 改动内容 / 立法依据 / 强度不降理由」四列；另披露 `test_zcode_adapters.py` 增 `sys.path.insert` 一行属伴随改动并单列。**满足 PM-1382 §五「前置」要求** |

**架构合法性独立验证**：`loader.py:64-80` `_adapter_class()` 以 `importlib.import_module(f"adapters.{typ}")` **动态导入同名模块**，故新增通道的唯一合规路径确为在 `adapters/` 下建同名模块并导出 `ADAPTER_CLASS`。复核方实测 `orca_cli.py` 确有 `ADAPTER_CLASS = OrcaCliAdapter`。→ **PM-1382 判定「立法死锁（非实现 bug）」成立**，本轮按白名单扩展守卫断言是唯一既不改架构又保持测试绿的路径。

**`test_unknown_type_still_placeholder` 样本置换的正当性**（本轮唯一改动测试**语义**之处，须专项判定）：原样本 `orca_cli` 在 `orca_cli.py` 落地后由 `_adapter_class()` **动态解析为真实适配器**，故不再是"未知类型"；置换为 `never_registered` 合法。复核方实测 `adapters/` 下**不存在** `never_registered.py`，故该样本仍是真·未知类型，**断言语义未被偷换**。

> **结论：B1 归零，且立法边界未被突破。**

### B2 · patch 封包完整性 —— ✅ 归零

| 校验项 | 复核方实测 |
|---|---|
| patch sha256 | `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327`（与交付件 §五 声明一致） |
| `git apply --numstat` 路径数 | **38**（`diff --git` 头 **38** 个，一一对应） |
| 封包必含项 | `scripts/advance_cron.sh` ✅（路径 #36）、`P1-2-hold_wakeup↔wakeup-equivalence.md` ✅（#37）、`P1-2-hold_wakeup-deletion-manual.md` ✅（#38） |
| 落盘状态 | `git apply --check` → OK；`git apply` → OK；worktree 落地 38 路径（29 D / 5 M / 4 新增），`git status --porcelain | wc -l` = 38 |
| E6 字节一致性 | `git apply --reverse --check` 通过 → **patch 与交付状态字节级一致** |
| `data/` 证据目录 | `data/dsdev330/` 未进 git（`git ls-files data/dsdev330/` 为空）✅ 符合 AGENTS.md 硬规矩 2 |
| manifest 校验 | `sha256sum -c data/dsdev330/dsdev330_manifest.sha256` → **36/36 全部成功**；manifest 自身 sha256 `b34d5028aae5b2541b93ec290f6cf293add686beed8520bb35549527623288a1`、size 4291B，与交付件声明**完全一致** |
| done_inbox 快照完整性 | `sha256sum -c data/dsdev330/done_inbox_manifest.sha256` → **29/29 全部成功**，且快照条目**恰为**被删的 29 个 JSON |
| 交付件自述封包数 | 声明「38 路径」→ 与实测一致 |

> **结论：B2 归零。**

### B3 · 证据真实性 —— ✅ 归零（含 PM 口径澄清的独立裁决）

**（a）QA-305 所指「交付证据失真」——已解除。** 复核方独立复跑并落盘真实输出：

| 项 | 复核方实测 |
|---|---|
| 交付件 E1（基线全量） | 声明 `207 passed, 6 subtests passed in 10.65s` → **复跑一致**（207/6） |
| 交付件 E5（patch 后全量） | 声明 `207 passed, 6 subtests passed` → **复跑一致**（207/6） |
| 交付件 E2 | `LOADER_SELFCHECK_OK True` ✅ |
| 交付件 E3 | 13/13 ✅、`ORCA_CLI_MATRIX_OK` ✅ |
| 交付件 E4 | `wakeup.py --once` EXIT=0 → **复核方实跑 EXIT=0**（无输出） |
| §六 step 2c 定向套件 | 声明 66 → **复跑 66 passed** ✅ |

**（b）PM 口径澄清的独立裁决（复核单 §三.1 ⚠️ 项）—— QA 独立确认，澄清成立。**

PM 称：QA-305 的「597 collected」是**仓库根 `tests/`** 计数，而 B1/B3 的 207+6 是 `orchestrator/v1/tests` 计数，二者不同目录。复核方**两条口径各自独立复跑**（同一 worktree、同一 venv、仅 CWD 不同）：

| 口径 | 目录 | 基线（pristine `125f7e3`） | patch 后 | 判定 |
|---|---|---|---|---|
| 口径①`orchestrator/v1/tests` | `orchestrator/v1/` | **207 passed, 6 subtests** | **207 passed, 6 subtests** | ✅ 完全一致，零回归 |
| 口径②仓库根 `tests/` | worktree 根 | **50 failed, 528 passed, 1 skipped, 18 errors**（597 collected） | **50 failed, 528 passed, 1 skipped, 18 errors**（597 collected） | ✅ **前后逐项完全相同** |

→ **口径澄清成立**：QA-305 B3 以根 `tests/` 的 597 计数判「交付证据失真」，而交付件 E1/E5 用的是 `orchestrator/v1/tests` 的 207+6 口径，**两条口径各自内部自洽**。且复核方实测根 `tests/` 的 50 failures 在**打 patch 之前即存在**（基线同因），**与本 patch 无因果关系**，交付件**未**把它登记成本单引入（QA-305 批评的「登记为基线既有失败」这一 CI 反模式写法，在本轮交付件中已按 D-2 撤回处理）。**B3 归零。**

**（c）D-2「原表述撤回」登记核验**：交付件 §二 B3 行明载「原 E1 撤回；在 clean worktree 按 QA 同口径重跑并落盘真实输出（含 totals）」，且 §1.3 引用 Martin Fowler《Continuous Integration》「99.9% green is still red」作为不再容忍非零失败的理由。**登记到位**（惟其**残留**见 §五 CAVEAT-1）。

> **结论：B3 归零。**

---

## 三、P1-1 / P1-2 / P1-3 / P2 / P3 逐项复核

| 项 | 交付件声明 | 复核方实测 | 判定 |
|---|---|---|---|
| **P1-1** orca_cli.py | 新增 +193 行 | patch numstat `193 0`；文件 193 逻辑行（`wc -l`=192，末字节 `0x72`='r' 无尾换行，故逻辑行 193 —— **声明成立**） | ✅ |
| **P1-1** agents.yaml | +3 行 | numstat `3 0`；实测 pm/dev/qa 三角色链中 `orca_cli` 置于 `zcode_*` 与 `fs_queue` 之间，`fs_queue` 兜底保留（合 `loader.py` §7 链尾追加设计） | ✅ |
| **P1-2** wakeup.py | +2 行 | numstat `2 0`；实测**仅**新增 `--once` 参数（派单 §二 允许「若必要」） | ✅ |
| **P1-2** 等价性对照 | 两份 P1-2 文档 | 均落盘；对照表逐维给出（卡片解析/承接角色/写入口径/退避等），并**诚实标注差异**：BUSY-SKIP（agent list 探测）未迁入（wakeup.py 退避已覆盖） | ✅ |
| **P1-3** advance_cron.sh | +45 行 | numstat `45 0`；脚本 `45` 逻辑行（`wc -l`=44，无尾换行）；`set -euo pipefail` + CONFIG/RUNTIME 预检 + `exec` 调 `wakeup.py --once`；权限 755 | ✅ |
| **P1-3** 实跑 | E4 同链路 | 复核方**直接实跑** `bash scripts/advance_cron.sh` → EXIT=0；并以 `WAKEUP_CONFIG/WAKEUP_RUNTIME/WAKEUP_SCRIPT/WAKEUP_PYTHON` 覆盖到 worktree 路径复跑 → EXIT=0 且写入 worktree state | ✅ |
| **P2** zcode_bridge.py | +9 / −35 | numstat 实测 **`9 36`**（见 CAVEAT-3）；语义核验：baseline `run_once()` **第 220 行有 `collect_done()` 调用** → patch 后**该调用点已删除**（全仓 `collect_done` 仅剩定义 + DEPRECATED 注释两处，**零活调用**）；`collect_done()` 函数体**保留**未删（合「只删 DONE 代写，不删函数体」） | ✅（行数微差见 CAVEAT-3） |
| **P3** done_inbox 清理 | 29 个 | 基线 29 个 JSON → patch 后**目录整体移除**（`ls` → No such file or directory），29 条删除路径**全部**在 patch 内；29/29 快照 sha256 校验通过 | ✅ |

**P3 运行时安全性专项**（复核方主动构造探针，非交付件自述）：
- 消费侧 `orchestrator/v1/orchestrator.py:358-359` `inbox_dir.glob(...)` —— 目录缺失时实测 `Path.glob()` 返回**空列表、不抛异常**（Python 3.14），消费侧**容忍目录不存在**；
- 生产侧 `orchestrator/proto/orchestrator.py` `dest_dir.mkdir(parents=True, exist_ok=True)` —— 运行时**按需重建**目录。
→ **删除 done_inbox 目录不引入运行时缺陷。**

---

## 四、零越权边界实测（派单 §二「禁止改清单」逐文件核对）

复核方以 `git diff --numstat 125f7e3` 对派单 §二 禁改清单**逐文件实测**（应全为 0）：

| 禁改文件 | 实测 diff 行数 |
|---|---|
| `orchestrator/v1/safeio.py` | **0** |
| `orchestrator/v1/writeback.py` | **0** |
| `orchestrator/v1/state_map.py` | **0** |
| `orchestrator/v1/adapters/fs_queue.py` | **0** |
| `orchestrator/v1/adapters/zcode_app.py` | **0** |
| `orchestrator/v1/adapters/zcode_cli.py` | **0** |
| `orchestrator/v1/adapters/loader.py` | **0**（**架构未被改**——B1 走测试白名单而非改 loader） |
| `orchestrator/v1/adapters/null.py` | **0** |
| `orchestrator/v1/drill/m6_e2e_drill.py` | **0**（patch 不含 `drill/` 任何路径） |
| `orchestrator/v1/orchestrator.py` | **0** |
| `虚拟团队/流转/00-任务闭环索引.md` | **0** |
| `虚拟团队/流转/01-任务变更流水.md` | **0** |
| `虚拟团队/05-台账.md` | **0** |

**crontab 零改动实测**（派单 §二「crontab 其他行不动」「只动 hold_wakeup.py 一行」）：复核方**只读** `crontab -l` —— 共 **9 行**，`hold_wakeup.py` 行（第 9 行）**仍在位**（合 C4「本单不执行下线」）；第 4 行仍指向现役 `~/.orca/wb-sign-notify/advance_cron.sh`（非仓库 `scripts/` 版，合「本单不装」）。**crontab 未被本单改动。**

**`~/.orca/wb-sign-notify/` 零改动**：`hold_wakeup.py` 仍在（mtime 2026-12-11，**未被触碰**），合 C4。

**`data/` 供给侧事实**：patch 内**零** DB 引用（`fusiontrader.db`/`store_str_minute_history.db`/`sqlite3`/`INSERT`/`UPDATE`/`DELETE FROM` 全零命中）；交付件 §五 三必答声明「未写生产库、`data/store_str_minute_history.db` 未打开」与实测一致。复权口径未触及（patch 无 `adj_factor`/`level_tag`）。**数据面零影响。**

> **结论：零越权边界实测全部通过。**

---

## 五、CAVEAT（本轮新发现 · 均为交付件文案/事实层，非代码缺陷）

### CAVEAT-1（一般 · 建议随单更正或另单）· P1-2 两份文档**沿用**了本轮被要求撤回的 D-2 旧口径

**事实**（复核方实测）：交付件 §二 B3 行已按要求登记「原 E1 撤回」，并引 Fowler「99.9% green is still red」说明不再容忍非零失败。但本轮 patch **新增**的两份 P1-2 文档中：

| 文件 | 行 | 现文 |
|---|---|---|
| `P1-2-hold_wakeup-deletion-manual.md` | 12 | `| 1 | wakeup.py 全量测试通过（194/198，4 失败为 orca_cli 注册预期后果） | \`python -m pytest tests/ -q\` | ✅ |` |
| `P1-2-hold_wakeup↔wakeup-equivalence.md` | 45 | `1. wakeup.py 全量测试通过（194/198，4 失败为 orca_cli 注册预期后果）` |

**问题**：该表述与**实测事实**矛盾——本轮 patch 后实跑为 **207 passed, 6 subtests，零失败**（无 194/198 之说）；且「4 失败为**预期后果**」正是 QA-305 B3 与 D-2 明确**要求撤回**的 CI 反模式写法（把失败登记成"可接受的预期"）。即：**撤回动作在交付件 §二 做到了，但同一轮新增的两份交付文档把旧口径原样带了回来**，形成交付件内部自相矛盾。

**影响**：不触及代码、不影响 207/207 绿线；但这两份文档是**后续删除 `hold_wakeup.py` 的执行前置手册**（其前提 1 直接决定"能否删"），前提条件写着一条与事实不符、且暗示"允许 4 个失败"的判据，会误导后续执行。

**建议**：更正为「207 passed, 6 subtests，零失败（patch 后，clean worktree @125f7e3 实测）」，并删去"4 失败为预期后果"表述。

### CAVEAT-2（一般 · 建议随单更正）· 交付件 §五 所列 D-3「`m6_e2e_drill` 对 `collect_done` 的历史引用未净空」**与事实不符**

**事实**（复核方实测）：交付件 §五「未成交/未执行记录」第 ③ 条称 `m6_e2e_drill` 对 `collect_done` 的历史引用未净空。实测：

- `grep -c 'collect_done' orchestrator/v1/drill/m6_e2e_drill.py` = **0**（patch 后 worktree）
- git 历史同样为 0：`125f7e3`→0、`8b63280`→0（`m6_e2e_drill` 仅此两次改动）
- 全仓 `collect_done` 实际残留仅 2 处，均在 `orchestrator/proto/zcode_bridge.py`：**函数定义**（:152）与 **DEPRECATED 注释**（:193）——**零活调用**（合 C3「保留函数体 + 标注废弃」的设计意图）

**真实残留**是 `m6_e2e_drill.py:201` 的一个**路径字符串** `state/done_inbox/DS-DEV-3190__dev.json`（演练夹具文件名），**非 `collect_done` 调用**。

**影响**：陈述与事实不符；若照此登记另单，会指向一个不存在的问题，浪费复核资源。

### CAVEAT-3（轻微 · 建议随单更正）· `zcode_bridge.py` 行数声明 −35 vs 实测 −36

**事实**：交付件 §1.1 表格第 4 行声明 `+9 / −35`；复核方 `git diff --numstat 125f7e3` 实测 **`9 36`**（`git diff --stat`：`1 file changed, 9 insertions(+), 36 deletions(-)`）。

**影响**：纯计数笔误，不改变 P2 的实质判定（已删除调用点、保留函数体，见 §三）。P1-1/P1-2/P1-3 三项行数声明经实测**均准确**（193/3/2/45）。

---

## 六、QA-305 CAVEAT C1–C4 关闭状态核验

| QA-305 项 | 要求 | 复核方实测 | 关闭 |
|---|---|---|---|
| **C1** D-2 口径错误 | 更正「31」→「29」、更正「SL-DE-900 不在删除清单」 | 实际删除 **29** 个且**包含** `SL-DE-900__test.json`；交付件 §二 C1 行已更正为「29（含 SL-DE-900）」。**并经复核方独立核「29 条是否都该删」**：28 条在索引系统线任务表中状态均为**结案**（逐条 grep 状态列确认），`SL-DE-900` 为策略线测试单，按台账 PM-1058 已清理结案。**删除对象全部为已结案单，无在办单被删** | ✅ 关闭（惟 P1-2 文档残留旧口径，见 CAVEAT-1） |
| **C2** D-1 口径混乱 | 统一 probe 状态口径 | `base.py:17` `PROBE_STATUSES = ("alive","needs_attention","dead","unknown")`（**基线即存在**，非本单新增）；`orca_cli.py` 实测映射到 `dead`/`unknown`/`alive`/`needs_attention` 四态。口径已统一 | ✅ 关闭 |
| **C3** 死代码 | `collect_done()` 易误导后续维护 | 函数体**保留** + 加 `DEPRECATED DS-DEV-330 P2` 标记；**零活调用**（已核）；`safeio` 机械拒写 `DONE_*`（`m6_e2e_drill` 守门即验证此不变量） | ✅ 关闭（交付件 D-3 的**表述**不准确，见 CAVEAT-2） |
| **C4** hold_wakeup / crontab 未下线 | 确认**不在本单执行**，登记另单待办 | 实测：`hold_wakeup.py` 仍在 `~/.orca/wb-sign-notify/`（mtime 2026-12-11，未触碰）；crontab 第 9 行**仍在位**；交付件 §一 P1-2 明载「本单不执行」+ 前置条件（advance_cron.sh 连续 7 天无告警 + PM 确认）+ 删除手册。**按复核单 §三.6 登记为另单待办**（见 §七） | ✅ 关闭（转另单待办） |

---

## 七、另单待办登记（不属本单执行范围）

| # | 事项 | 依据 | 状态 |
|---|---|---|---|
| 1 | `~/.orca/wb-sign-notify/hold_wakeup.py` 删除 + crontab 第 9 行下线 | 派单 §二 + QA-305 C4 + 交付件 §一 P1-2 | **本单不执行**；前置 = advance_cron.sh 连续 7 天无告警 + PM 确认。**待 PM 另派单** |
| 2 | crontab 第 4 行改指仓库 `scripts/advance_cron.sh` | 交付件 §一 P1-3（现役仍指 `~/.orca/.../advance_cron.sh`） | **本单不执行**（"本单不装"）；待 PM 另派单 |
| 3 | 交付件 P1-2 两份文档旧口径更正（CAVEAT-1） | 本报告 §五 CAVEAT-1 | 建议随 DS-DEV-330 结案前更正，或另立文档单 |
| 4 | 交付件 §五 D-3 陈述更正（CAVEAT-2）、§1.1 行数笔误更正（CAVEAT-3） | 本报告 §五 CAVEAT-2/3 | 建议随 DS-DEV-330 结案前更正 |

---

## 八、红线逐条复核（`纲领/04-红线与约束.md` R1–R12 + R11.1）

> 本单为**代码单**，R11 适用（已由测试/质量独立产出）。以下逐条判定，附实测证据。

| 红线 | 判定 | 依据 |
|---|---|---|
| **R1**（数据不填充/不插值、不造数） | ✅ 符合 | patch 零 DB 引用、零数据写入；done_inbox 29 条为**快照后删除**（先 sha256 后删，29/29 校验通过），内容零修改 |
| **R2** | ✅ 符合 | 本单不涉策略选股/交易执行；§五 三必答已声明无信号无成交口径 |
| **R3** | ✅ 符合 | 本单不涉回测/因子 |
| **R4**（盘后与实时同一份 `indicators/` 代码） | ✅ 符合 | patch **零**触及 `indicators/`、零触及指标计算（无 MA/ATR/量比） |
| **R5** | ✅ 符合 | 本单不涉复权口径（零 `adj_factor`/`level_tag` 触及），**未引入第三套复权口径** |
| **R6** | ✅ 符合 | 本单不涉容量/流动性约束 |
| **R7** | ✅ 符合 | 结论/历史报告未被改动（`复核报告-DS-QA-305`、历史结案件 diff=0）；§零 C1 纠错系**本轮交付件自身**文案，非改他人结论 |
| **R8** | ✅ 符合 | 适配器注册经 `agents.yaml` 配置化（`loader.py` 设计），符合"换平台只改 yaml 不改核心" |
| **R9** | ✅ 符合 | 本单不涉交易时段/涨跌停 |
| **R10** | ✅ 符合 | 本单不涉集合竞价 |
| **R11**（独立复核仅测试/质量产出） | ✅ 符合 | 本报告由**测试/质量会话**独立产出；首屏含「产出会话：测试/质量」；mtime 晚于派单（12-14 17:28）与复核单（12-15 13:24）；全部数字经独立重跑 |
| **R11.1** | ✅ 符合 | 无"先写再让测试签名"情形；本报告未引用 PM 粗评或开发自述作为证据 |
| **R12** | ✅ 符合 | 交付件未出现 `DS-` 前缀任务号误用于策略线（`SL-DE-141`/`SL-DE-900` 均为**既有真实策略线单号**，非伪造） |

**约束 C1–C8**：本单不涉 C1–C8 所辖的数据/选股/风控面（派单 §二 已确认范围为适配器/脚本/配置），逐条核对**无触碰**。

**数据抽查**：本单**不涉及**落库数据与指标重算（无数据写入面），故 R11 格式模板中的「数据抽查 / 指标抽查 / 口径校验抽查」三项**不适用**（N/A），非"跳过"——已由 §四「数据面零影响」实测（patch 零 DB 引用、`store_str_minute_history.db` 未打开）代证。

---

## 九、结论

**PASS_WITH_CAVEAT**

**放行依据**：
1. QA-305 三项阻断（B1/B2/B3）经复核方**独立复跑**全部归零，B1 立法边界经**逐行 + 实测**双重核验未被突破（零删测试、断言种类净增强、白名单仅 3 文件且覆盖无缺口、其余 5 词实测零命中）；
2. 派单 §二 零越权边界**逐文件实测**全为 0 diff，crontab 与 `~/.orca/` 零改动；
3. P1-1/P1-2/P1-3/P2/P3 **逐项**功能核验通过，含 P3 运行时安全性主动探针；
4. QA-305 CAVEAT C1–C4 **全部关闭**（C4 转另单待办）；
5. 两条独立口径（`orchestrator/v1/tests` 207+6 / 仓库根 `tests/` 597）**各自复跑且前后一致**，PM 口径澄清成立。

**保留 CAVEAT 的理由**（不判 PASS 的原因）：交付件 §五 三必答中「未成交/未执行记录」第 ③ 条含**与事实不符**的陈述（D-3），且本轮新增的两份 P1-2 交付文档**原样沿用了本轮被要求撤回的 D-2 旧口径**（194/198、4 失败为预期后果）。二者均属**交付件与证据一致性问题**（QA-305 B3 同属此类），非代码缺陷、非阻断项，但与"交付证据必须与事实相符"直接相关，故按 `PASS_WITH_CAVEAT` 记账并列入 §七 待更正项。

**回边依据**（若 PM 要求更正后再复核）：本结论**不判 gate、不结案、不改索引状态**；QA-305 FAIL 回边已在返工轮走完（`纲领/01-状态与流程定义.md` §三⑤：待复核→执行中→重走④⑤）。本报告结论交 PM 决定后续动作；CAVEAT-1/2/3 更正后如需复跑，由 PM 决定是否再派 R11。

---

## 十、交付与留痕

- 本报告：`虚拟团队/流转/复核报告-DS-QA-307-独立复核-DS-DEV-330-测试质量.md`
- 台账：本回合追加 **QA-307** 复核记录（回合号自取；**不推进状态、不判 gate、不结案、不改索引状态**）
- 证据：复核方独立 worktree `/tmp/dsqa307_wt`（patch 后）、`/tmp/dsqa307_base`（pristine `125f7e3`）、`/tmp/dsqa307_head`（pristine `5e401c1` HEAD）；全部命令与输出见本报告 §一~§六，可复跑
- 独立复核声明：已按 `纲领/05-公共条款.md` §四「结案前三问」自检 —— ①本报告 mtime 晚于派单与复核单 ✅；②首屏含「产出会话：测试/质量」且非 PM ✅；③§一~§六所有命令均可按原文复跑 ✅
- 等待：用户点名后回报
