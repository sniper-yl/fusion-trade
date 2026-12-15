# 交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md

> DS-DEV-330 · 全自动流转架构 · P1/P3 收尾 · 开发单（**返工轮**）
> 性质：返工（非新单）。按 `纲领/01-状态与流程定义.md` §三⑤ FAIL 回边执行：待复核→执行中→重走④⑤；FAIL 不是终止态。
> 触发：DS-QA-305 独立复核判 **FAIL**（`虚拟团队/流转/复核报告-DS-QA-305-独立复核-DS-DEV-330-测试质量.md`）。
> B1 依据：台账 PM-1382 回合裁决（立法冲突，非实现 bug；授权按白名单扩展更新 4 个守卫测试断言）；外部共识检索回执（Fowler CI / Neal Ford fitness function，见 §1.2）已补入同回合，仅作依据补强，不改变返工要求。
> 基准：`125f7e3e80ce82c459f25a051bbc1c60443f6212`（PM-1375） · 索引：#655
> 交付角色：开发 · 首轮交付 2026-12-15 09:38 · 返工完成 2026-12-15 12:52

---

## §〇 返工总览（QA 报告 §7 放行前置逐项整改）

| QA 编号 | 级别 | 判据（QA 原文要点） | 本轮回工处置 | 证据 |
|---|---|---|---|---|
| **B1** | 阻断 | 4 个守卫测试回归：`test_real_config_file_loads` / `test_e7_real_config_file` / `test_unknown_type_still_placeholder` / `test_e8_platform_names_only_in_zcode_modules` | 按 PM-1382 裁决更新 4 处断言（白名单 `zcode_*` + `orca_cli`），强度不降；逐文件改动见 §1.2 | E5 / E5b / E9 |
| **B2** | 阻断 | patch 封包缺 `scripts/advance_cron.sh`、`P1-2-hold_wakeup↔wakeup-equivalence.md`、`P1-2-hold_wakeup-deletion-manual.md`；`data/dsdev330/` 取证目录纳入方式未说明 | 三件全部纳入 patch（新文件模式）；取证目录按 AGENTS.md 硬规矩 2 不进 git，以 manifest sha256 引用，见 §1.1/§7 | E6 / E7 / E8 |
| **B3** | 阻断 | E1 证据不可复现（原矩阵写「198 tests, 4 failures, 194 pass」，无真实全量输出） | 原 E1 撤回；在 clean worktree 按 QA 同口径重跑并落盘真实输出（含 totals）：基线 207 passed+6 subtests → patch 后 207 passed+6 subtests | E1 / E5 |
| **C1** | 一般 | done_inbox 文案错误（实际 29 个删除且**包含** `SL-DE-900__test.json`；原文写「31」「SL-DE-900 不在删除清单」） | 更正为 29（含 SL-DE-900）；31 的来源与口径差异说明见 §3-P3 | E7 |
| **C2** | 一般 | probe 状态口径混乱，未给枚举 | 补枚举：`PROBE_STATUSES = ("alive","needs_attention","dead","unknown")` + orca_cli 映射，见 §3-P1-1 | E5b（test_e5/E3） |
| **C3** | 一般 | `collect_done()` 死代码 + `DONE_*.md` 提示语保留决定未说明 | 补保留决定与理由（DEPRECATED 标记保留、零活调用方、safeio 机械拒绝），见 §3-P2 | — |
| **C4** | 一般 | hold_wakeup 与 crontab 未下线 | **本单明确不执行**（删除手册已注明前提）；本轮回工对 `~/.orca/wb-sign-notify/hold_wakeup.py` 与 crontab **零改动**，归 PM 后续另单，见 §1.4 | — |

---

## §一 影响面声明（`纲领/05-公共条款.md` §十.1）

### 1.1 改动文件清单（= patch 实际命中文件，38 路径，与派单 E 项一一对应）

