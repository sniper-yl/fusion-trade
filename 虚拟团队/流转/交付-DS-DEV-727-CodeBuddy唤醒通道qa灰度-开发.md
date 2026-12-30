# 交付：DS-DEV-727 · CodeBuddy 唤醒通道 qa 灰度 · 开发 · 第 3 次

> **单号** DS-DEV-727｜**索引** #744｜**票** `_queue/outbox/DS-DEV-727.3/`（attempt=3，stage=check）
> **角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **施工基线** `master@196d8ba9`（dispatch §二）；**施工时 HEAD** `aacd4c74`（本单六件与基线差异仅本单改动）
> **本回合性质**：修 PM 退件 `DS-DEV-727.2-受理不通过-E4回归不实与3项真实回归.md` 五项；其中第 4 项 C1/C2/C3/C5 真实 qa 唤醒验收受现行调度架构边界阻塞，**未达成**（见下，不伪造证据）。

## 一、改动清单（相对 `196d8ba9`）

1. **改** `orchestrator/v1/adapters/codebuddy_oneshot.py`（18,734 B）：删除 docstring 中平台专名 `WorkBuddy/workbuddy`，改为「用户侧边栏（可观测）」；`grep -Rni workbuddy` 为 0，未给 `test_e8` 加任何豁免。适配器其余语义与第 2 次一致。
2. **修改** `orchestrator/v1/config/agents.yaml` qa 段链首插入 `{type: codebuddy_oneshot, binary: "${CODEBUDDY_BIN}"}`，链为 `[codebuddy_oneshot, zcode_oneshot, zcode_app, orca_cli, fs_queue]`；其余角色链未动。
3. **修改** `orchestrator/v1/tests/test_done_stage_352.py`：A4 期望 qa 链首=`codebuddy_oneshot`，并断言 `zcode_oneshot` 仍在链内兜底；docstring/注释注明「测试期望随 DS-DEV-727 灰度更新」。
4. **修改** `orchestrator/v1/tests/test_zcode_adapters.py`：E7 qa 期望链 `[codebuddy_oneshot, zcode_oneshot, zcode_app, orca_cli, fs_queue]`，断言链首类型/`_binary` 及 zcode 兜底实例；未放宽 E8 平台专名守卫。
5. **新增** `orchestrator/v1/tests/test_codebuddy_oneshot.py`（14 例，12,349 B）：与 `test_zcode_oneshot` 同口径，覆盖 detached spawn/存活守卫/DONE 判据/二进制缺失降级/session-id 校验/墙钟护栏/UTC 回归/wakeup 消费。
6. **保留** `orchestrator/v1/tests/test_adapters.py` qa 期望链含 `codebuddy_oneshot`（第 2 次已随实现更新）。

**测试期望随灰度更新的理由**：A4/E7 原断言「qa 链首 = zcode_oneshot」描述的是灰度前基线；本单按派单 §一.4 与 PM 退件 §二.3 将 qa 链首实际改为 `codebuddy_oneshot`。更新期望仅同步该受控灰度事实，同时显式保留「zcode_oneshot 仍在链内、回滚删一行即回落」的断言，未删除/放宽任何其他角色或平台专名守卫。E8 根因按 PM 要求改实现（删 docstring 专名），不改测试。

## 二、PM 退件五项逐项处置

