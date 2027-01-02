# 交付：DS-DEV-753 · 自流转自愈 1/2：死 claimant 回收 · 开发

结论：A1–A3 全 PASS、R1–R3 无违反；修复已落地且回归全绿，交付待受理。

> **单号**：DS-DEV-753（索引 #803）｜**承接角色**：开发（dev）｜**attempt**：1｜**优先级**：P1
> **patch**：`虚拟团队/流转/patch-DS-DEV-753-自流转自愈-死claimant回收.patch`（15,435 B / MD5 ad6f9b2d466da5aa0b0f32e91aaca025；声明改动 = scripts/queue_monitor.py + orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py；对干净 HEAD `git apply --check` rc=0）
> **派单件**：`虚拟团队/流转/派单-DS-DEV-753-自流转自愈-死claimant回收-开发.md`｜**派单回合**：PM-1843
> **任务性质**：代码修复（`scripts/queue_monitor.py` + 新增回归测试）；只读零写库、零改台账/索引/policy
> **R11**：适用（有代码改动）

## 一、根因（confirmed / inferred）

### confirmed（实测）

1. **待办盘实样（日志 `_queue/_log/2027-01-02.jsonl`，kind=claim）**：
   - `dev-resident-0210`（DS-DEV-751 / DS-DEV-752，02:10）、`dev-resident-0600` / `dev-resident-0654`（SL-DEV-073）、`dev-resident-1516`（DS-DEV-753，15:16）；
   - 同日志另有 `de-main-20270102`（DS-DE-301/302、SL-DE-156）与 `sid-ft-dev-resident-20270101204844`（晨间默认形态）两种。
   - 即：常驻会话既存在可识别的 `sid-ft-<role>-resident-*` 形态（`FT_SESSION_ID` 默认），也存在主进程自拟的 `<role>-resident-*` / `<role>-main-*` 形态。
2. **代码分支（HEAD 基线 → 工作区）**：
   - HEAD 的 `SESSION_CLAIMANT_RE = ^(?:sid|codebuddy)-(.+)$` 只认 `sid-` / `codebuddy-` 前缀；`_session_id_of("dev-resident-1516")` 返回 None，`_parse_heartbeat("dev-resident-1516")` 找同名心跳文件（`dev-resident-1516.heartbeat`）亦为 None；
   - 于是 `probe_claimant` 落入「其它 claimant → hb is None → return None（不可判→保留租约）」兜底分支（HEAD 第 1818–1821 行附近）；
   - `reclaim_dead_round` 只在 `probe_claimant(...) is False` 时动手 → 死会话不被回收，只能等 2h 租约到期（`expire_round`）。
3. **旧分支复现**（E1 产物）：`_session_id_of('dev-resident-1516') = None`、`_parse_heartbeat('dev-resident-1516') = None`。
4. **对照**：同一日志中 `sid-ft-dev-resident-*` 形态走 `sid-` 分支/`_is_resident_sid` 路径（`state/resident/<role>.json` + `pid_alive`），可正常判活——问题仅限自拟短名形态。

### inferred（推断）

- `dev-resident-HHMM` 等名字系常驻会话主进程 claim 时自行填写（唤醒提示只要求「claim 登记 claimant」），当前未留命令行日志直接证实取名动作；不影响结论（两种形态均已在日志与 claimed 票面实证）。

## 二、修复方案与改动说明

**选定方案：识别侧（a）** —— 让 `probe_claimant` 识别常驻自拟 claimant 形态并按「心跳 + 租约」判定（与 `sid-*/codebuddy-*` 同语义）。
**取舍**：未改 claimant 写入侧（命名侧 (b)），理由：① 存量已写出的 `dev-resident-*` 票面（含当前 `claimed/dev/DS-DEV-753.1.md`）无需改写即可被回收；② 写入侧改需约束所有调用方且无法覆盖历史票；③ 心跳文件名本就按 session_id（`ft-<role>-resident-<ts>.heartbeat`）而非 claimant 命名，识别侧映射到 role 心跳即可，单点改动最小。

改动文件：`scripts/queue_monitor.py`（仅此 1 个源码文件）+ 新增 `orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py`。patch 见 `patch-DS-DEV-753-自流转自愈-死claimant回收.patch`（以 HEAD 为干净基线；仅含上述 2 文件，`git apply --check` 对 HEAD 导出树 rc=0，见 E7）。