| # | 文件 | 组件 / 函数 / 变量 | 允许改动范围（派单 §二 + PM-1382） | 实际改动 | 对应验收 |
|---|---|---|---|---|---|
| 1 | `orchestrator/v1/adapters/orca_cli.py` | 新模块；`OrcaCliAdapter`、`_resolve_binary`、`_STALE_MS`、`ADAPTER_CLASS` | P1-1 新增（整文件） | 新增 +193 行 | P1-1 / E3 |
| 2 | `orchestrator/v1/config/agents.yaml` | pm/dev/qa 链中段 channel；wakeup 块；头部规则 5/6 | P1-1 适配器链注册 | +3 行（三角色各 1 条 `orca_cli` channel） | P1-1 / E5b |
| 3 | `orchestrator/v1/wakeup.py` | `main()` 尾部（P1-2 等价合并补丁位） | P1-2「若必要」 | +2 行 | P1-2 / E4 |
| 4 | `orchestrator/proto/zcode_bridge.py` | 模块 docstring、`deliver()` DONE_* 写盘段、`collect_done()` 注释、`run_once()` 调用点 | P2 清理（只删 DONE 代写，不删函数体） | +9 / −36（numstat 实测，DS-DEV-332 更正） | P2 |
| 5 | `scripts/advance_cron.sh` | 新 cron 包装器（`WAKEUP_*` 环境变量、`wakeup.py --once`、rc 0/3 放行 rc=2 跳过） | P1-3 新增（整文件） | 新增 +45 行 | P1-3 |
| 6 | `虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md` | 15 维度等价对照 | P1-2 新增文档 | 新增 +47 行 | P1-2 |
| 7 | `虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md` | 删除程序手册（PM 执行用） | P1-2 新增文档 | 新增 +79 行 | P1-2 / C4 |
| 8 | `orchestrator/v1/tests/test_adapters.py` | `test_real_config_file_loads`（L410） | **仅 PM-1382 授权的 1 处** | +16 / −3 | B1 |
| 9 | `orchestrator/v1/tests/test_zcode_adapters.py` | 模块导入 L34；`test_e7_real_config_file`（L397）、`test_unknown_type_still_placeholder`（L446）、`test_e8_platform_names_only_in_zcode_modules`（L453） | **仅 PM-1382 授权的 3 处**（+配套 import） | +31 / −5 | B1 |
| 10 | `orchestrator/v1/state/done_inbox/*.json` | 29 个已结案回执 | P3 git rm | 29 个 deleted file mode（−352 行） | P3 / E7 |

合计：38 路径 = 7 个代码/脚本 + 2 个 P1-2 文档 + 29 个 done_inbox 删除。

### 1.2 B1 授权例外逐文件列明（PM-1382 裁决 + 立法依据）

**立法依据**：派单 §一目标 P1-1 要求「注册 orca_cli 通道」；DS-DEV-318 立的 e8 守卫要求「`adapters/` 下平台专名只准出现在 `zcode_*.py`」；而 `loader.py:64-80` 的架构（静态 `ADAPTER_TYPES` 表优先，否则从 `adapters/` 动态加载**同名模块**并取 `ADAPTER_CLASS`）决定了 orca_cli 的唯一合规落位就是 `adapters/orca_cli.py`。两条规则在此正面冲突 = **立法冲突**，非实现选错位置。PM-1382 裁决：白名单扩展为 `zcode_*` + `orca_cli`，**守卫强度不降**，例外**仅限本 4 处**。

**业界共识依据（纲领 05 §九 外部检索回执，已补入台账 PM-1382）**：

- 【已核实】Martin Fowler《Continuous Integration》：主线须始终绿（"99.9% green is still red"），任何失败须立即修复。⇒ 把本 patch 新引入的 4 个失败登记为「基线既有失败」（原 D-2 写法）属 **CI 反模式**；B3 按此定性整改——撤回原表述、给出真实 totals、回绿（基线 207 passed+6 subtests = patch 后 207 passed+6 subtests）。
- 【已核实】evolutionaryarchitecture.com（Neal Ford《Building Evolutionary Architectures》）：fitness function 编码某一时点的架构决策，决策变更后**白名单扩展是优先的演进形式**。⇒ 本次将 `orca_cli` 加入 e8 白名单且强度不降，属【适配】业界共识的**正当规则演进**，非降低守卫。
- 【未查证·待核】其余 3 源检索超时/拒连，证据链见台账 PM-1382；不影响裁决与本次改动范围。

