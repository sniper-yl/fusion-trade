# 复核报告：DS-QA-340 · R11 独立复核 DS-DEV-357 自流转框架修复批

> **单号**：DS-QA-340｜**索引**：#697｜**角色**：测试/质量（R11 独立复核）
> **被复核单**：DS-DEV-357（#696，自流转框架修复批 D1–D8 + R7 追加 D9）
> **性质**：纯文档/只读复核（不写库、不改码、不 commit、未碰索引/台账）
> **被复核交付件**：`虚拟团队/流转/交付-DS-DEV-357-自流转框架修复批-开发.md` + `patch-DS-DEV-357-自流转框架修复批-开发.patch`
> **独立性**：所有数字独立重跑/独立探针（自写 `/tmp/qa340r/probe_mine/qa340_probe.py`），不采信 dev/PM 自述
> **基线**：`689d8be`（交付自述基线，本报告独立复核确认）
> **复核时间**：2026-12-23T23:30Z–23:55Z（UTC）

## §〇 结论

**FAIL（阻断项 C4）。**

- 通过：C1、C3、C5、C6、C7、C9、C10
- 带注通过：C2（隔离成立、零新增失败；`rc=0` 在本环境不可复现，见 C2）
- **不通过：C4（D3/C-4 投递前三条守卫）——`done` 守卫与 `no_receipt_but_artifact` 守卫在生产数据格式下恒不命中（空转），只有 `claim`/`paused` 两条有效。**
- C8 带注通过（#695 重放的 Evidence Matrix 缺表属存量形态，无回溯影响）

阻断理由：D3 的立意就是「执行方已交付（等 advance 收）不再重投」，而两条相关守卫在当前真实卡 `pending_at`（epoch float）下经 `parse_iso(str(epoch))` → `None` 直接返回，等于没有守卫。补丁对 C-4 的修复目标未达成，且现有测试未覆盖这两条守卫（F2），故不能按「通过」放行。修复面很小（两处 4 行 + 两条守卫用例），但必须回开发返工后重跑 C4。

## §一 对象、基线与三源

