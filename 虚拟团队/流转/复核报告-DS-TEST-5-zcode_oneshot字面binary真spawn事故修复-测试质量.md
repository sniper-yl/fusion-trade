# 复核报告｜DS-TEST-5 · zcode_oneshot 字面 binary 真 spawn 事故修复（f8c87e1）独立复核

> **产出会话**：测试/质量（独立会话，**首次**；非 PM/架构/数据工程/开发代跑）
> **复核对象**：commit `f8c87e1`（父 `0f987d8`）· 文件 `orchestrator/v1/adapters/zcode_oneshot.py` + `orchestrator/v1/tests/test_zcode_oneshot.py`
> **对应复核单**：**无派单件**（见 §零：本单号为测试夹具单号，全仓零立项 → 非派单流程；本报告按「缺陷复核」体例出具）
> **本报告 mtime**：2026-12-23 12:2x（+08:00）

---

## §零 投递判定：本次骨架投递是**测试误 spawn**，不是任务单

收到的投递形态：

```
【骨架投递】单号：DS-TEST-5｜阶段：check
任务单：p.md
指令：请阅读任务单后执行。
```

按「全仓找不到任务单 → 单号只命中测试夹具 → 夹具行含同名单号」三步判定，**三条全中**：

| # | 判据 | 实测结果 | 结论 |
|---|---|---|---|
| ① | 任务单文件是否存在 | `find . -name "p.md"`（含 `data/`、`.git` 排除）**零命中**；`/tmp` 沙箱、各 worktree 亦零命中；`git log --all -- p.md` 空 | **无任务单** |
| ② | 单号 `DS-TEST-5` 的全仓分布 | `grep -rn DS-TEST-5`（排除 `data/`、`05-台账.md`）**仅 3 处**：`tests/test_zcode_oneshot.py:152`（夹具）、`state/receipts/DONE_DS-QA-338.md:19`、`DONE_DS-QA-335_*.md:44`（两份历史回执中对该事故的**记述**，非任务本体） | **仅命中测试夹具** |
| ③ | 夹具行是否含同名单号 | `orchestrator/v1/tests/test_zcode_oneshot.py:152` = `r = ad.deliver("qa", "DS-TEST-5", "p.md", "check")` —— **单号、任务单名 `p.md`、阶段 `check`、角色 `qa` 四者全一致** | **夹具即投递源** |

**索引/台账侧独立佐证**：`虚拟团队/流转/00-任务闭环索引.md` 与 `虚拟团队/05-台账.md` 中 `DS-TEST-5` **零立项**
（台账两处命中均为「未立项单号」的历史记述，见台账 84068 行 O-2 观察项）。

**结论**：`DS-TEST-5` 是**单元测试夹具单号**，从未立项为任务；本次投递由
`test_zcode_oneshot.py` 的**单测把真实 zcode 会话拉起**所致。**不按任务单执行，不去寻「真实 DS-TEST-5 任务单」。**

### §零.1 直接物证：**本会话自身即误 spawn 实例**

| 物证 | 实测 |
|---|---|
| 本会话祖父进程 | PID **2550** = `node .../server-cli.js --prompt 【骨架投递】单号：DS-TEST-5｜阶段：check 任务单：p.md 指令：请阅读任务单后执行。 --cwd /home/super/workbuddy/fusion-trade --mode guarded` |
| 进程链 | `$$` → `2582`（`zcode-cli`）→ **2550**（`server-cli.js --prompt`）→ `1` |
| 落地状态 | `state/oneshot/DS-TEST-5__check.json`（`pid: 5320`）+ `DS-TEST-5__check.log`（含 `Error: Turn execution failed`） |
| 同时段第二个实例 | PID **4171053**，同一条 `--prompt` 文本（10:36:56 起） |

→ **实测确认：单测夹具把真实 zcode 会话拉起了至少 2 次，本会话是其中之一。**

---

## §一 根因（复现于未修复基线，未 spawn 路径）

`orchestrator/v1/adapters/zcode_oneshot.py::_resolve_binary`（修复前 `:168-175`）候选顺序为
`binary 字面量 → $ZCODE_BIN → which("zcode")`：

```python
for cand in (_expand(self._binary), os.environ.get("ZCODE_BIN", "").strip() or None,
             shutil.which("zcode")):
    if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
        return cand
```