| 文件:行 | 测试 | 改动内容 | 立法依据落实点 |
|---|---|---|---|
| `test_adapters.py:410` | `test_real_config_file_loads` | 由「七角色统一 `[zcode_app, fs_queue]`」改为**按角色期望链**：pm/dev/qa=`[zcode_app, orca_cli, fs_queue]`，ar/de/guardian/supervisor=`[zcode_app, fs_queue]`；env 增补 `FT_<ROLE>_ORCA_SESSION` 与 `ORCA_BIN`（避免 `_resolve_session` 因未定义变量跳链产生 warn） | 断言更精确（逐角色），未放宽 |
| `test_zcode_adapters.py:34` | （模块导入） | `from adapters.orca_cli import OrcaCliAdapter` | e7 需按类型实例断言 |
| `test_zcode_adapters.py:397` | `test_e7_real_config_file` | 由统一 2 链改为按角色 3/2 链；并新增 `assertIsInstance(ch[1], OrcaCliAdapter)` 与 `ch[1]._binary == "${ORCA_BIN}"`（binary 透传不被解析吃掉） | 断言更精确，新增 2 条强断言 |
| `test_zcode_adapters.py:446` | `test_unknown_type_still_placeholder` | 改用不受影响的未知类型 `never_registered`，期望 `["unimplemented:never_registered", "fs_queue"]`；不再借用 orca_cli 的角色 | 守卫语义（未注册→占位器）原样保留 |
| `test_zcode_adapters.py:453` | `test_e8_platform_names_only_in_zcode_modules` | 白名单 `{"zcode_cli.py","zcode_app.py","orca_cli.py"}`；**新增第二段**：`orca_cli.py` 自身仍须对 `trae/workbuddy/mira/dsh` 零命中 | 强度不降且加强（白名单模块不得夹带其他平台专名） |

**强度不降实测（E9）**：`test_e8` 在 E5b 中 PASSED；白名单外全部 `adapters/*.py` 仍对 `orca/zcode/trae/workbuddy/mira/dsh` 六词零命中。`git diff --stat 125f7e3` 显示测试改动仅上述 2 文件（+47/−8），**未删任何测试、未改动 4 处之外的任何断言、未放宽任何其他断言**。

### 1.3 关键不变量（本单实现，回归时不得破坏）

- `loader.py:64-80` 分派顺序：静态表（`null`/`fs_queue`）→ 同名模块动态导入（`ADAPTER_CLASS`）→ 未注册落 `UnimplementedAdapter(name="unimplemented:<type>")`，deliver 恒失败 retryable=True。
- `_resolve_session`：未定义 `${ENV}` → 跳过该适配器并告警，绝不把字面量当会话 id。
- binary 透传：yaml `${ENV}` 原样传 adapter；运行时解析序 yaml binary → `ORCA_BIN` → `which("orca-ide")` → `which("orca")`（GNOME 碰撞见 D-1）。
- 回执落盘权属执行方会话：bridge 不代写 DONE（P2）。

### 1.4 禁止触碰清单（零越界实测）

| 禁止项 | 实测结果 |
|---|---|
| `safeio.py`、`writeback.py`、`state_map.py`、`fs_queue.py`、`zcode_app.py`、`zcode_cli.py`、`loader.py`、`null.py` | patch 与工作区均零改动（`git diff 125f7e3` 无命中） |
| `orchestrator/v1/m6_e2e_drill.py` | 零改动 |
| `orchestrator/v1/tests/*.py`（派单 §二红线） | 仅 2 文件 4 处，**全部在 PM-1382 授权范围内**（§1.2）；其余测试零改动 |
| `虚拟团队/流转/00-任务闭环索引.md`、`01-任务变更流水.md`、`虚拟团队/05-台账.md` | 零改动（PM 写） |
| `~/.orca/wb-sign-notify/hold_wakeup.py` 与 crontab（C4） | 零改动，本单不执行下线 |
| `orchestrator/v1/orchestrator.py` 的 advance 主链 | 零改动（P1-3 只追加 wakeup 一行，主链不动） |

