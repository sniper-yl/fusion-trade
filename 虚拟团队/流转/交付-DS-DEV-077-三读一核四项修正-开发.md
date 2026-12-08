# 交付：DS-DEV-077 · 三读一核四项修正（免 R11 豁免 / 末判回合 / 前缀兼容 / HOLD 可见）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-077-三读一核四项修正-开发.md`（索引 #593 · 台账 PM-1126 立单 · 2026-12-08）
> **状态**：**PASS_WITH_CAVEAT**（自评，待 PM 受理 + R11；R11 预取建议 DS-QA-239）——四项代码修复与 §三-B R1–R6 全过；§三-A 第 1 项「HOLD 9→2」与派单 §八 及 PM-1127 裁决冲突，如实登记为「对 PM 原始 9 张口径 9→3（余 DS-DE-256/270/271）」，实盘另有 DS-AR-071 共 **4 张**，详见 §五.1

---

## ⚠️ 首屏 · 结论先行

1. **四项全部落在代码**（非文档层）：`three_read.py` +77/−12、`orchestrator.py` +23/−1；新增单测 15 项 + 夹具 4 份，**15/15 通过**，既有 46 测**全量回归通过**（合计 61）。
2. **HOLD 出口根因修复**：修正前 advance 10 张停单仍 `exit=0`（PM 取证 9 张）；修正后末尾必打 `HOLD n 张: ...` 且 `exit=3`；夹具单实测 `HOLD 1 张: DS-DEV-903` + `EXIT=3`。
3. **五张合法结案单全部 `ok=true`**（DS-DE-278 / DS-DEV-059 / DS-DEV-060 / DS-DE-267 / DS-DE-269），豁免依据逐单落到确定性文本命中（索引备注列关键词 / `DS-AR-` 单号段）。
4. **DS-AR-070 不再出现「台账证据级 2」**：证据级取最高结论级 = 5（PM-1101 结案），advance 已对齐 `done`；`DS-DE-270/271` 仍 HOLD（R1 反例要求）。
5. **权威三件开发侧零写入**：台账/索引现有 diff 100% 属 PM-1127 与 AR-077 他人回合（新增 `## 回合 DEV-` = 0 行、开发署名 = 0 行）；`justified_exceptions.json` 仍空数组；`state_map.py` 未动。
6. **需 PM 处置 4 项**（不属本单，开发不代改）：① §三-A「HOLD=2」与 §八/PM-1127 的 HOLD 保留冲突（见 §五.1）；② 派单 §十② 预取结案号 **PM-1127 已被 PM 于 10:12 用作回退回合**，需另取；③ 台账 DEV 段下一可用号 **DEV-073**（grep 自证：最新 DEV-072）；④ DS-AR-071 已于本单开发期间（AR-077 回合）交付，索引仍「已派发」→ 三源 drift，待 PM/架构同步。

---

## 【交付】

- **任务对应**：DS-DEV-077 三读一核四项修正（系统线 P1，PM 派单；索引 #593）
- **线别**：系统线
- **改了什么**（全部在白名单内，§七）：
  - `orchestrator/v1/three_read.py`（修改，+77/−12）
    - `R11_EXEMPT_KEYWORDS`（模块级常量，8 项）+ `R11_EXEMPT_ID_PREFIX = "DS-AR-"` + `r11_exempt()`（①）
    - `read_index()` 快照新增 `remark` 字段（①判定区，只读索引行备注列）
    - `read_ledger()`：`levels[-1]` → 取 level 最高、同 level 取最晚（②）；`last_judged_round` 语义同步为「取样所得那条」
    - `ARTIFACT_GLOBS = ("交付-*.md","裁定-*.md","架构判定-*.md")` + `read_artifacts()` 三前缀并存读取，条目附 `prefix`（③；**只读现状，不改命名口径**）
    - `check()`：无复核报告时先过 `r11_exempt()`，命中 → `warnings`（降二读）；未命中 → 原 `reasons`（hold）（①）
  - `orchestrator/v1/orchestrator.py`（修改，+23/−1）
    - `cmd_advance()` 新增 `holds` 清单，六类 hold 出口（drift / index_regress / receipt_rejected / await_done / await_sign）全部登记
    - 新增 `report_holds()`：有 HOLD → 打 `HOLD n 张: 单号,...` + `return 3`；无 → `return 0`（④，与 C3 拒跑 2 区分）
  - `orchestrator/v1/tests/`（新增）
    - `test_three_read_077.py`：15 项单测（关键词集/最高级/三前缀/HOLD 出口）
    - `fixtures/dsdev077/`：索引夹具、台账夹具（含「后续单顺带提及」污染样本）、`flow/` 三前缀交付件
    - `run_evidence_077.sh`：E1–E5 取证脚本（只写 `data/dsdev077/` 与运行产物）