指名**不存在的字面路径**（`binary="/nonexistent/nope"`）时，该字面量被跳过 → 回落 `$ZCODE_BIN`
（实测环境 `ZCODE_BIN=/home/super/.zcode/server/bin/zcode`，**真 zcode**）→ 本该断言「永久失败」的单测
把**真实会话**拉起。`_base_command()`（`:177-189`）走 `_resolve_binary()`，故**必达 spawn 路径**。

**复核方独立复现（不 spawn）**（基线 commit `0f987d8`）：

```
_resolve_binary() -> /home/super/.zcode/server/bin/zcode     ← 应为 None
EXPECTED (per fixture intent): None  (literal path is authoritative, must not fall back)
ACTUAL FALLBACK TO ENV/which: True
```

**假绿面**：该用例 `test_t5_binary_missing_permanent`（`:150`）在基线上**实测失败**（见 §三），
即事故不是「测试通过」，而是**测试把真会话拉起来后仍判失败**——**断言与执行同时错位**，
只修断言不修执行 = 事故持续复发。

---

## §二 修法与生产面影响（复核方独立验证）

**修法**（`f8c87e1`，`zcode_oneshot.py:176-178`，+8 行）：

```python
raw = self._binary.strip() if isinstance(self._binary, str) else ""
if raw and not _ENV_RE.match(raw):
    return raw if (Path(raw).is_file() and os.access(raw, os.X_OK)) else None
```

**语义 = 「显式字面路径为权威」**：字面量不存在即返回 `None`（**不回落 env / which**）→
`_spawn` 返回 `retryable=False` → 链式降级。`${ENV}` 占位与未指名**仍走原解析链**。

**复核方独立验证**（隔离副本 `git archive f8c87e1`，逐项实测）：

| 场景 | `_resolve_binary()` | 预期 | 判定 |
|---|---|---|---|
| `binary='/nonexistent/nope'`（事故触发态） | `None` | `None` | ✅ **不回落** |
| 同上 → `_base_command()` | `None` | `None`（不 spawn） | ✅ |
| `binary='${ZCODE_BIN}'`（**生产 yaml 写法**） | `/home/super/.zcode/server/bin/zcode` | 正常解析 | ✅ 生产不受影响 |
| `binary=None`（未指名） | `/home/super/.zcode/server/bin/zcode` | 正常解析 | ✅ 未指名路径不变 |

**真实 spawn 抑制验证**（隔离副本实测）：

```
ok= False retryable= False detail= 二进制不可用：yaml binary / ZCODE_BIN / which 均未命中
prompt-procs before=2 after=2 (expect equal)      ← 真 zcode 进程数零增长
```

**生产面零影响实证**：`orchestrator/v1/config/agents.yaml` 全部 7 角色 `binary:` 均为
`${ZCODE_BIN}` / `${ORCA_BIN}` 等 **ENV 占位形式**（`:19/:20/:21/:38/:39/:46/:52/:56` 等），
**无一处字面路径** → 短路分支在生产配置下**不会被触发**。

**姊妹适配器对照**：`adapters/zcode_app.py::_resolve_binary`（`:652-658`）对字面路径
**原样返回、不回落**（实测 `_resolve_binary() -> /nonexistent/nope`），**无同类缺陷**；
本次修复**仅针对 `zcode_oneshot`**，未扩大改动面（符合「不改无关配置」边界）。

---

## §三 回归对比（复核方独立重跑，两条干净 worktree）

| 指标 | 基线 `0f987d8` | 修复后 `f8c87e1` | 判定 |
|---|---|---|---|
| 全量 `pytest tests/` | **10 failed / 404 passed** | **8 failed / 407 passed** | ✅ **修好 2 个、零新增** |
| `tests/test_zcode_oneshot.py` | 2 红（`test_t5_binary_missing_permanent`、`test_t7_probe`） | **12 passed / 12** | ✅ 全绿 |
| `tests/test_zcode_adapters.py` | 6 红 | **6 红**（集合逐项相同） | ✅ 零新增 |
| `tests/test_adapters.py` | 1 红 | 1 红（相同） | ✅ 零新增 |

**失败集合逐项 diff**（`comm` 双向比对，基线 vs 修复后）：

- **本提交修好的**：`test_t5_binary_missing_permanent`、`test_t7_probe` ← 即两个**假绿/事故面**用例
- **本提交引入的**：**空集**（`comm -13` 无输出）→ **零新增红**

**8 个残留红的归属**（修复前后**完全一致** = 基线既有，非本次引入）：