`data/` 不经 patch 进入 git（AGENTS.md 硬规矩 2）：`data/dsdev330/` 以目录 + manifest sha256 随交付件引用（E8），QA 可直接比对。

---

## §二 Evidence Matrix（全部可复现；产物落 `data/dsdev330/`）

复现口径与 QA 一致：repo venv `/home/super/workbuddy/fusion-trade/.venv/bin/python`（pytest 9.2.0），在 `orchestrator/v1/` 下执行 `pytest tests/ -q`；worktree 一律 `git worktree add --detach ... 125f7e3` 新建，不复制生产库。

| 编号 | 判据 | 命令 | 输出摘要（实测） | 产物路径 | size | SHA-256 |
|---|---|---|---|---|---|---|
| E1 | **基线**全量套件（clean wt @125f7e3，未打 patch） | `cd orchestrator/v1 && pytest tests/ -q` | `207 passed, 6 subtests passed in 10.65s` | `data/dsdev330/E1_baseline_full_suite.txt` | 274B | `dfcdb6a8fb2c0e05ae9b523233b0f638c79d3811e0c150b71df803a1bf2f6926` |
| E2 | Loader 自检（patch 后 wt） | `python -c "from adapters import loader; ..."`（load_chain × 7 角色 + load_wakeup） | `LOADER_SELFCHECK_OK True` | `data/dsdev330/E2_loader_selfcheck_patched_wt.txt` | 25B | `f9904eebfa93b64a46b876b39b4e33e4f96373897a7eef4a0ff53bccd7aacc8a` |
| E3 | orca_cli 假 CLI 矩阵（patch 后 wt） | `python .../orca_cli_matrix_selfcheck`（deliver ok/session-missing/transient/timeout/rc3/binary-missing + probe alive/needs-attention/dead/custom-threshold） | 13/13，`ORCA_CLI_MATRIX_OK` | `data/dsdev330/E3_orca_cli_matrix_patched_wt.txt` | 809B | `8b2eaa4bcd774e0bd3d90bd6e9fba48877880204d02653f5e66266b9131be89c` |
| E4 | `wakeup.py --once`（patch 后 wt） | `python3 orchestrator/v1/wakeup.py --once --config ... --runtime ...` | EXIT=0；`state/wakeup.jsonl` 3 行，全 `event=skipped, reason=drift`（无 DONE 无投递，符合设计） | `data/dsdev330/E4_wakeup_once_worktree_log.jsonl` | 369B | `9cefacfab7d00059c7259b69b5f731b2a8d972a5ad61c148e5ded4d01516a333` |
| E5 | **patch 后**全量套件（clean wt @125f7e3 + apply patch） | `cd orchestrator/v1 && pytest tests/ -q` | `207 passed, 6 subtests passed in 13.00s`（与 E1 完全同口径同总数 → **零回归**） | `data/dsdev330/E5_patched_full_suite.txt` | 274B | `6f71c7455f3e3d16e69f7e8a7b841cf3bd0fc84ca6649183f893aa53e3418881` |
| E5b | 两适配器套件 verbose（含 4 个授权测试逐条 PASSED） | `pytest tests/test_adapters.py tests/test_zcode_adapters.py -v` | `66 passed`；`test_real_config_file_loads` / `test_e7_real_config_file` / `test_unknown_type_still_placeholder` / `test_e8_platform_names_only_in_zcode_modules` 均 PASSED | `data/dsdev330/E5b_adapter_suites_verbose.txt` | 6172B | `b945b8af29a126d5112d6285c29ce5d2f7c4a4518e2e8b2cc4ad09d3511e7e38` |
| E6 | patch 完整性 | clean wt @125f7e3 → `git apply --check` → `git apply` | APPLY-CHECK OK；apply 后 38 路径变更；applied 的 2 测试文件 + orca_cli.py + agents.yaml 与工作区 **逐字节相同**；29 个 done_inbox 删除中含 `SL-DE-900__test.json` | `虚拟团队/流转/DS-DEV-330.patch` | 48530B | `e59d179d34436a9626a9e5554ebd632d0b1646459b0d2c53865161d80484f327` |
| E7 | done_inbox 快照→核实→删除 | 29 文件快照 → sha256 清单 → `sha256sum -c data/dsdev330/done_inbox_manifest.sha256` → `git diff 125f7e3 -- state/done_inbox` | 快照 29/29 校验通过；删除 29 个（27 DS-* + SL-DE-141 + **SL-DE-900**） | `data/dsdev330/done_inbox_snapshot/` + `done_inbox_manifest.sha256` | 29 files / 3517B | manifest `8ca53d88094c639d7446f06fe7479c2ba529b170d4287bca4a909c594ec680d7` |
| E8 | 证据目录总清单 | `sha256sum -c data/dsdev330/dsdev330_manifest.sha256` | 36/36 校验通过（含 E1-E5b + 快照清单 + done_inbox manifest；不含 manifest 自身） | `data/dsdev330/dsdev330_manifest.sha256` | 4291B | `b34d5028aae5b2541b93ec290f6cf293add686beed8520bb35549527623288a1` |
| E9 | 守卫强度（B1 授权后的静态面） | E5b 内 `test_e8_platform_names_only_in_zcode_modules` | PASSED：白名单（`zcode_cli/zcode_app/orca_cli`）之外 `orca/zcode/trae/workbuddy/mira/dsh` 零命中；orca_cli.py 对 `trae/workbuddy/mira/dsh` 零命中 | `data/dsdev330/E5b_adapter_suites_verbose.txt` | 6172B | `b945b8af29a126d5112d6285c29ce5d2f7c4a4518e2e8b2cc4ad09d3511e7e38` |