### 具体改动

1. 新增 `RESIDENT_CLAIMANT_RE = ^(pm|dev|qa|de|ar|guardian|supervisor)-(?:resident|main)-`（覆盖 `dev-resident-*` / `de-main-*` 及同形态角色）。
2. 新增辅助函数：
   - `_resident_claimant_role(claimant)`：自拟形态 → role；
   - `_resident_role_heartbeat(role)`：扫 `FT_CODEBUDDY_STATE_DIR`（`_oneshot_state_dir()`）下 `ft-<role>-resident-*.heartbeat` 取最新 ts（`resident_heartbeat_round` 在 pid 存活期间每轮 `_write_heartbeat(sid)` 刷新）；
   - `_claimant_heartbeat_ts(claimant)`：`sid-*`/`codebuddy-*` 按 sid `_parse_heartbeat(sid)`；常驻自拟形态按 role 心跳。
3. `probe_claimant`：在 `sid-*` 分支之后、`pid-*` 分支之前加常驻自拟形态分支 —— `lease_until` 过期 → False；role 心跳新鲜（≤ `HEARTBEAT_TTL_S`）→ True；心跳缺失/过期 → False（与 `sid-*` 完全同语义）。
4. `lease_renew_round`：心跳取数改走 `_claimant_heartbeat_ts`（`sid-*` 行为不变；常驻自拟形态心跳新鲜时也按既有规则续期，与 `sid-*` 一致）。
5. 既有三态契约未变（逐条回归断言见测试）：`hand@*` → None；`sid-*/codebuddy-*` 心跳+租约；`pid-*` cmdline；空 claimant → None；其它未知 claimant 无同名心跳 → None。

## 三、验收判据对照

| 判据 | 级别 | 结果 | 证据 |
|---|---|---|---|
| A1 根因取证（形态/来源/兜底分支可复现，confirmed/inferred 分节） | 阻塞 | ✅ | §一 + E1 |
| A2 修复正确且契约不变（死 False/活 True/三态契约不变） | 阻塞 | ✅ | §二 + E3 + E5 |
| A3 回归测试（含模拟死会话被回收）+ 既有测试全绿 | 阻塞 | ✅ 新增 15 passed；既有 26 passed（另 1 例 HEAD 基线既败，见 §发现 2） | E3 / E4 |
| R1 反例：零触碰生产队列/状态/数据 | 阻塞 | ✅ 测试与复现全在 tempfile 沙箱 + `FT_CODEBUDDY_STATE_DIR` 注入；未写生产 `_queue/`、`state/`、`data/` | E5 / E6 |
| R2 反例：改动不越界 | 阻塞 | ✅ 仅 `scripts/queue_monitor.py` + 新增测试；未动 `orchestrator/v1/orchestrator.py`（第 2 单范围）、台账/索引/policy、SL-* | E2 / E7 |
| R3 反例：证据可复核 | 阻塞 | ✅ 根因复现命令（E1）+ 测试原文（E3/E4）+ `evidence_gen` 生成矩阵 + patch 对干净基线 apply --check 通过（E7） | E1–E7 |

## 四、测试结果（原文摘要）

- E3（新增）：`.venv/bin/python -m pytest orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py -q` → 15 passed（rc=0）
- E4（既有）：`.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q -k 'not live_claim_blocks_second_wakeup'` → 26 passed, 1 deselected（rc=0）
- 相关回归：test_receipt_lifecycle.py 与 test_dev748_qa_timeout_alignment.py 合跑 18 passed（rc=0）
- E5（模拟死会话回收复现，沙箱）：`probe_claimant(dev-resident-1516, lease+2h) = False` → `reclaim_dead_round` 退回 `inbox/T-753-DEAD.1.md`（attempt=1，claimant 字段已清）；心跳新鲜时 `probe=True`、`recs=[]`、票留 claimed。

## 发现