- `test_zcode_adapters.py::TestZcodeApp::test_e5_deliver_accepted`
- `test_zcode_adapters.py::TestZcodeApp::test_e6_approval_signal`
- `test_zcode_adapters.py::TestZcodeApp::test_e6_session_not_found_permanent`
- `test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_max_is_bounded`
- `test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_waits_for_idle`
- `test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file`
- `test_adapters.py::TestLoader::test_real_config_file_loads`
- `test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads`

> 其中 `test_real_config_file_loads` / `test_a4_agents_yaml_chain_heads` 的失败原因是 **dev 链
> `zcode_oneshot` 未启用**（期望 `['zcode_oneshot','zcode_app','orca_cli','fs_queue']`），
> 而 dev 链恢复属**在办单 DS-DEV-356**（PM 派·已派发，裁定 1②「恢复」）的交付范围 —— **归属他单，本单不得越界**。

**新增回归用例**：`test_t5b_literal_binary_authoritative_no_env_fallback`（`test_zcode_oneshot.py:156`）
—— 覆盖「字面路径缺失 → `_resolve_binary()` 返 `None` → `deliver()` 不 ok 且 `retryable=False`」
**且「env 指向真实解释器仍零 spawn」**，正对事故面。

---

## §四 复现残留与清理（复核方实测）

| 项 | 实测 | 判定 |
|---|---|---|
| 修复后 worktree 的 `state/oneshot/` | **空**（0 文件） | ✅ **零真 spawn** |
| 主仓 `state/oneshot/DS-TEST-5__*` | 已清 | ✅ |
| 泄漏 `--prompt` 进程（真实，排除 grep 自匹配） | **0** | ✅ |

> ⚠️ **复核过程中亲历的复发陷阱（须记入运维口径）**：为验证「零新增红」，复核方在**未修复基线
> commit** 上跑了该测试套件 —— 该套件**在未修复代码上会再次拉起真 zcode 会话**，实测新起 2 个
> `--prompt` 进程（PID 59581 / 69966，12:06:20 起）。**已 kill 并清残留**。
> **结论：跑 `test_zcode_oneshot` 前必须确认 worktree 的 commit 已含 `f8c87e1`**；
> 在未修复基线上跑 = 主动制造事故。

---

## §五 遗留缺口（须 PM 处置，不属 QA 权限）

| # | 缺口 | 实测 | 归属 |
|---|---|---|---|
| **G-1** | ~~`f8c87e1` 未推 gitee~~ → **已闭合** | **12:19 首查**：`git ls-remote gitea refs/heads/master` = `538d5e8`（权威值，按 `纲领/05` §二「判推送成败只看 `git ls-remote gitea`」），`f8c87e1` 未推。**12:2x 复查已变更**：`ls-remote gitea` = **`aa1750c`**，`git merge-base --is-ancestor f8c87e1 gitea/master` = **YES**，`gitea/master..master` **空** → **已推，缺口自愈**（PM 会话并发所推） | **已闭合**（无需动作） |
| **G-2** | ~~台账无本事故回合~~ → **已闭合** | 首查 `grep -c "f8c87e1" 虚拟团队/05-台账.md` = **0**；**本回合已追加 `## 回合 QA-344`**（见台账文末） | **已闭合**（QA 已补） |
| **G-3** | **无索引任务行 / 无派单件** | `DS-TEST-5` 未立项；修复**无对应任务单号**，以 commit message 代替任务号 | **PM**（补立项或裁定按「事故修复不入库编号」处理） |
| **G-4** | **`zcode_app` 未加同类防护** | 实测 `zcode_app` 字面路径**原样返回不回落** → 当前**无缺陷**；但若日后有人照 `zcode_oneshot` 的**旧**写法改 `zcode_app`，会**引入同一类缺陷** | **PM**（知悉即可，无需动作） |
| **G-5** | 提交者身份 | `f8c87e1` author = `kevin`（用户账号），非 QA/开发会话署名 | **PM**（知悉即可） |

---

## §六 结论

> **独立复核结论：PASS_WITH_CAVEAT**（功能与测试面 **PASS**；遗留缺口 3 项待 PM 处置）

**—— 一、功能与测试 ——**

- 复跑命令/环境（可复现）：
  ```bash
  git worktree add --detach /tmp/v1 f8c87e1 && git worktree add --detach /tmp/v2 0f987d8
  (cd /tmp/v1/orchestrator/v1 && python -m pytest tests/ -q)   # → 8 failed / 407 passed
  (cd /tmp/v2/orchestrator/v1 && python -m pytest tests/ -q)   # → 10 failed / 404 passed
  ```