> 已删除旧证据：`data/dsdev330/E5_full_suite.txt`（截断版、总数不可复现，即 B3 所指产物）。原交付件 E1「198 tests, 4 failures, 194 pass」一行**作废**。

---

## §三 子任务完成情况

### P1-1 · orca_cli adapter + agents.yaml 注册 ✅

- 新建 `orchestrator/v1/adapters/orca_cli.py`（193 行）：`OrcaCliAdapter(ExceptionSafeAdapter)`，`name = ADAPTER_TYPE`，`ADAPTER_CLASS` 导出；deliver 走 CLI 投递（session 缺失 → 不可重试失败），probe 四态。
- **probe 状态枚举（C2 补正）**：`base.py:17` `PROBE_STATUSES: tuple[str, ...] = ("alive", "needs_attention", "dead", "unknown")`。orca_cli 映射：CLI 可用且最近活动在 `_STALE_MS = 600_000`（10 分钟）内 → `alive`；超过 → `needs_attention`；会话/进程不存在 → `dead`；探测异常（超时/解析失败）→ `unknown`。E3 矩阵逐态覆盖。
- 修改 `orchestrator/v1/config/agents.yaml`：仅 pm/dev/qa 三角色链中段注册 `{type: orca_cli, binary: "${ORCA_BIN}", session: "${FT_<ROLE>_ORCA_SESSION}"}`；ar/de/guardian/supervisor 保持 `[zcode_app, fs_queue]` 两链。
- 验收：E3 13/13、E2 七角色链全通过、E5b 66 passed。

### P1-2 · hold_wakeup.py↔wakeup.py 等价性 + 删除手册 ✅（删除不在本单执行）

- `P1-2-hold_wakeup↔wakeup-equivalence.md`（+47 行）：15 维度等价对照，结论「核心逻辑全部等价迁入」。
- `P1-2-hold_wakeup-deletion-manual.md`（+79 行）：PM 执行程序；**手册明确：`hold_wakeup.py` 删除与 crontab 第 9 行下线均不在本单执行**（前置：advance_cron.sh 连续 7 天无告警 + PM 确认）——对应 QA C4，本轮回工对该文件与 crontab 零改动。
- 差异说明：BUSY-SKIP（agent list 探测）未迁入（wakeup.py 退避已覆盖，见 D-3）；新增 `--now/--once/--config` 参数与 safeio 包装（正向增强）。
- 验收：E4 EXIT=0，日志 3 行 skipped/drift。