1. **3 项真实回归**：已修复。全量隔离对比：改前（727.2 patch）`6 failed, 711 passed`（3 项 g4 环境性 + a4/e7/e8 3 项回归）→ 修后（727.3 patch）`3 failed, 714 passed`，失败集仅为基线同 3 项 `test_g4_fingerprint_check` 环境性失败；定向 `a4 + TestLoaderWiring + test_adapters + test_codebuddy_oneshot` **64 passed**。
2. **E8 根因**：已删 docstring `WorkBuddy/workbuddy`（改「用户侧边栏」），测试零豁免。
3. **A4/E7 期望**：已按灰度更新，保留 zcode 兜底断言并写明理由（见 §一）。
4. **C1/C2/C3/C5 真实 qa 唤醒验收**：**未达成（BLOCKED）**。阻塞实证见 `evidence-C1C2C3C5-未达成阻塞.txt`：生产 `scripts/queue_monitor.py::poll_role()` 硬编码 `zcode_oneshot/zcode_app`，不消费 agents.yaml 链、从不调用 `codebuddy_oneshot`；`wakeup.py` 已停用（`advance_cron.sh` 只跑 advance）；`wakeup_env.sh` 无 `CODEBUDDY_BIN` 且 cron PATH 无 codebuddy；当前 `_queue/inbox` 与 `claimed/qa` 均为空、无可唤醒的真实 test 阶段 qa 票。本单授权面仅 `orchestrator/v1/adapters/` 与 `config/agents.yaml` 且禁止改 `queue_monitor` 主逻辑，故**无法在本单边界内真实发生** `channel=codebuddy_oneshot`/`state/codebuddy_oneshot/`/真实 qa 五步链。未伪造日志、侧边栏或 usage；请 PM 裁定接线授权（另派或扩围）或提供真实 qa 票后补验。
5. **交付件 + patch 导出到 `虚拟团队/流转/` 根**：已同批导出（交付件、patch、证据文件），MD5 实算见下。

## 三、C1–C5 验收状态（派单 §三-A）

| 判据 | 状态 | 说明 |
|---|---|---|
| C1 唤醒与可见 | **未达成·阻塞** | 生产 poll_role 硬编码 zcode，不读 agents.yaml；无真实 qa 票；无 `channel=codebuddy_oneshot` 日志、无侧边栏真实 qa 会话 |
| C2 五步链一致 | **未达成·阻塞** | 适配器接口同构/单测通过（detached spawn、DONE 判据、ExceptionSafeAdapter），但真实 qa「认领→交付→seal」观察期未发生 |
| C3 模型与成本 | **未达成·阻塞** | 无真实 qa 唤醒的 magpie usage 记录；仅有历史只读探针补充：`custom-local:never-stuck`、cost=0（明确不作为验收，见阻塞证据 §五） |
| C4 回滚演练 | **PASS** | 临时 yaml 删除 qa 段 codebuddy_oneshot 一行 → qa 链回落 `[zcode_oneshot,zcode_app,orca_cli,fs_queue]`，其余角色链不变，rc=0（见 E5） |
| C5 上下文成本 | **未达成·阻塞** | 无真实 qa 单 input token；探针只读会话 input_tokens=29,325 仅作参考，不替代验收 |

**反例门槛**（4 条 ≥3，单测覆盖）：未设 CODEBUDDY_BIN 解析 which 命中/不命中、显式不存在路径 retryable=False、非法 session-id 提交前拒绝、回滚后 qa 链回落 zcode。全部通过（`test_codebuddy_oneshot.py` 14 例 + C4 loader 演练）。