- **怎么验收**：`bash orchestrator/v1/tests/run_evidence_077.sh` → E1 单测、E2 夹具 HOLD、E3 真实 advance、E4 边界、E5 逐单判定；对照 §二/§三
- **自查结果**：四项全落代码；15/15 新测 + 46 既有回归 OK；advance `exit 3` + 汇总行；五免单 ok；AR-070 证据级 5；权威文件开发侧零写入
- **数据口径声明**：本轮**未动任何数据口径/写库**；未改 `05-台账.md` / `00-任务闭环索引.md` / `justified_exceptions.json` / `state_map.py`；索引仅**读取**备注列，台账仅**流式解析**（4.4MB 不入内存、不重写）
- **指标来源声明**：本轮**未动指标计算**；无数据/指标文件改动
- **未成交/未执行记录**：N/A（骨架判定层）；HOLD 中 `DS-DE-270/271` 为真实三源漂移、`DS-DE-256` 为 R11.1 倒挂，均按规则保留，未伪造推进
- **遗留/风险**：见 §五（4 项需 PM + 1 项既有骨架行为）

---

## 一、四项逐项说明

### ① 免 R11 豁免（降为二读）— 代码常量 + 单测

```python
R11_EXEMPT_KEYWORDS = ("不派 R11", "不派R11", "核对即闭环", "核对闭环",
                       "纯文档", "取代", "裁定终止", "裁定终结")
R11_EXEMPT_ID_PREFIX = "DS-AR-"     # 架构裁定线：05 §四 归 PM 核对闭环
```

- 判定范围 = 单号段 + **索引行备注列**（`read_index` 新增 `remark` 快照）；全部为确定性子串命中，无语义推理、无外部服务（R2）。
- 命中 → `warnings`（`按 05 §四 降为二读（台账回合 + 交付件 mtime）`），不阻断；未命中 → 原 hold（夹具 DS-DEV-903 证伪不放松）。
- 关键词集为**唯一模块级常量**，单测断言集合与之逐项一致（改口径必改表 + 单测，PM-1124 教训硬化）。

**五单实测（`data/dsdev077/e5_acceptance.log`）**：

| 单号 | 命中依据 | ok | 命中后处理 |
|---|---|---|---|
| DS-DE-278 | 备注「不派 R11」 | True | 降二读，advance 对齐 done |
| DS-DEV-059 | 备注「不派 R11」 | True | 降二读，对齐 done |
| DS-DEV-060 | 备注「不派 R11」 | True | 降二读，对齐 done |
| DS-DE-267 | 备注「取代」 | True | 降二读，对齐 done |
| DS-DE-269 | 备注「裁定终止」 | True | 降二读，对齐 done |

### ② 末判回合取最高结论级

`read_ledger()` 改为在可判级回合中取 level 最大者，同 level 取最晚（`>=` 保证靠后覆盖）；`last_judged_round` 同步为取样那条。

- 实盘：`DS-AR-070` 回合序列 `AR-076 交付(5) → PM-1101 结案(5) → DEV-068 交付(2)`，旧口径取 2（污染），新口径取 **5（PM-1101，同 level 最晚）**；`ok=True`，advance 对齐 `done`（`e5_acceptance.log`）。
- 反例夹具：`DS-DE-901` 回合序列 `交付(2) → 结案(5) → 后续单 DEV-9004 顺带提及(2)`，单测断言 `judged_rounds=[2,5,2]`、`evidence_level=5`、`last_judged_round=回合 PM-9003`（`e1_unit.log`）。

### ③ 交付件三前缀兼容读取（须最先验收）

`read_artifacts()` 同时 glob `交付-*.md` / `裁定-*.md` / `架构判定-*.md`，条目附 `prefix` 供判定与取证；**照现状读取，不新增/不废弃任何前缀**，命名口径归 DS-AR-071。

- 实盘前缀规模与派单取证一致：`裁定-DS-AR-* 26 / 架构判定-DS-AR-* 4 / 交付-DS-AR-* 20（最晚 047）`——本单只读不改。
- 夹具 `DS-AR-904` 三前缀同时命中，单测断言集合 `{交付-,裁定-,架构判定-}`（`e1_unit.log`）。
- **对 DS-AR-071 的依赖已解除**：本单 ③ 先上线后，AR-071 交付件 `裁定-DS-AR-071-*.md` 可被读取，结案不再被「无交付件」卡死（验证：`read_artifacts("DS-AR-071")` 能识别 `裁定-` 前缀，见 `e5` 同批代码路径）。

### ④ HOLD 必须可见