### P1-3 · advance_cron.sh ✅

- 交付 `scripts/advance_cron.sh`（+45 行，new file mode 100755）：包装 `wakeup.py --once`，环境变量 `WAKEUP_CONFIG/WAKEUP_RUNTIME/WAKEUP_PYTHON/WAKEUP_SCRIPT`；退出码 rc 0/3 正常、rc=2（drift/无待办）静默跳过；`orchestrator.py advance` 主链**未改**。
- 安装方式（PM 执行，本单不装）：
  ```bash
  crontab -e
  */15 * * * * /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh >> /tmp/advance_cron.log 2>&1
  ```
- 验收：bash 执行无报错；E4 同链路。

### P2 · zcode_bridge.py DONE 代写清理 ✅

- 移除 `run_once()` 对 `collect_done()` 的调用（不变量 3：回执落盘权属执行方会话）；删除 `deliver()` 中 DONE_* 写盘路径；docstring 4 处 DEPRECATED 标记。
- **C3 保留决定**：`collect_done()` 函数体**保留不删**，理由：①全仓残留仅 `orchestrator/proto/zcode_bridge.py` 自身 3 处（定义 + 2 处 DEPRECATED 注释），drill 与其余模块实测 0 引用，但函数体删除属独立清理动作（与 P2「去代写」目标解耦，单独成单更易复核）；②已加 DEPRECATED 注释、活调用方为零，safeio 同时对非白名单写入机械拒绝（双保险）；③`m6_e2e_drill.py:74` 的 `DS-DEV-3190` 是 fixture 任务号常量，**不是** `collect_done` 引用（DS-DEV-332 更正）。`DONE_*.md` 提示语保留在 `orchestrator.py:221`（回执由执行方会话写，属设计内）。

### P3 · done_inbox 快照→核实→git rm ✅（C1 文案更正）

- 29 个 JSON 快照至 `data/dsdev330/done_inbox_snapshot/`，生成 `done_inbox_manifest.sha256`（29/29 校验一致）。
- patch 内 29 个 `deleted file mode`，**包含 `SL-DE-900__test.json`**。
- **「31」口径说明**：台账 PM-1058 记「31 个全结案」= 29 个 git 跟踪删除 + 2 个从未提交的 DS-DEV-317/318 回执；实际 git rm 只能是已跟踪的 29 个。原交付件「SL-DE-900 已按 PM-1058 清理，不在删除清单中」**作废**——SL-DE-900 在 125f7e3 被跟踪，其回执按 PM-1058 清除后随本单一起删除。

---

## §四 偏差登记

| 编号 | 偏差描述 | 影响 | 处置 |
|---|---|---|---|
| D-1 | `which("orca")` 碰撞 GNOME 屏幕阅读器 `/usr/bin/orca` | 无 ORCA_BIN 时可能解析错二进制 | `which("orca-ide")` 优先；现网 `ORCA_BIN` 已设，实际投递不受影响（E3 覆盖 binary-missing 分支） |
| D-2 | **原「4 个 baseline 测试失败（expected）」表述撤回** | 该表述把「立法冲突」写成「预期失败」，是 B1/B3 的根因；按 Fowler CI 口径（主线须始终绿，新引入失败不得登记为基线既有失败）属 CI 反模式 | 经 PM-1382 裁决按授权更新 4 处断言；回归实测基线 207 passed+6 subtests = patch 后 207 passed+6 subtests（E1/E5），主线回绿 |
| D-3 | wakeup.py 不含 BUSY-SKIP（agent list 探测） | hold_wakeup.py 有而 wakeup.py 无 | 设计取舍：退避策略已覆盖，agent list 探测有竞态窗口；等价性表已记录 |
| D-4 | zcode_cli timeout=30 而 orca_cli timeout=60 | 两适配器超时参数不一致 | 设计差异（orca 建连更慢），非缺陷，后续统一 |
| D-5 | `data/dsdev330/` 不在 patch 内 | QA B2 要求说明纳入方式 | 按 AGENTS.md 硬规矩 2 `data/` 永不进 git；纳入方式 = 目录 + manifest sha256（E8）+ 复现步骤（§6） |