| 项 | 实测值（独立计算） |
|---|---|
| 交付件 | 22,594B · mtime `2026-12-23T11:53:48Z` · MD5 `46cdf261d2ecf26bfe4136e67170a97f`（与回执自述一致） |
| patch | 98,956B · mtime `2026-12-23T11:31:47Z` · MD5 `b149dcf25d547cbc42a7831d88b5f2c9` · `diff --git` **23** 个 |
| 回执 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-357.md` · 5,875B · MD5 `e2d78957af9b44b2c63c89afdde0301e`（`stage: check`） |
| 基线 | `689d8be`；独立 worktree `/tmp/qa340r/v357`（`git apply --check`/`apply` 均 **rc=0**） |
| 一致性 | apply 后 23 文件 sha256 与主仓 `HEAD` 逐文件相同 **23/23**（`/tmp/qa340r/c1b_hash_compare.txt`）→ 复核对象＝已入库代码 |

> 说明：主仓 `HEAD`（`97774b8`）已含本补丁内容；本复核仍以 `689d8be`+patch 独立重建，并用逐文件哈希证明「补丁内容 == 主仓代码」，避免只读主仓带来的先入偏差。

## §二 判据 C1–C10 逐条复核

> 运行环境：`/home/super/workbuddy/fusion-trade/.venv/bin/python`（3.14.10），cwd 均在隔离 worktree；探针一律跑在 `/tmp` 沙箱 V1 根（`safeio.V1_ROOT` 重绑），**未在主仓工作区跑任何会写真实卡的套件**。

### C1 三件齐 + MD5 + 干净 apply — **PASS**

- `md5sum` 三件与回执自述逐字一致（见 §一）。
- 干净 worktree `git apply --check` → `check_rc=0`；`git apply` → `apply_rc=0`；工作树变更 20 M + 3 新文件 = 23，与 patch 清单一一对应。
- 23 文件 apply 后 sha256 == `HEAD`（SAME 23 / DIFF 0）。

### C2 D1/C-2 测试隔离 — **PASS_WITH_CAVEAT**

- 补丁版全量：`Ran 447 tests`，`FAILED (failures=5)`；基线（689d8be 无补丁）全量：`Ran 437 tests`，`FAILED (failures=5)`。**净增 10 个用例、零新增失败、无新增 skip、无删用例**（`git diff` 检查 `def test_` 删行 = 0）。
- 失败集完全相同且都在 `tests/test_zcode_adapters.py`（`test_e5_deliver_accepted` / `test_e6_approval_signal` / `test_e6_session_not_found_permanent` / `test_hold_after_delivery_max_is_bounded` / `test_hold_after_delivery_waits_for_idle`），原因是本环境常驻宿主不可用（`FT_ZCODE_MODE=host`）。**基线同 5 红 → 非本补丁引入**。pytest 复跑同样 5 红（基线/补丁一致）。
- 真实卡隔离：补丁 worktree 的 `tasks/ sessions/ state/` 共 **719** 个文件 sha256 快照，跑完全量后 `diff` **0 行**（`wt_before.txt`/`wt_after.txt` MD5 相同，`6b269a78…`）。
- **CAVEAT**：dev/PM 所述「主仓 447 OK」在本隔离环境**不可复现**（同样 5 红，py3.12 另多 1 个 `pytest` 缺失导入错误）；判据按「基线/补丁 A/B 等值」成立，`rc=0` 记为**不可证项**，不据此否定隔离修复本身。

### C3 D2/C-3 回执 stage 口径 — **PASS**

- 源码/模板三处同口径：`orchestrator.py` PENDING 正文含 `stage: {stage}` 且明示「禁写 done」；`scripts/dispatch_template.md` 与 `纲领/06` 各补 `<当前阶段实值，如 dev / test / check>` + 「禁写 done」示例（06 仅 +13 行，见 C10）。
- 探针：`stage: done` 的 DONE 入 `collect` → `verdict=rejected`，`reasons` 含 `stage_mismatch: fm.stage='done' ≠ 期望 'test'`，卡片仍在 `tasks/test`（未动）。
- 探针：无 DONE 有交付件 → `collect` 返回 `none`，`state/history.jsonl` 落 `no_receipt_but_artifact` 事实行（含 artifact 名），不推进。

### C4 D3/C-4 三条守卫 — **FAIL（阻断）**

| 守卫 | 单元探针（ISO 夹具） | 生产格式（真实卡 `pending_at`=epoch float） |
|---|---|---|
| ① `done`（任意阶段 DONE 晚于本阶段 pending_at） | 命中（新 DONE → 返回路径；旧 DONE → None） | **恒 None（空转）** |
| ② `claim`（在租期内的认领） | 命中（holder 可见） | 命中（不依赖 pending_at） |
| ③ `paused`（索引词=暂缓） | 命中；`执行中` 不命中 | 命中（不依赖 pending_at） |
| ④ `no_receipt_but_artifact`（产物在案无回执） | 命中（返回产物路径） | **恒 None（空转）** |
| ⑤ `done_landed` 跨阶段 | `test` DONE → test=True / dev=False；legacy 无 stage → False 且 observation=1 | 与左同（按文件，不看 pending_at） |

**缺陷（可精确定位）**：

- 生产写入端：`orchestrator.py:295` `disk.setdefault("pending_at", {})[stage] = time.time()` → 卡片里是 **epoch float**（实测在办卡 `DS-DEV-358.json`：`{"check": 1798067018.6435943}`）。
- 守卫读取端：`wakeup.py:448` 与 `wakeup.py:490` 均为 `threshold = parse_iso(str(epoch))`；`parse_iso` 只吃 ISO8601，float 字符串 → `None` → 函数提前 `return None`。
- 独立复现（`/tmp/qa340r/probe_realformat.log`，以真实卡 `DS-DEV-358` 的 `pending_at` 驱动）：
  - `guard_done(real float) = None`、`guard_artifact(real float) = None`
  - 同一函数喂 ISO 对照：两条均命中 → 证明**不是逻辑写错，而是格式不兼容导致生产空转**
  - `parse_iso(str(1798067018.64)) = None`
- 影响：wakeup 在「执行方已交付、advance 尚未收卡」的窗口内**不会因 DONE/产物在案而跳过 spawn** → 重复投递（C-4 要治的病原样存在）；台账/卡片不因此损坏，属投递侧放大而非数据破坏。

### C5 D4/C-5 指针兼容 — **PASS**

自造 4 例（均在沙箱流转区）：
- 仅 `复核单-<tid>-*.md` → 命中；
- 仅 `派单-<tid>-*.md` → 命中；
- 两者并存 → 取 `派单-…`（优先级正确）；
- test 阶段同时有 `派单-<tid>-R11-*.md` 与普通派单 → 取 R11；`dev` 阶段不取 R11（仅 test 生效）。

### C6 D5/C-6 落盘闸门 — **PASS**

- 无交付件 + 合法 DONE → `verdict=rejected_no_artifact`，卡片仍在 `tasks/test`（未动）。
- 交付件 120B（<200B）→ `rejected_no_artifact`。
- 足量复核报告 → `verdict=accepted`，`state/done_inbox/DS-QA-342__test.json` 生成。
- oneshot response：`finalize_response` 落 `state/oneshot/<tid>__<stage>.resp.md`，**4,226B**（4KB 内容 + 固定头），第二次调用返回 `None` 且文件字节不变（幂等）。

### C7 D6/C-7 告警外发 — **PASS**

- 沙箱 `escalations.jsonl` 喂 L0–L4 五行 → `alarm.jsonl` 只新增 **2** 条（L3、L4），L0–L2 不外发；`escalations.jsonl` 字节前后完全相同（只读）。
- 第二次运行：`rc=0`，`escalation_nonce` 行数 **2→2**（幂等 0 新增），`state/escalations_seen.json` 存在。
- `--dry-run`：`rc=0` 且不写 `alarm.jsonl`。
- `levels.py` 不在补丁清单（`escalate()` 语义未改）。

### C8 D7/C-8 QA 交付件 — **PASS_WITH_CAVEAT**

- `accept_prefixes("QA") == ("复核报告-", "交付-")`；`复核报告-*.md` 在 `three_read.ARTIFACT_GLOBS` / `artifacts.ARTIFACT_GLOBS` / `v1bridge.ARTIFACT_GLOBS` 三处均在位。
- 复核报告 + 交付指针并存 → 取复核报告（优先级正确）。
- 只剩指针件 → `structure_gate.check_deliverables(prefixes=("复核报告-",))` 判 `missing=['无交付件']`。
- 矩阵未放宽：缺矩阵 → 不过；完整 E1–E5 → 过。
- 只读重放 #689（DS-QA-337）/ #695（DS-QA-339）：两卡均能按 `复核报告-` 命中交付件；#337 矩阵校验过。#339 报告无 `## Evidence Matrix` 表 → 矩阵校验不过（**存量形态**：该单 12-23 已结案，`close_release` 有 `EVIDENCE_GATE_SINCE` 存量豁免；对后续新单无回溯影响，记为观察 F3）。