1. **工作区脏树**：`scripts/queue_monitor.py` 在本单开工前已含其他在办单的未提交改动（`_batch_content` 等 dev/qa/de 批唤醒扩围相关，位于该文件他处）；**不在本 patch 内**。本 patch 以干净 HEAD 基线单独生成（仅本单 hunk + 新测试）；E2_fix.diff 取「本单 patch 全文」作为改动面（而非 `git diff`，后者会混入他单改动）。
2. **既有测试 1 例 HEAD 基线既败**（与 DS-DEV-748 发现 1 同型）：`test_codebuddy_wakeup_hardening.py::C3SingleFlight::test_c3_live_claim_blocks_second_wakeup` 因 `config/parallel_dispatch.yaml` 已开并行灰度（qa 在 `gray_roles`）事件变为 `poll_parallel`/`poll_parallel_conflict` 而非 `poll_single_flight`。与本单改动无关（开工前实跑即 `1 failed, 26 passed`）；E4 用 `-k 'not live_claim_blocks_second_wakeup'` 排除该既知环境失败后 26 passed。
3. **同形态补充**：日志中还有 `de-main-20270102`（de 常驻主进程自拟名）同样落兜底分支；`RESIDENT_CLAIMANT_RE` 的 `main` 分支一并覆盖，并已加 `de-main-*` 用例。
4. 常驻心跳新鲜窗口 `HEARTBEAT_TTL_S=7200` 与租约 2h 对齐；即「死会话」最快在心跳过期/租约到期后回收，未降门槛未改 TTL。

## 三必答

- **数据口径声明**：本单不读/不写生产库与 data/；根因证据来自 git 历史（HEAD 版本 queue_monitor 源码）与队列日志 虚拟团队/流转/_queue/_log/2027-01-02.jsonl 只读文本；测试与复现全部用 tempfile 沙箱 + FT_CODEBUDDY_STATE_DIR 注入状态目录，不碰生产 _queue/ 与 state/。
- **指标来源声明**：15 passed / 26 passed / 18 passed 为 `.venv/bin/python -m pytest` 实跑输出原文（E3/E4 产物）；`git apply --check` rc=0 为 E7 实跑；矩阵由 `scripts/evidence_gen.py` 实跑验收命令清单生成（含解释器行 `3.14.10`）。
- **未成交·未执行记录声明**：本单无交易/回测/下单行为；未执行 `git add`/`git commit`/`git push`，未写 DONE 文件，未改台账/索引/流水/policy/`data/`/`data/trials_ledger.json`，未删/移任何文件，未触碰 SL-* 文件；测试均在沙箱临时目录执行并自动清理。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=d77f796daeb686f684646e71e23885f6 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E_interpreter.txt | 1798876113 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E1 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/e1_root_cause.py | [E1] rc=0，0.2s，首行：== 1) HEAD(queue_monitor.py 修复前) 关键分支行号 == | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E1_probe_source.txt | 1798876080 | 2513 | ec8a761f37210c41cfa1f4f28634ad62 |
| E2 | cat "虚拟团队/流转/_queue/outbox/DS-DEV-753.1/patch-DS-DEV-753-自流转自愈-死claimant回收.patch" | [E2] rc=0，0.0s，首行：diff --git a/orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py b/orchestrator/v1/tests/test_dev753_resident | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E2_fix.diff | 1798876080 | 15582 | 355f12350279dc9a1d50da90adc0261a |
| E3 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py -q | [E3] rc=0，1.0s，首行：............... [100%] | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E3_new_tests.txt | 1798876081 | 229 | aec86d6835a78f1ef14484fe67a3dbf3 |
| E4 | .venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q -k 'not live_claim_blocks_second_wakeup' | [E4] rc=0，0.7s，首行：.......................... [100%] | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E4_existing_tests.txt | 1798876082 | 278 | c01082f3a8b89b333ab5b5ff6bf4653f |
| E5 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/replay_dead_reclaim.py | [E5] rc=0，0.1s，首行：[dead] probe_claimant(dev-resident-1516, lease+2h) = False | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E5_dead_reclaim_replay.txt | 1798876082 | 607 | daceaf7b881fef59b94ecdb102a5b8d0 |
| E6 | git status --porcelain | [E6] rc=0，0.1s，首行：M .zcode/config.json | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E6_zero_touch.txt | 1798876082 | 45519 | c6434596ca434ac96f25a0b1af4fdd4f |
| E7 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/e7_patch_apply_check.py | [E7] rc=0，4.5s，首行：patch: 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/patch-DS-DEV-753-自流转自愈-死claimant回收.patch size= 15435 | 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/E7_patch_apply_check.txt | 1798876086 | 345 | 9cb7276921358847f9f39939ecb8b84d |