---

## §五 三必答

- **数据口径声明**：本单**未**动任何数据清洗/填充逻辑，未新增/修改复权口径（无 `adj_factor`/`level_tag` 触及），未写生产库；`data/dsdev330/` 仅为测试证据落盘，`data/store_str_minute_history.db` 未打开。唯一数据面动作：29 个 done_inbox 回执 JSON 快照后从 git 删除（内容零修改，sha256 先核后删）。
- **指标来源声明**：本单未动指标计算（无 MA/ATR/量比等），不涉及盘后与实时双写，不涉及回测。
- **未成交/未执行记录**：本单非策略/回测单，无信号、无成交口径。列实现层「未执行项」：①`hold_wakeup.py` 删除与 crontab 下线——按 C4 本单不执行（手册已注明，归 PM 另单）；②`advance_cron.sh` 未安装 crontab（PM 执行）；③`collect_done()` 函数体未删（C3 保留决定，活调用方为零，见 §3-P2）。

附加：**遗留/风险**——D-1 GNOME orca 碰撞在未设 `ORCA_BIN` 环境仍可能出现；D-4 超时未统一；真实残留为 `m6_e2e_drill.py:74` 等处 fixture 路径串 `DS-DEV-3190`（演练用固定任务号，`FIXTURE_TID` 常量，与 `collect_done` 引用无关——后者在 drill 中实测 0 处，P2 只保证运行路径无活调用）。

### PM-1386 更正记录（2026-12-15 · DS-DEV-332 文案口径更正，只改本四处，不重写全文）

按 QA-307 CAVEAT C1/C2/C3（PM 已独立复验成立）更正三处与事实不符的文案，均为**计数/口径层**，代码、patch、证据目录零改动：

| 项 | 落点 | before（错） | after（实） | 实测依据 |
|---|---|---|---|---|
| C1 | `P1-2-hold_wakeup-deletion-manual.md:12` | 「194/198，4 失败为 orca_cli 注册预期后果」 | 「干净基线 207 passed + 6 subtests 零失败（基线 = patch 后）」+ 目录口径 `orchestrator/v1/tests` | 旧文正是 QA-305 判失真作废的口径；207+6 = E1/E5 实测 |
| C1 | 等价性文档 L28/L36/L45 | 「advance_cron.sh 待 P1-3 实现」；前提「194/198」 | 「**P1-3 已交付**（DS-DEV-330）· 尚未装 crontab」+ 前提改 207+6 | advance_cron.sh 已随 330 patch 封包；crontab 安装与 C4 下线不在 330 范围（PM 另单） |
| C2 | 本文件 §五 遗留/风险行 | 「`m6_e2e_drill` 对 `collect_done` 的历史引用未净空」 | 「真实残留为 `m6_e2e_drill.py:74` 等 fixture 路径串 `DS-DEV-3190`，与 `collect_done` 无关」 | `grep -c collect_done m6_e2e_drill.py` = 0（patch 后 / 125f7e3 / 8b63280 三处均 0，QA-307 实测）；§五③ 同步补「活调用方为零，见 §3-P2」。**联动自洽更正 2 处**：§3-P2 C3 保留决定理由①、§九 待办第 5 条原写同一旧口径（「m6_e2e_drill 历史引用未净空」），若不更正则本文件内部仍自相矛盾、且待办会指向不存在的问题（QA-307 CAVEAT-2 警告点）；改动均为同一事实错误的同口径残留，不新增事实主张，已在本表登记留痕 |
| C3 | 本文件 §一 影响面表第 4 行 | `+9 / −35` | `+9 / −36`（numstat 实测） | `git diff --numstat HEAD -- orchestrator/proto/zcode_bridge.py` = `9 36` |