### C9 D8/C-9 close_release 归属过滤 — **PASS**

- `_belongs_to_task`：本单号两种写法均识别（`交付-DS-DEV-997-…`、`dsdev997_…`），他线文件（`slde143_…`）不识别。
- `run()` 两分支（沙箱驱动）：未 tracked 新源码为他线文件 → **rc=0**（仅警告）；为本单文件 → **rc=1**（硬失败并给点名 add 补救）。他线假阳性已消除，本单漏合保护未破。

### C10 域与纲领 — **PASS**

- patch 23 文件全部在 `orchestrator/v1/**`、`scripts/*.py`、`scripts/dispatch_template.md`、`纲领/06`；`data/` 命中 **0**、`SL-*` 命中 **0**、`state_map.py`（六词映射）未动。
- `纲领/06` diff：仅 §4 示例块 +13 行（HEAD 侧 14 个 `+` 行含 `+++` 行）；sha256 前 `57d27d6d…` → 后 `33312e9e…`，与 `VERSION.md` `v2026-12-24.1` 登记的 06 指纹一致；9 份纲领逐文件指纹全部一致，合计指纹 `76cd7559…`（按 00–08 内容拼接重算）一致。

## §三 发现与风险清单

| # | 级别 | 发现 | 证据 |
|---|---|---|---|
| F1 | **P1 阻断** | D3-1 `done` 守卫与 D3-4 `no_receipt_but_artifact` 守卫在生产 `pending_at`（epoch float）下恒空转；C-4 目标未达成 | `wakeup.py:448/490` + `orchestrator.py:295`；`probe_realformat.log` |
| F2 | P1 | 三条守卫中仅 `claim` 有用例（`test_dev356_auto_flow.py:545`）；`done`/`paused`/`no_receipt_but_artifact` 零覆盖，故 F1 未被自测发现 | `grep '"guard"' tests/*.py` 仅 3 处有效断言 |
| F3 | P2 | #695（DS-QA-339）存量复核报告无 Evidence Matrix，若按现行矩阵闸门重放会被判缺表；无回溯影响（已结案 + 存量豁免） | `C8f replay` 输出 |
| F4 | P3 | 「套件 rc=0」不可复现（5 红为基线同现的环境性失败，host 常驻会话不可用）；非补丁缺陷，但 dev/PM 的绿色自述在本环境不成立 | `base_full.log` / `patch_full.log` |
| F5 | P3 | D9 的 -32004 真实宿主行为未实测（本复核用 mock client + 代码路径核验：有界重试 ≤ `RESUME_RETRY_MAX=2`、Session not found→`session/new` 重建并记 `app_session_rebuilt`、耗尽后降级、`_log_downgraded` 落 `downgraded`、`deliver_chain` retryable 续降级且首 ok 即停） | `probe_run3.log` D9a–D9e |

