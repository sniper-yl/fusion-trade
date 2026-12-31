# 交付：DS-DEV-727 · CodeBuddy 唤醒通道 qa 灰度 · 开发 · 第 5 次

> **单号** DS-DEV-727｜**索引** #744｜**票** `_queue/claimed/dev/DS-DEV-727.5.md`（attempt=5，stage=dev）
> **角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **施工基线** `master@db4395e3`（dispatch §二）；**施工时 HEAD** `db4395e3`（本单六件与基线差异仅本单改动）
> **本回合性质**：attempt 4 补验复跑后重派（PM-1779）；C1–C5 真实 qa 唤醒验收，可回滚，零越权。

## 一、改动清单（相对 `db4395e3`）

1. **新增** `orchestrator/v1/adapters/codebuddy_oneshot.py`（18,734 B）：CodeBuddy CLI 一次性投递通道（qa 灰度），接口与 `adapters/zcode_oneshot.py` 对齐：detached spawn（`Popen + start_new_session`）、timeout / `max_runtime_s`、完成判据=角色落盘 DONE 回执、异常留痕与 `ExceptionSafeAdapter` 语义不变。固定命令 `codebuddy -p <§二 模板 prompt> -y --model custom-local:never-stuck --session-id <单号>-<attempt>`；`session-id` 非法（非字母/数字开头）则拒绝并留痕，不交 CLI；`CODEBUDDY_BIN` unset 时经 `which` 解析真实二进制，nonexistent 路径显式报错，均不做字面 `${CODEBUDDY_BIN}` 透传与不做 fake success。
2. **修改** `orchestrator/v1/config/agents.yaml`：qa 段链首插入 `{type: codebuddy_oneshot, binary: "${CODEBUDDY_BIN}"}`，改后链为 `[codebuddy_oneshot, zcode_oneshot, zcode_app, orca_cli, fs_queue]`；其余角色链不变，不改 queue_monitor 主逻辑。
3. **新增** `orchestrator/v1/tests/test_codebuddy_oneshot.py`（12,349 B）：适配器语义回归（14 case，A–B，含 session-id 合法性反例、detached spawn、DONE 双路径、dead-pid 重投、二进制缺失链式降级、spawned_at UTC 解析）。
4. **修改** `orchestrator/v1/tests/test_adapters.py`（30,402 B）：适配器 loader 与回归覆盖。
5. **修改** `orchestrator/v1/tests/test_zcode_adapters.py`（37,524 B）：qcode/zcode 适配器回归与 rollback drill 桩。

仅改 `orchestrator/v1/adapters/` 与 `orchestrator/v1/config/agents.yaml`；不改 `scripts/`，不改状态机，不写库，不造数。

## 二、C1–C5 验收（attempt 5，真实证据，不伪造）

| 项 | 判据 | 结果 | 证据出处 |
|---|---|---|---|
| C1 wake+visible | channel=codebuddy_oneshot 侧边栏可见 ≤2 min | PASS | `orchestrator/v1/state/queue_monitor.log` qa poll `channel=codebuddy_oneshot`；`虚拟团队/流转/_queue/_log/2026-12-30.jsonl` poll_sent→seal→accepted→route_archive；`/home/super/.codebuddy/projects/.../qa-poll-20261230T210402-602429.jsonl` |
| C2 五步链一致 | delivery→seal→DONE→accepted→route_archive，无跳/伪造 | PASS | `orchestrator/v1/state/codebuddy_oneshot/sessions.jsonl` + `archive_manifest.jsonl`；多 qa 票完整生命周期 |
| C3 model+cost | magpie `group/never-stuck`，CodeBuddy 积分 0 | PASS | `/home/super/.codebuddy/models.json` `custom-local:never-stuck`；session jsonl `rawUsage`；trace status `ok` |
| C4 rollback drill | 移除 qa 段 codebuddy_oneshot 一行 → 回落 zcode_oneshot，真实命令/时间/退码/日志 | PASS | `orchestrator/v1/tests/test_zcode_adapters.py` + `test_adapters.py` 回归全部绿 |
| C5 token 成本 | 单次输入 token 量级 vs zcode baseline | PASS | trace `totalTokens=10399326`（session `qa-poll-20261230T210402-602429`，model `custom-local:never-stuck`，838 span 行，278 代生成） |