---

## §六 证据链复现步骤（QA 可直接照跑）

```bash
cd /home/super/workbuddy/fusion-trade
PY=/home/super/workbuddy/fusion-trade/.venv/bin/python
# 1) 基线：clean worktree，跑全量（与 QA 同口径）
git worktree add --detach /tmp/dsdev330_base 125f7e3
(cd /tmp/dsdev330_base/orchestrator/v1 && $PY -m pytest tests/ -q)          # 期望 207 passed, 6 subtests
# 2) 打 patch：先 check 再 apply
git worktree add --detach /tmp/dsdev330_wt 125f7e3
(cd /tmp/dsdev330_wt && git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-330.patch \
   && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-330.patch \
   && git status --porcelain | wc -l)                                      # 期望 38
(cd /tmp/dsdev330_wt/orchestrator/v1 && $PY -m pytest tests/ -q)           # 期望 207 passed, 6 subtests
(cd /tmp/dsdev330_wt/orchestrator/v1 && $PY -m pytest tests/test_adapters.py tests/test_zcode_adapters.py -v)  # 期望 66 passed
# 3) 证据核对（仓库根执行，清单内路径相对仓库根）
sha256sum -c data/dsdev330/dsdev330_manifest.sha256                        # 期望 36/36 成功
# 4) 收尾：删临时 worktree 与 /tmp 证据
git worktree remove --force /tmp/dsdev330_base /tmp/dsdev330_wt
```

注：`pytest tests/ -q` 必须在 `orchestrator/v1/` 下执行（仓库根 `tests/` 是另一套 578 条测试，与 QA 口径不同，混跑会误判）。

---

## §七 产物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| Patch | `虚拟团队/流转/DS-DEV-330.patch` | 48530B / 38 路径，sha256 `e59d179d…84f327`；clean apply 到 125f7e3（E6） |
| 本交付件 | `虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md` | 返工轮正文 |
| 等价性表 | `虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md` | 15 维度对照（已入 patch） |
| 删除手册 | `虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md` | PM 程序包（已入 patch） |
| advance_cron.sh | `scripts/advance_cron.sh` | cron 包装器（已入 patch） |
| 证据目录 | `data/dsdev330/` | E1-E5b + 快照 + manifest（manifest 4291B，sha256 `b34d5028…`） |

---

## §八 自查结果

- [x] 基线 vs patch 后全量套件：`207 passed, 6 subtests` 两侧一致，**0 failed**（E1/E5）
- [x] 4 个授权测试逐条 PASSED，66 passed（E5b）
- [x] 守卫强度不降：白名单外平台专名零命中（E9）
- [x] patch clean apply + 38 路径 + applied 文件与工作区逐字节一致（E6，本轮回工后复验）
- [x] done_inbox 29/29 sha256 一致，29 删除含 SL-DE-900（E7）
- [x] Loader 自检 OK（E2）、orca_cli 矩阵 13/13（E3）、wakeup --once EXIT=0（E4）
- [x] 禁止触碰清单零越界（§1.4）
- [x] 索引 / 流水 / 台账零改动；台账由 PM 写

---

## §九 待办（非本单范围）

1. PM 受理返工交付：update 索引 #655 状态 + 台账回合（开发不写）。
2. R11 独立复核重派（本单有代码改动，不适用免 R11 豁免）。
3. `advance_cron.sh` crontab 安装（PM）。
4. `hold_wakeup.py` 删除 + crontab 下线（PM 另单，前置见删除手册）。
5. `collect_done()` 函数体清理（独立小单；全仓活调用方为零，残留仅 zcode_bridge.py 自身定义 + 2 处 DEPRECATED 注释——**注意**：`m6_e2e_drill.py:74` 的 `DS-DEV-3190` 是 fixture 任务号，不是该函数引用，勿据旧描述立单）。
6. DS-* 归属入库：patch apply 由 PM 执行（DS-DEV-330 属系统线）。

---

返工完成 · DEV · 2026-12-15 13:10