- 用例通过率：`test_zcode_oneshot` **12/12**（含新增 `test_t5b`）；全量 **407 passed / 8 failed**（8 红基线既有，逐项相同）
- **零新增红**：失败集合 `comm` 双向 diff → 引入集合为空集
- **修好 2 个**：两个假绿/事故面用例转绿
- **真 spawn 抑制**：字面缺失路径 → `_base_command()` 返 `None` → `retryable=False` 链式降级，实测真 zcode 进程零增长
- **生产面零影响**：`agents.yaml` 7 角色 `binary:` 全为 ENV 占位 → 短路分支生产不触发

**—— 二、红线与约束核对 ——**

| 红线/约束 | 结论 | 位置 |
|---|---|---|
| **R1**（造数/插值） | **不涉及**（不写库、不碰数据；本次改动仅解析层 8 行） | — |
| **R4**（指标双写） | **不涉及**（未改任何 `indicators/` 代码） | — |
| **R7**（同一文件内末尾更正注记优先） | **遵守** | 本报告结论以实测为准，未采信提交者自述 |
| **红线 C1–C8** | **不涉及**（非数据/非写库改动） | — |
| **禁 `git add .` / `-A`** | **遵守**（`f8c87e1` 仅 2 文件，22 行新增，无 `data/`） | `git show --stat f8c87e1` |
| **禁复制生产库** | **遵守**（本次改动零写库） | — |
| **§二 推送目标唯一为 gitea** | **✅ 已遵守**（首查未推，12:2x 复查 `ls-remote gitea` = `aa1750c`，`f8c87e1` 已为其祖先 → 已推；QA 全程未代推） | §五 G-1 |

**—— 三、功能缺陷（与红线触碰分列）——**

**无新增功能缺陷**。修复本身经复核方独立验证正确（§二/§三/§四）。
唯一需登记的**运维缺陷**（非代码缺陷）：**在未修复基线 commit 上跑 `test_zcode_oneshot` 会再次拉起真 zcode 会话**
（复核方亲历，PID 59581/69966）→ 已清零；**须写入测试运行前置条件**。

**—— 四、数据抽查 / 指标抽查 / 口径抽查 ——**

- 数据抽查：**不适用**（本次零写库、无 `data/` 改动；`git show --stat` 证实仅 2 个 `.py`）
- 指标抽查：**不适用**（未改 `indicators/`）
- 口径校验抽查：**不适用**（无落库改动）

**—— 五、结论 ——**

**放行**（PASS_WITH_CAVEAT）。功能与测试面全部通过且**零新增红**，事故面（真 spawn）已实证根除。
**遗留**：G-1（未推 gitee）与 G-2（台账无回合）**均已闭合**（前者由 PM 会话并发推上，后者本回合已补）；
仅余 **G-3（修复未立项、无派单件与索引任务行）** 待 PM 裁定（补立项，或裁定「事故修复不入库编号」）。

> **注**：本报告为**缺陷复核**，非派单流程的 R11 复核单（`DS-TEST-5` 从未立项，见 §零），
> 因此**不产生索引任务行状态迁移**；QA 不判 gate（守门人）、不判可用性（PM）。
> **QA PASS ≠ PM 粗评 ≠ 入库签字 ≠ 已入库。**

---

## §七 本回合未做/未实测事项（如实登记）

1. **未实测**：`f8c87e1` **推送动作本身** —— 推送属 PM 动作，本次**未代推**；仅**复验**其远端可达
   （12:2x `git ls-remote gitea refs/heads/master` = `aa1750c`，`git merge-base --is-ancestor f8c87e1 gitea/master` = **YES**）。
2. **未实测**：**未修复基线**上 `test_zcode_oneshot` 的**全部**失败明细（复核方在基线上只跑了全量套件，
   其 2 个红已归因至 `t5`/`t7`；`state/oneshot/` 残留已按 §四 清零）。
3. **未实测**：`zcode_app` 在**生产配置**下的字面路径行为（当前 yaml 无字面路径，故生产不可触发 —— 由配置面实证，非运行时实测）。
4. **未改动**：本次复核**未改任何代码、未写库、未推远端**（QA 硬规矩「不改代码」；报告与台账回合由 QA 产出，提交归 PM/守门人）。
5. **台账追加漂移自检**：本回合台账追加仅引用 `DS-DEV-356` 一个单号；全量 995 个单号逐个比对追加前后的台账级 →
   **被本回合改变的台账级 = 0**（零 drift 风险）。

---

*测试/质量 · QA-344 · 2026-12-23*