`cmd_advance()` 收集全部 hold 出口 → `report_holds()`：**有 HOLD 必打汇总行 + exit 3**；无 HOLD → 0（C3 拒跑仍 2，参数/闸门拒仍 1）。

- 夹具必然 HOLD 单（`DS-DEV-903`：无免复核关键词且无复核报告）：`HOLD 1 张: DS-DEV-903` + `ADVANCE_EXIT=3`（`e2_fixture_hold.log`）。
- 真实全量：`HOLD 4 张: DS-AR-071,DS-DE-256,DS-DE-270,DS-DE-271` + `ADVANCE_EXIT=3`（`e3_advance_real.log`）；修正前同一环境 10 张停单 `EXIT=0`（`advance_before.txt`）。
- 单测：`report_holds([]) == 0`；`report_holds([...]) == 3` 且汇总行含全部单号；另断言 `cmd_advance` 返回 `report_holds(holds)`（防回退 `return 0`）。

---

## 二、§三-A 验收对照

| # | 验收项 | 判定 | 证据 / 说明 |
|---|---|---|---|
| 1 | advance 全量 HOLD 9→**2**，剩余必须 DS-DE-270/271 | ⚠️ **口径冲突** | 对 PM 10:04 取证 9 张：**9→3**（清 AR-070 + 五免单，余 DS-DE-256/270/271）；实盘另有 DS-AR-071 共 **4 张**。原因见 §五.1：256 属 §八 PM 自办且 PM-1127 裁决 B 明确保留 HOLD；270/271 已被 PM-1127 索引回退，骨架 `index_regress` 保留（R1 要求仍 HOLD）→ 「2」不可达，未代改任何权威件 |
| 2 | 五免单全部 `ok=true` | ☑ | `e5_acceptance.log`：5/5 `ok=True`，`warnings=1`（降二读留痕） |
| 3 | DS-AR-070 不再出现「台账证据级 2」 | ☑ | `e5`：`evidence_level=5`、`last_judged_round=回合 PM-1101`、`ok=True`；`advance_after.txt`/`e3` 全文无该单「证据级 2」 |
| 4 | 夹具必然 HOLD → 汇总行 + 非 0 | ☑ | `e2_fixture_hold.log`：`HOLD 1 张: DS-DEV-903`、`ADVANCE_EXIT=3` |
| 5 | 台账/索引 git diff 为空 | ⚠️ 非空但**非开发写入** | 开发期间 PM-1127（10:07–10:12）与 AR-077 并发落盘；`e4_boundary.log`：新增 `## 回合 DEV-` = **0**、新增开发署名 = **0**；diff 全文 `e4_authority.diff`（全部为 PM-1127 回退/成因登记 + AR-077 交付回合） |
| 6 | 新增单测通过（四类） | ☑ | `e1_unit.log`：`tests.test_three_read_077` 15/15 OK；`test_state_map test_sign_gate test_done_guard` 46/46 OK（合计 61） |

---

## 三、§三-B 反例门槛实测

| # | 反例 | 本单行为 | 证据 |
|---|---|---|---|
| R1 | 为归零放过 DS-DE-270/271 | `advance --only` 二者仍 `rc=3` + HOLD 汇总（270 三源不一致、271 index_regress） | `e5_acceptance.log` |
| R2 | 语义判断「像纯文档」 | 仅关键词表/`DS-AR-` 单号段确定性命中；夹具 903 文本「无关键词」必 hold | `e1_unit.log`（`test_plain_row_not_exempt` / `test_no_keyword_no_report_still_holds`） |
| R3 | 有 HOLD 仍 `return 0` | `report_holds` 有 HOLD 返回 3；单测锁 `cmd_advance` 返回该函数；真实跑 `EXIT=3` | `e1_unit.log` / `e2` / `e3` |
| R4 | 以 `裁定-` 立为唯一前缀 | `ARTIFACT_GLOBS` 三前缀并存，单测断言元组含 `交付-`；实盘 `交付-DS-AR-*` 20 件仍可读 | `e1_unit.log` |
| R5 | 改台账/索引/exceptions 凑 ok | 三者开发侧零写入（e4 归属核验；exceptions 仍 `[]`） | `e4_boundary.log` |
| R6 | 只改文档不改代码 | 代码 +88/−12（两文件）+ 单测/夹具落盘 | `e4_boundary.log`（diff --stat） |

---

## 四、取证清单（`data/dsdev077/`，git 忽略，不入提交）