## 四、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | cat orchestrator/v1/adapters/codebuddy_oneshot.py | 适配器 docstring 去专名后 18,734 B | orchestrator/v1/adapters/codebuddy_oneshot.py | 1798537350 | 18734 | b6abbb559275e5f53fe348f2bf95ac02 |
| E2 | cat orchestrator/v1/config/agents.yaml | qa 链首插 codebuddy_oneshot 灰度 | orchestrator/v1/config/agents.yaml | 1798530837 | 5948 | 8de721afc7b81c0f672368abf164607f |
| E3 | git diff 196d8ba9 → 727.3 六件 | 仅含本单六件改动，patch 40,214 B | 虚拟团队/流转/_queue/outbox/DS-DEV-727.3/patch-DS-DEV-727-codebuddy唤醒通道qa灰度.patch | 1798537793 | 40214 | e9e16e1aad5a6ecebe9fb6d4b0237950 |
| E4 | 隔离 worktree 全量 pytest 基线/727.2/727.3 三跑 + 定向 64 passed | 6 failed 711 passed → 修后 3 failed 714 passed，失败集仅同 3 项 g4 | 虚拟团队/流转/_queue/outbox/DS-DEV-727.3/evidence-E4-回归对比.txt | 1798537793 | 2758 | 095e7e7c0f8cc26ac20982571638b4cf |
| E5 | python run_c4.py 删行回滚 + loader load_chain | 回滚后 qa 链 zcode_oneshot 起，其余角色链同，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-727.3/evidence-C4-回滚演练.txt | 1798537793 | 1103 | b9c7bdc494e2a2bdd5c2196c0ebf003e |
| E6 | queue_monitor 硬编码/调度/空队列/无 CODEBUDDY_BIN 现场取证 | C1/C2/C3/C5 未达成阻塞：poll_role 只走 zcode 两通道，wakeup 停用，无真实 qa 票 | 虚拟团队/流转/_queue/outbox/DS-DEV-727.3/evidence-C1C2C3C5-未达成阻塞.txt | 1798537793 | 3484 | 9ade00ed3c8673dd67966aa67299a8c2 |

**E4 原始日志**：`evidence-E4-pytest-base.log`（3 failed/700 passed）、`evidence-E4-pytest-727.2.log`（6 failed/711 passed）、`evidence-E4-pytest-727.3.log`（3 failed/714 passed），均在同目录。

## 五、三必答声明

- **数据口径声明**：本轮未改任何数据清洗/填充逻辑，零写库、零数据表改动（`conflict.writes_tables=[]`）；未引入第三套复权口径。
- **指标来源声明**：本轮未改指标计算，未碰 `indicators/`、未改盘后/实时同步口径。
- **未成交·未执行记录声明**：本轮无回测、无信号，无信号触发未成交记录；**未执行项 = C1/C2/C3/C5 真实 qa 唤醒验收**（架构边界阻塞，见 §三/E6，待 PM 裁定）。

## 六、自查结果

- 定向回归：`a4` + `TestLoaderWiring`（含 E7/E8）+ `test_adapters.py` + `test_codebuddy_oneshot.py` = **64 passed**（rc=0）。
- 全量隔离对比：基线 `3F/700P/3S` → 727.2 `6F/711P/3S` → 727.3 `3F/714P/3S`；727.3 失败集与基线逐条相同（仅 `test_g4_fingerprint_check` 3 项环境性失败）。
- patch 在干净 worktree 从基线 apply rc=0；六件应用后与工作区 MD5 逐件一致。
- C4 回滚演练 loader 级 rc=0，qa 链回落 zcode_oneshot，其他角色链不变。
- 未修改 `scripts/queue_monitor.py` 主逻辑、未动 SYS-9/10/11 顺序、未扩大 qa 之外角色链、未写库、未自审/自结案、未 `git add .`/自提交。

## 七、遗留风险 / 请 PM 裁定

1. **C1/C2/C3/C5 阻塞根因是调度接线缺口**：`queue_monitor.py::poll_role()` 不消费 agents.yaml 链，且 `wakeup_env.sh` 无 `CODEBUDDY_BIN`。若要在不越界条件下验收，请 PM 二选一：A) 另派/扩围授权把 queue_monitor oneshot 投递接入 `adapters.loader.load_chain(role)` 并配置 `CODEBUDDY_BIN`；B) 给出可用的真实新 qa 票与运行环境后由本单补验。本单不擅自改 `queue_monitor`。
2. **测试文件改动说明**：按 PM 退件 §二.1/3 明示要求修改 `test_done_stage_352.py`/`test_zcode_adapters.py`；新增 `test_codebuddy_oneshot.py` 为适配器回归覆盖。均未触碰其他角色链与 SYS-9/10 文件。