## §四 处置建议

1. **返工（阻断）**：新增 `_epoch_or_iso(value)`（数值/数字字符串 → `datetime.fromtimestamp(..., tz=utc)`；ISO 原样），`wakeup.py:448` 与 `wakeup.py:490` 改用它；两处行为与今日 ISO 对照完全一致，且对真实卡 float 生效。
2. **补测试（阻断）**：为 `guard=done` / `guard=paused` / `guard=no_receipt_but_artifact` 各补 1 正 1 反用例，**夹具必须用卡片真实格式（epoch float）**，不得只喂 ISO；建议再加一条「从 `orchestrator.py` 写入端到守卫读取端」的贯通用例，防止同类格式漂移。
3. **不阻断、可并行**：F3 记为存量形态，无需为本单返工；F5 建议后续在有真实宿主的环境补一次 -32004 端到端实测（可挂 DS-DEV-358 或单独探针单）。
4. 返工后只需重跑 C4（含 F1/F2 复现命令）+ 全量 A/B；C1/C3/C5–C10 结论可沿用本报告（代码面未变时）。

## 三必答声明

- **数据口径**：本单为纯文档/只读复核。未读 `data/` 下任何库文件、未写库、未改码；被核对象仅为 23 个文本文件与 `orchestrator/v1` 代码。复权口径未触及（R11 不涉）。
- **指标来源**：不涉交易/收益指标。报告内全部数字（用例数、失败数、文件数、字节数、哈希、行数）均来自下方 Evidence Matrix 所列命令的当场重跑，未引用 dev/PM 数字。
- **未成交·未执行记录**：未执行任何交易/选股/信号指令；未触发任何 oneshot 真会话（D9 用 mock client）；未在主仓工作区跑会写真实卡的套件；全部探针在 `/tmp` 沙箱 V1 根内完成。