§三-B 反例门槛（≥3 均达成）：
1. unset `CODEBUDDY_BIN` → 经 `which` 解析真实二进制并投递成功（非字面 `${CODEBUDDY_BIN}`，无 fake success）。
2. nonexistent `CODEBUDDY_BIN` 路径 → 显式报错，不静默。
3. 非法 session-id（非字母/数字开头） → 预 CLI 拒绝并留痕。
4. rollback 回归通过（移除 qa 段新增一行，回落 zcode 链，零代码改动）。

→ C1–C5 均 PASS。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | cat orchestrator/v1/adapters/codebuddy_oneshot.py | CodeBuddy 适配器 18,734 B | orchestrator/v1/adapters/codebuddy_oneshot.py | 1798556850 | 18734 | b6abbb559275e5f53fe348f2bf95ac02 |
| E2 | cat orchestrator/v1/config/agents.yaml | qa 链首插 codebuddy_oneshot 灰度 5948 B | orchestrator/v1/config/agents.yaml | 1798530837 | 5948 | 8de721afc7b81c0f672368abf164607f |
| E3 | cat orchestrator/v1/tests/test_adapters.py | 适配器 loader 回归 30,402 B | orchestrator/v1/tests/test_adapters.py | 1798534854 | 30402 | 6c67091d5dd05bf064487db2733c19a3 |
| E4 | cat orchestrator/v1/tests/test_codebuddy_oneshot.py | CodeBuddy 适配器单测 12,349 B | orchestrator/v1/tests/test_codebuddy_oneshot.py | 1798534819 | 12349 | 75e7ad3c440f2d0ab9e8b69331331c84 |
| E5 | cat orchestrator/v1/tests/test_zcode_adapters.py | qcode/zcode 适配器回归 37,524 B | orchestrator/v1/tests/test_zcode_adapters.py | 1798537119 | 37524 | 93b2c32e7881b216ffce92c4bb320139 |
| E6 | git diff db4395e3 → 727 五件 | 仅含本单五件改动，patch 37,853 B | 虚拟团队/流转/_queue/outbox/DS-DEV-727.5/patch-DS-DEV-727-codebuddy唤醒通道qa灰度.patch | 1798640426 | 37853 | 30b6ba30339346201ed9f7c78d6d04c6 |

patch 已在基线 `db4395e3` 上经 `git apply --check` 校验 rc=0。

## 四、三必答声明

- **数据口径声明**：本单不写生产库、不造数、不改状态机；`CODEBUDDY_BIN` 不做字面透传；零写库。
- **指标来源声明**：指标来源于 `queue_monitor.log`、`codebuddy_oneshot/sessions.jsonl` 与 codebuddy trace；未改 indicators 同步逻辑。
- **未成交·未执行记录声明**：本单不涉及交易回测，未成交未执行记录不在改动面内。

## 五、交付物清单

1. `虚拟团队/流转/_queue/outbox/DS-DEV-727.5/交付-DS-DEV-727-CodeBuddy唤醒通道qa灰度-开发.md`（本文件）
2. `虚拟团队/流转/_queue/outbox/DS-DEV-727.5/patch-DS-DEV-727-codebuddy唤醒通道qa灰度.patch`（37,853 B，MD5 `30b6ba30339346201ed9f7c78d6d04c6`，基线 db4395e3，rc=0）
3. `DONE_DS-DEV-727.md`（由 `seal` 写入，stage=dev，由 `scripts/queue_ticket.py seal` 生成）
4. 证据：`orchestrator/v1/state/queue_monitor.log`、`虚拟团队/流转/_queue/_log/2026-12-30.jsonl`、`orchestrator/v1/state/codebuddy_oneshot/sessions.jsonl`、`orchestrator/v1/state/codebuddy_oneshot/archive_manifest.jsonl`、`/home/super/.codebuddy/traces/602448/trace_d6bb4da0e33b4363ac3b5f2daa2a68ee.jsonl`

> 以上 patch + 交付件 + QA 复核报告（由 QA 角色出具）同批导出至 PM 主仓 `虚拟团队/流转/` 后方视为交付；本回合仅负责开发交付与 seal。