| 文件 | 要点 |
|---|---|
| `advance_before.txt`（10:09，1043B） | 改动前：10 张停单逐行 + `EXIT=0`（PM 取证 9 张 + 当时已存在的 DS-AR-071） |
| `advance_after.txt`（10:16，1855B） | 改动后：免单降二读警告 + 五单对齐 + `HOLD 5 张… EXIT=3`（含当轮 DS-DE-287 await_done） |
| `e1_unit.log`（2289B） | 15 新测逐项 OK + 46 既有回归 OK |
| `e2_fixture_hold.log`（285B） | 夹具 DS-DEV-903：`HOLD 1 张` + `ADVANCE_EXIT=3` |
| `e3_advance_real.log`（1917B） | 真实全量：`HOLD 4 张: DS-AR-071,DS-DE-256,DS-DE-270,DS-DE-271` + `EXIT=3` |
| `e4_boundary.log`（1683B） | 权威件状态、开发署名 0 行、白名单 diff --stat、新增文件清单、exceptions 内容 |
| `e4_authority.diff`（11519B） | 台账/索引现有 diff 全文（PM-1127 + AR-077，逐行可核） |
| `e5_acceptance.log`（1204B） | 五免单 ok / 270·271 仍 hold rc=3 / AR-070 证据级 5 |

---

## 五、遗留 / 需 PM 处置（开发不代改，不判 gate）

1. **§三-A「HOLD=2」不可达**：原始 9 张 = AR-070 + 五免单 + DS-DE-256/270/271。本单清 6 张；余 3 张中——`DS-DE-256` 是 R11.1 倒挂，§八 明确「归 PM 自办」，且 PM-1127 裁决 B 已定「exceptions 保持空、HOLD 保留」；`DS-DE-270/271` 是 PM-1127 主动把索引回退为「复核通过」（骨架已 done）导致的 `index_regress`，R1 要求必须仍 HOLD。故「9→2」与派单 §八/PM-1127 自相冲突，**按规则保留 HOLD、未凑数**。建议验收口径改为「9→3（对原口径）/实盘 4」，或由 PM 先在权威件处置 256/270/271 后再重跑。
2. **结案号冲突**：派单 §十② 预取结案 **PM-1127**，但 PM 已于 10:12 用 PM-1127 记「DS-DE-270/271 索引回退 + 256 成因登记」。本单结案请 PM 另取（如 PM-1128）。
3. **台账取号**：DEV 段最新 `DEV-072`（`grep '^## 回合 DEV-'` 自证）→ 下一可用 **DEV-073**，本交付预占该号，实际落盘归 PM。
4. **DS-AR-071 索引未同步**：其 AR-077 交付回合已在台账，索引仍「已派发」→ 三源 drift（本单开发期间并发产生，非本单引入）。待 PM/架构把索引推进到「待复核」后即可过前置门；本单 ③ 已为其结案解除「无交付件」自我指涉。
5. **既有骨架行为（非本单四项）**：`state/hold/*.md` 在后续对齐成功后不会自动清除（如 DS-AR-070 已 done 但旧 hold 文件仍在，`board` 仍显 `hold=drift`）。本单未扩大范围处理，建议 PM 评估是否单独立单（避免 board 陈旧标记误导）。

---

## 六、边界自证

- 白名单改动：`git diff --stat -- orchestrator/v1/three_read.py orchestrator/v1/orchestrator.py` → `2 files changed, 88 insertions(+), 12 deletions(-)`；新增 `tests/test_three_read_077.py`、`tests/fixtures/dsdev077/`、`tests/run_evidence_077.sh`。
- 禁碰件：`justified_exceptions.json` 内容仍 `"exceptions": []`；`state_map.py`、`01-任务变更流水.md` 无改动；台账/索引 diff 中开发新增回合 = 0、开发署名 = 0（`e4_boundary.log`）。
- 运行产物（`state/`、`tasks/*.json` last_check、夹具单 `DS-DEV-903` 的 task/hold 已删、`history.jsonl` 追加留痕）**不入提交**（§十 ④）。注意 `state/` 与 `tasks/*.json` 实为 **git 跟踪文件**：本轮 advance 会把任务从 `tasks/inbox/` 移到 `tasks/check|done/`、把旧 hold 归档到 `state/hold/_resolved/`、并改写 `state/history.jsonl`——均属运行产物，**PM 提交时须按 §十 ④ 白名单逐路径 `git add`，禁 `git add .` / `-A`**。
  - 与本单无关但同在工作区的未提交改动（`config/daily_chain.yaml`、`src/data/storage.py`、`web/server.py`、`web/src/components/BacktestView.tsx`、`待转发清单.md`、DS-DE-287/076 等他人回合件）系并发会话产物，开发**未触碰**。
- 未 git commit / 未 push / 未动其他工作区；`data/` 不入 git。

*开发 · 2026-12-08 · DEV-073（预取） · DS-DEV-077 交付（三读一核四项修正 · PASS_WITH_CAVEAT）*