**未成交声明**：本复核不产生任何成交或委托，亦未触发任何实盘/模拟盘动作。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 C1 apply | `git worktree add --detach /tmp/qa340r/v357 689d8be && git apply --check/--apply patch` | check_rc=0 apply_rc=0；23 文件（20M+3新） | `/tmp/qa340r/patch_files.txt` | 2026-12-23T23:37:07Z | 838 | e20da8b4d4576dca2115c2d6ac2a92e4 |
| E2 C1b 一致性 | `while read f; do sha256sum wt/$f vs git show HEAD:$f; done < patch_files.txt` | SAME=23 DIFF=0（补丁==主仓代码） | `/tmp/qa340r/c1b_hash_compare.txt` | 2026-12-23T23:50:47Z | 1000 | 0626bfc948b3e210fd185debc161f794 |
| E3 C2 A/B | `python -m unittest discover -s tests -p 'test_*.py'`（base357 与 v357 各一次）+ 719 文件 sha 快照 | base 437/5红；patch 447/5红（同集）；快照 diff=0 | `/tmp/qa340r/base_full.log` · `/tmp/qa340r/patch_full.log` · `wt_before/after.txt` | 2026-12-23T23:41:08Z / 23:42:04Z / 23:37:27Z / 23:42:12Z | 17166 / 17030 / 98340 / 98340 | 94ce39b7ef03a13d81a40f4d1ca38957 / 194c0bb51145ad40f8b8884f22145849 / 6b269a78552e57b5e3105b050c1df5dc / 6b269a78552e57b5e3105b050c1df5dc |
| E4 C3–C9+D9 探针 | `.venv/bin/python /tmp/qa340r/probe_mine/qa340_probe.py` | 22 项 PASS，1 项 C6d 为探针断言口径错（另行复验 PASS） | `/tmp/qa340r/probe_run3.log` | 2026-12-23T23:48:21Z | 4528 | 7ceef78c2ef837e64d33725e574f6c79 |
| E5 C4 阻断复现 | 用真实卡 `DS-DEV-358.json` 的 `pending_at` 驱动两守卫 + ISO 对照 | float→None/None；ISO→命中/命中；`parse_iso(str(float))=None` | `/tmp/qa340r/probe_realformat.log` | 2026-12-23T23:49:52Z | 372 | 307aaa57b307ea1938c086995b746ad9 |
| E6 C10 域/纲领 | `git diff 689d8be --stat` + 06 sha256 + `cat 0[0-8]*.md \| sha256sum` + VERSION 比对 | 23 文件/0 data/0 SL/06 +13 行；06 33312e9e 已登记；合计 76cd7559 | `/tmp/qa340r/c10_domain.txt` · `/tmp/qa340r/fp_now.txt` | 2026-12-23T23:50:47Z / 23:42:25Z | 404 / 857 | 711c7cf2a0c2287b2e1e3d4bb0de72d0 / 07f815b5a1e9f9b1f495cc7bd0bc884e |

## 可复跑命令（最小集）

```bash
# C1/C1b
cd /home/super/workbuddy/fusion-trade
md5sum 虚拟团队/流转/交付-DS-DEV-357-自流转框架修复批-开发.md \
       虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch \
       orchestrator/v1/sessions/dev/DONE_DS-DEV-357.md
git worktree add --detach /tmp/qa340r/v357 689d8be
cd /tmp/qa340r/v357 && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch

# C2 A/B（unittest 与 pytest 同口径）
cd /tmp/qa340r/base357/orchestrator/v1 && .venv/bin/python -m unittest discover -s tests -p 'test_*.py'
cd /tmp/qa340r/v357/orchestrator/v1   && .venv/bin/python -m unittest discover -s tests -p 'test_*.py'

# C3–C9 + D9 独立探针（自写，非 dev 用例）
cd /tmp/qa340r/probe_mine && /home/super/workbuddy/fusion-trade/.venv/bin/python qa340_probe.py

# C4 阻断复现（关键）
cd /tmp/qa340r && /home/super/workbuddy/fusion-trade/.venv/bin/python - <<'EOF'
import sys, json, tempfile, pathlib
sys.path.insert(0,'/tmp/qa340r/v357/orchestrator/v1')
import safeio, wakeup, three_read
root=pathlib.Path(tempfile.mkdtemp()); v1=root/'orchestrator/v1'
for d in ('sessions/qa','state/receipts'):(v1/d).mkdir(parents=True)
flow=root/'虚拟团队/流转'; flow.mkdir(parents=True)
safeio.V1_ROOT=v1; safeio.REPO_ROOT=root; three_read.AUTHORITY['flow']=flow
pa=json.load(open('/home/super/workbuddy/fusion-trade/orchestrator/v1/tasks/check/DS-DEV-358.json'))['pending_at']
(v1/'sessions/qa/DONE_DS-DEV-358.md').write_text('---\ntask_id: DS-DEV-358\nstage: check\nrole: qa\n---\n')
(flow/'交付-DS-DEV-358-值班员-开发.md').write_text('x'*300)
print(wakeup._done_any_stage_mtime_after('DS-DEV-358','check',pa))          # 期望命中，实测 None
print(wakeup._artifact_after_pending('DS-DEV-358','check',pa))              # 期望命中，实测 None
print(wakeup._done_any_stage_mtime_after('DS-DEV-358','check',{'check':'2026-12-23T00:00:00Z'}))  # 对照命中
EOF
```

---

*测试/质量 · 2026-12-24（UTC 2026-12-23T23:55Z）· R11 独立复核 · 结论 FAIL（C4 阻断，其余通过/带注）*