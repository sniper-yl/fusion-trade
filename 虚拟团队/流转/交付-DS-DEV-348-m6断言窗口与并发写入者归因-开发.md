# 交付：DS-DEV-348 · m6 演练失败可命名 + 并发写入者归因（不豁免门）· 开发

> **产出会话**：开发（本会话）　**线别**：系统线　**索引**：#675（DS-DEV-348，已派发）
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-348-m6断言窗口与并发写入者归因-开发.md`（台账 PM-1491；**§七 补记 PM-1493** 扩充 B8）
> **基线 commit**：`83511e0`（patch 生成时主仓 HEAD；结案签批前由 PM 重算）
> **R11**：必派，预取 **DS-QA-327**（dev 不代判、不代签）
> **台账回合**：DEV-098（顺延 DEV-097；索引行与流水由 PM 维护）
> **上游**：DS-QA-325 §三 接受条件 2（PM-1491 结案派生）

---

## §零 影响面声明

| 项 | 内容 |
|---|---|
| 修改 | `orchestrator/v1/drill/m6_e2e_drill.py`（**仅** E4 失败证据追加全量指纹，+6/−1；**不改判定语义、不改 `_external_hb`、不加第三态**） |
| 修改 | `orchestrator/v1/tests/test_m6_e2e_drill.py`（+120/−2；断言窗口 + 归因重跑 harness + 2 个 B1 用例） |
| 新增 | `orchestrator/v1/tests/test_m6_348.py`（207 行 / 6 例；B2 沙箱注入 + B3 harness 语义） |
| 未动 | `_external_hb` 四类归类（diff 零命中）、13 门二态、`--repeat 1/2` 唯一 FAIL=E8、`--repeat 3` rc=0 13/13、`orchestrator.py`、`three_read.py`、纲领/索引/台账正文、`data/**` |

---

## §一 三必答之一：改了什么

### 1. B1 失败可命名（`test_m6_e2e_drill.py`）

- 新增模块级 `gate_window(out, tail=4000)`：从 `----- 验收门 -----` 起截到输出尾（含 13 门结论 + 结论行），缺失时退回尾部 `tail` 字节。**不塞完整 stdout**（报告体积可控）。
- 新增 `failed_gates(out)`：门表行正则 `^\s{2}((?:E|R)\d+)\s+\S.*?\s{2,}(PASS|FAIL)\s*(.*)$`，返回 FAIL 门号（`E4`/`E7`…）。
- 原 `test_explode_keep_diagnostic_no_keyerror:85` 与 `test_diagnostic_missing_fields_tolerated:105` 的断言消息 `out[-800:]` → `self._gate_window(out)`（两处）。
- 新增 2 个 B1 用例：
  - `test_b1_non_e4_failure_message_names_gate`：monkeypatch `check_e7` → FAIL + 标记取证文本；断言 `len(out) > 800`（覆盖截断风险）、`rc==1`、窗口含 `E7 回归` 与该行取证。
  - `test_b1_e4_failure_message_keeps_gate_name`：monkeypatch `check_e4` → 真实签名（`虚拟团队/05-台账.md`）；断言窗口含 `E4` 与外部写入者路径。

### 2. B3 归因与重跑（`test_m6_e2e_drill.py` + `m6_e2e_drill.py` 只读诊断）

- `run_with_attribution(run_once, max_retry=3)`：
  - 仅当 FAIL 门恰为 `["E4"]` 才重跑；非 E4 失败立即返回（**不掩盖真缺陷**）；
  - 任一次重跑 `rc=0` → 追加可判定标记 `[harness][DS-DEV-348 B3] 环境无效-外部写入者命中: <全量路径>，第 N 次重跑通过`（**非静默 PASS**）；
  - 3 次用尽仍 FAIL → 返回 FAIL 并附 `外部写入者指纹: <全量路径>`（**非静默 skip**）。
- `_run` 改为 `run_with_attribution(lambda: self._run_once(...))`；`_run_once` 保留原进程内跑法。
- drill `check_e4` 失败证据**追加**（不改判定）：`｜全量指纹(DS-DEV-348 只读诊断，不参与判定)：changed={changed} hash_changed={hash_changed}`——原前 8 条截断保留，全量清单供 harness 解析指纹。

### 3. B2 不豁免门（`test_m6_348.py`）

- `SandboxLeakTest`（`/tmp` 沙箱副本 + `git init`，`monkeypatch drill.REPO_ROOT`，**禁改生产代码**）：
  - T0 对照：干净沙箱 → `rc=0`、`failed_gates=[]`（harness 不误报）；
  - T1：注入「drill 自身写 `虚拟团队/流转/m6_348_drill_leak.md`」+ 并发写 `虚拟团队/流转/<随机>.md` 与 `05-台账.md` → `rc=1`、`failed_gates==["E4"]`、证据点名泄漏路径、指纹非空（**外部写入者不得成为豁免理由**）；
  - T2 对照：仅并发写入者（无泄漏）→ E4 同样 FAIL（**白名单零放宽**）。
- `AttributionHarnessTest`：T3 三例——持续写入者用尽 3 次仍 FAIL 且打印指纹；瞬时写入者标记「第 2 次重跑通过」；非 E4 失败不重跑。

---

## §二 三必答之二：怎么验的（B1–B8）

| 判据 | 实测 |
|---|---|
| B1 失败可命名 | 聚焦 10 例全绿（含 2 个 B1 用例）。**决定性实测**（沙箱 `--repeat 3` + `check_e7` 注入 FAIL）：stdout 共 4073B，门表起于 2175B；`out[-800:]` **不含** `E7 回归`/取证标记（复现原症状），`gate_window` **含**两者 |
| B2 真泄漏仍拦截 | T1 注入泄漏+并发写 → E4 FAIL 且点名 `m6_348_drill_leak.md`；T2 仅并发写 → E4 FAIL；T0 干净沙箱 rc=0 |
| B3 归因与重试 | T3 三例语义全绿；真实 root ≥10 轮跨 ≥3 tick（10:50/10:55/11:00 三段）：9 轮给出 `环境无效-外部写入者命中: <全量路径>，第 2/3 次重跑通过`，1 轮（无写入者）干净无标记；全部 rc=0、`failed_gates=[]`、`probes_removed` 与写入数一致、结案残留 0（`data/dsdev348/b3_obs.txt`） |
| B4 零回归 | 干净环境全量 pytest ≥10 轮跨 ≥3 tick（11:02/11:10/11:18 三段）：10/10 轮 `388 passed, 89 subtests`、rc=0、`failed=[]`（`data/dsdev348/b4_obs.txt`） |
| B5 语义边界 | 13 门二态；`_external_hb` diff 零命中；`--repeat 1/2` 唯一 FAIL=E8、`--repeat 3` rc=0 13/13 |
| B6 patch 双向 | 干净 HEAD 正向 `git apply --check` rc=0；工作区反向 `apply -R --check` rc=0；patch MD5 见 §四 |
| B7 残留 | `/tmp/m6drill_*` 407→0、`/tmp/dsdev326-test-*` 937→0、`/tmp/m6348_*` 11→0；仓内无 drill 目录；`虚拟团队/流转/zz_m6348_probe_*` 残留 0；`git diff --cached` 恒 0 文件 |
| B8 时序 | **D-1 自报**：10:31–10:33 改动撞 QA-328 取证窗（见 §六），已回退、QA-328 报告 10:49 落盘后重放 |

---

## §三 三必答之三：没做到 / 需 PM 裁决

1. **D-1 自报（B8 撞窗）**：见 §六。QA-328 报告已独立登记该事件（r3 一次 E4 FAIL，D-1）；**PM-1494 已落地处置**（§七 补记 + 提醒：QA-327 复评取证窗内不得留真实工作区在途文件、探针禁落 `流转/`）。本单交付时工作区含 3 文件在途改动（patch 已交付）；**建议 QA-327 以 `/tmp` 沙箱 + patch 取证**，避免真实工作区在途文件撞窗。
2. **B3/B4 证据轮次**：真实 root 连跑会短暂写 `虚拟团队/流转/zz_m6348_probe_*.md`（每轮结束即删，`b3_obs.txt` 记录 `probes_removed`）。本单 B3 证据跑（10:50–11:01）在 PM-1494 提醒（10:5x）之后仍有探针落 `流转/`；因 QA-327 尚未派发，未与其取证窗重叠。**后续复评窗内不再落探针**；若 QA-327 与本单证据跑同窗，建议按 D-3 方法比对 mtime 归因，不采信为缺陷。
3. **`e4_fingerprint` 依赖诊断标记**：harness 解析 `全量指纹(DS-DEV-348` 标记；若后续有人改 E4 证据文案，需同步 `_GATE_ROW`/`e4_fingerprint`（已在 docstring 注明）。
4. **模块 docstring 仍带 DS-DEV-326 抬头**：为不使 B4 证据与交付文件不一致，本单未在证据跑后改动任何代码/注释；348 的说明以本节与行内注释为准。
5. **无其他偏离**：未改索引状态、未判 gate、未代签 R11、未 `git add/commit`。

---

## §四 终稿实测 MD5

| 文件 | MD5 |
|---|---|
| `orchestrator/v1/drill/m6_e2e_drill.py` | `69aa013733f172d61524f7cd5919cad1` |
| `orchestrator/v1/tests/test_m6_e2e_drill.py` | `bb53cecb0ea70450ee4278f9d9e9c9da` |
| `orchestrator/v1/tests/test_m6_348.py` | `e917eb95c757ab907a7bc8e847352d68` |
| `patch-DS-DEV-348-...patch` | `c1f39a1999ef77f50f6093e42c409101`（401 行） |

---

## §五 交付清单

- 交付件：`虚拟团队/流转/交付-DS-DEV-348-m6断言窗口与并发写入者归因-开发.md`（本件）
- patch：`虚拟团队/流转/patch-DS-DEV-348-m6断言窗口与并发写入者归因-开发.patch`（401 行）
- DONE：`orchestrator/v1/sessions/dev/DONE_DS-DEV-348.md`
- 证据：`data/dsdev348/b3_obs.txt` / `b4_obs.txt`（data/ 不入库）

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未代签 R11（DS-QA-327 待派）；未判 gate。代码入库待粗评成立 + R11 PASS 后由 PM 执行。

---

## §六 D-1 自报（B8 撞窗，PM-1493 §七 约束）

- 事实：PM-1493 于 10:29 追加 §七（写动作待 QA-328 报告落盘）；本会话 10:31–10:33 改了 `test_m6_e2e_drill.py` / `m6_e2e_drill.py`，10:34 起跑真实 root 全量 → 与 QA-328 取证窗重叠。
- 后果（QA-328 报告 D-1 独立登记）：r3 一次 E4 FAIL，`changed`/`hash_changed` 命中 348 探针与交付 patch；双 CLEAN（HEAD 干净 + 工作区干净）后重跑恢复。
- 处置：10:36 停后台全量、工作副本存 `/tmp/m6348_hold/`、两文件 `git checkout` 回 HEAD、移除新增测试与 `流转/` patch；10:49 QA-328 报告落盘后重放 patch（MD5 与 §四 一致）。
- 结论：本单**不主张**该窗口内的任何 QA-328 证据有效；以 QA-328 报告与双 CLEAN 后重跑为准。

---

*开发（本会话） · 2026-12-21 · DEV-098 · DS-DEV-348 交付 · 转 PM 受理 + DS-QA-327 独立复核（R11）*
