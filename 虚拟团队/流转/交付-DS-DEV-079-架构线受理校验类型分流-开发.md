# 交付：DS-DEV-079 · 架构线交付件受理/校验类型分流（DS-AR-071 裁定 Path A 执行层）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-079-架构线受理校验类型分流-开发.md`（索引 #595 · 台账 PM-1132 立单 · 2026-12-08）
> **状态**：**粗评 FAIL 打回后已修复重交**（2026-12-08 14:0x），待 PM 重新受理 + R11（R11 预取 DS-QA-241）
> **线别**：系统线（P1，承接 DS-AR-071 裁定 §二 Path A）
> **授权范围**：`orchestrator/v1/orchestrator.py`（受理 glob）+ `orchestrator/v1/sign_gate.py`（类型分流）+ `orchestrator/v1/tests/`（新增单测）；**未改** three_read.py / state_map.py / justified_exceptions.json / 台账 / 索引 / 历史件

---

## ⚠ 粗评 FAIL 修复记录（2026-12-08 · 本文件 §六）

PM 粗评（`粗评-DS-DEV-079-架构线受理校验类型分流-PM.md`）判 **FAIL**，缺陷成立，已修：

- **缺陷**：`cmd_sign` 里 `line = task.get("line") or sm.line_section(tid)` 取的是**线别**（任务卡 `line` 恒为 `DS`/`SL`，`line_section` 也只产 `DS`/`SL`），而 `accept_prefixes`/`validate_deliverable` 判的是 `line == "AR"`——那是**角色段**（只有 `sm.role_segment(tid)` 产 `DE`/`DEV`/`QA`/`AR`）。两者永不相等 → **AR 段裁定件受理在生产路径是死代码**。
- **实证（PM 侧 + 本会话复现）**：`sign --id DS-AR-071 --step accept` → 「流转区无 交付-\*DS-AR-071\*.md → 打回 dev」，而 `裁定-DS-AR-071-*.md` 就在流转区，`validate_deliverable(t, role="AR")=(True,[])`。
- **原 14 测为何全绿**：`_run_accept` 硬编码传 `line="AR"` 喂纯函数——测了函数、没测接线。这是本单的方法论漏洞，已按 PM 要求补真入口 e2e。
- **修法**：三处判据统一改用 `sm.role_segment(tid)`；形参 `line=` 更名 `role=`（并在 docstring 写明「不是线别」防回归）。
- **新增回归锁**：`test_ar_ruling_accept_passes_on_real_line_ds`——走**真实 `cmd_sign` 入口**，任务卡 `line="DS"`（真线别）、交付件 `裁定-DS-AR-071-x.md`，accept 必须通过。**该测在缺陷还原版上必翻红**（实测 `Ran 4 … FAILED (failures=2)`，报错文案与 PM 实证逐字一致），见 `data/dsdev079/negative_selfproof.log`。
- **修复后实测**：真入口 e2e `sign --id DS-AR-071 --who pm --step accept` → `✅ 受理检查通过 … EXIT=0`（`data/dsdev079/j4_e2e_fix.log`，/tmp 沙箱副本 + 真流转区，实盘 DS-AR-071 卡未被改动）。
- **回归**：079 单测 15 测 OK + 既有 80 测 OK（/tmp 沙箱内跑，遵守「不在仓库内跑 v1 单测」约定）。

---

## 首屏 · 结论先行

1. **受理层**：AR **角色段**任务的交付件 glob 改为按前缀白名单逐个 `glob`——`{裁定-, 架构判定-, 交付-}`；其他角色段仍只认 `交付-*`；**全文件无 `*.md` 全匹配**（R1 反例被钉死）。
2. **校验层**：`validate_deliverable` 按首行类型分流——`# 裁定` / `# 架构判定` **仅 AR 角色段**只验首行、不校验三必答；`# 交付` 照旧校验三必答；非 AR 段误用裁定件首行 → 拒（R3）。
3. **接线正确性（本轮修复）**：受理判据取 `sm.role_segment(tid)`（角色段），**不是**线别 `line`（DS/SL）；并有走真实 `cmd_sign` 入口、缺陷还原必翻红的 e2e 回归锁。
4. **J1 达标**：`three_read.py DS-AR-070 586` → `reasons=[]`，命名类 reason 命中 **0**。
5. **J2 达标**：`read_artifacts('DS-AR-071')` → `deliverables=['裁定-DS-AR-071-…-架构.md']`，三前缀读取不回归。
6. **J4 达标（真入口 e2e）**：DS-AR-071 真实裁定件走 `sign --who pm --step accept` → `EXIT=0 受理检查通过`；DE 交付缺三必答 → `EXIT=1 打回 dev`；AR 只有 `派单-`/`粗评-` → `EXIT=1 交付件缺失`。
7. **J5 达标**：`git diff --name-status -- 虚拟团队/流转/` 无 `R`/`D` 行；`--summary` 无 rename/delete。
8. **不回归**：079 单测 15 + 既有 80（18 sign_gate / 16 state_map / 12 done_guard / 3 隔离护栏 / 15 077 / 16 078）全绿，共 **95 测 OK**。

---

## 【交付】

- **任务对应**：DS-DEV-079 架构线交付件受理/校验类型分流（P1，索引 #595）
- **改了什么**（079 增量；粗评修复的逐行 diff 见 `data/dsdev079/079_fix.diff`）：
  - `orchestrator/v1/orchestrator.py`
    - 新增 `accept_prefixes(role)`：`role=="AR"`（**角色段**）→ `("裁定-","架构判定-","交付-")`，否则 `("交付-",)`。
    - 新增 `find_deliverable(task, tid, role)`：按前缀逐个 `glob(f"{pre}*.md")` 后按单号正则命中；**不遍历 `*.md`**。
    - `cmd_sign` 受理子步：`role = sm.role_segment(tid)`（**不是线别 `line`**，粗评 FAIL 缺陷点）→ 传入上述两函数与校验层；缺件文案列出实际白名单前缀。
  - `orchestrator/v1/sign_gate.py`
    - 新增常量 `RULING_FIRST_LINES = ("# 裁定", "# 架构判定")`。
    - `validate_deliverable(text, *, role=None)`：`# 交付` 分支校验三必答（行为不变）；裁定首行分支仅 AR 角色段放行、否则拒；其他首行照旧拒。形参名 `role` 并在 docstring 写明「**不是线别**（`line_section` 只产 DS/SL，拿它判 AR 恒假）」防回归。新增参数带默认值，旧调用零改动。
  - `orchestrator/v1/tests/test_accept_routing_079.py`（新增，**15 测**）
    - 类型分流 7 测（AR 裁定通过 / 架构判定通过 / 裁定缺首行拒 / 非 AR 段与线别 DS/SL 均拒 / DE 缺三必答仍 3 条 fail / DE 齐全通过 / 空与坏首行）。
    - 前缀白名单 4 测（前缀集 / AR 优先取裁定不取派单粗评 / 非 AR 忽略裁定件 / AR 不回落全匹配）。
    - **真入口 e2e 4 测**（`TestCmdSignAcceptIntegration`）：任务卡一律用真线别 `sm.line_section(tid)`（`DS`）建卡，覆盖 AR 裁定通过（粗评 FAIL 回归锁）、AR 架构判定免三必答通过、DE 缺三必答打回、AR 缺件打回；临时卡 + 临时流转目录，不碰实盘。
- **怎么验收**：
  - `/tmp` 沙箱内 `python3 -m unittest -v tests.test_accept_routing_079`（15）与既有 80 测
  - `python3 three_read.py DS-AR-070 586`（J1）
  - `python3 -c "import three_read;print(three_read.read_artifacts('DS-AR-071'))"`（J2）
  - `/tmp` 沙箱副本内 `python3 orchestrator.py sign --id DS-AR-071 --who pm --step accept`（J4 真入口，实盘零改动）
  - 取证：`data/dsdev079/`（`tests_079_fix.log`、`negative_selfproof.log`、`j4_e2e_fix.log`、`079_fix.diff`、`j1_j2_live.log`、`accept_e2e.log`、`diff_and_j5.log`、`r1_glob_proof.log`）
- **自查结果**：§三-A（J1/J2/J4/J5 + 077/078 不回归）全 ☑；§三-B R1~R5 全过（见 §三）；粗评 FAIL 缺陷已修并有必翻红回归锁。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充**；仅受理/校验分支。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写。
- **未成交/未执行记录**：N/A（骨架受理层，无回测/信号）。
- **遗留/风险**：`orchestrator.py` / `sign_gate.py` 工作区 diff 中含 **DS-DEV-077 在途未提交改动**（PM 尚未提交）；本单增量已用逐行 diff 分离取证，结案提交时按显式文件名一并处理。**方法论教训**：只测纯函数不测接线，会让死代码全绿——本单已补真入口 e2e，后续同类改动应默认走真实命令入口验证。

---

## 一、改法（为什么这样切）

- **受理层只做前缀白名单，不做全匹配**：流转区同时存在 `派单-` / `粗评-` / `复核单-` / `复核报告-`，`*.md` 全匹配会把它们误当交付件（R1）。按前缀逐个 `glob` 后仍按单号正则过滤，保证只命中本单。
- **分流键 = 单号段，不是文件内容**：`line` 由任务卡/单号段得出（`sm.line_section`），AR 段才开裁定件前缀与免三必答。内容首行只决定「是哪类文件」，不决定「哪条线」——否则任何线都能拿 `# 裁定` 绕过三必答（R3）。
- **旧调用零破坏**：`line` 为可选关键字参数、默认 `None`（=非 AR），`validate_deliverable(text)` 的既有 18 测语义原样通过。
- **不改读取层**：`three_read.read_artifacts` 三前缀读取已由 DS-DEV-077 ③ 上线（J1/J2 实测保持），本单未碰 `three_read.py`。

---

## 二、§三-A 实测（原样输出）

### J1 —— 命名类 reason 归零（`data/dsdev079/j1_j2_live.log`）

```
==== J1 three_read.py DS-AR-070 586 (reasons 无命名类) 2026-12-08T13:07:13+08:00 ====
ok= True
reasons= []
naming_reason_hits= 0
```

### J2 —— AR 裁定件被识别（同日志）

```
==== J2 read_artifacts DS-AR-071 ====
flow_dir= /home/super/workbuddy/fusion-trade/虚拟团队/流转
deliverables= ['裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md']
deliverable_count= 1
```

### J4 —— accept 子步实测（`data/dsdev079/accept_e2e.log`，/tmp 沙箱副本）

```
==== J4/R1/R3 accept 子步实测（/tmp 沙箱副本，实盘零改动） 2026-12-08T13:08:53+08:00 ====
--- sign --id DS-AR-071 --who pm --step accept ---
  ✅ DS-AR-071: 受理检查通过（交付件齐全+首行/必答校验）→ pm-review，下一步子步 review
EXIT=0
--- sign --id DS-DE-099 --who pm --step accept ---
  ⛔ DS-DE-099: 受理检查不过（交付-DS-DE-099-x.md）：缺三必答字段「数据口径声明」；…「指标来源声明」；…「未成交」；→ 打回 dev（派单 §三 E5）
EXIT=1
--- sign --id DS-AR-072 --who pm --step accept ---
  ⛔ DS-AR-072: 流转区无 裁定-/架构判定-/交付-*DS-AR-072*.md（交付件缺失）→ 打回 dev
EXIT=1
```

> 说明：真实 DS-AR-071 任务卡**未**被本单推进（§八 明确受理/粗评由 PM 在本单上线后执行）。J4 用 `/tmp` 副本内的一张同号卡 + 真实流转目录（只读）验证同一代码路径，实盘 `tasks/` 零改动。
>
> ⚠ 上表为**粗评修复前**取证（当时 `_run_accept` 硬编码 line="AR"，纯函数级验证）。修复后已补真入口 e2e，见下。

### J4-fix —— 粗评修复后 · 真实 `cmd_sign` 入口 e2e（`data/dsdev079/j4_e2e_fix.log`）

/tmp 沙箱副本（`orchestrator/v1` 拷贝 + `虚拟团队/` 软链，写守卫仍指向真权威）内，把**实盘 DS-AR-071 真卡**（`line="DS"`、`role="AR"`）复制为 `pm-review/accept` 探针卡后走真入口：

```
==== J4 真入口 e2e（/tmp 沙箱副本 + 真流转区，粗评修复后）====
$ python3 orchestrator.py sign --id DS-AR-071 --who pm --step accept
  ✅ DS-AR-071: 受理检查通过（交付件齐全+首行/必答校验）→ pm-review，下一步子步 review
EXIT=0
--- 实盘 DS-AR-071 卡未被改动 ---
orchestrator/v1/tasks/dev/DS-AR-071.json
```

负向自证（`data/dsdev079/negative_selfproof.log`）：把接线还原成缺陷版（`role = line`，误用线别）后跑新增 e2e——

```
FAIL: test_ar_ruling_accept_passes_on_real_line_ds
AssertionError: 1 != 0 :   ⛔ DS-AR-071: 流转区无 交付-*DS-AR-071*.md（交付件缺失）→ 打回 dev
FAIL: test_ar_ruling_passes_without_three_markers
Ran 4 tests ... FAILED (failures=2)
```

报错文案与 PM 粗评实证逐字一致——缺陷还原必翻红，回归锁成立。

### J5 —— 流转区无 rename/delete（`data/dsdev079/diff_and_j5.log`）

```
$ git diff --name-status -- 虚拟团队/流转/ | grep -E "^[RD]"
(空 = 无 R/D)
$ git diff --summary -- 虚拟团队/流转/ | grep -E "rename|delete"
(空 = 无改名/删除)
```

---

## 三、§三-B 反例自证

| # | 反例 | 实测 | 结果 |
|---|---|---|---|
| R1 | 受理 glob 改 `*.md` 全匹配 | `grep -n 'glob(' orchestrator.py` 仅 `f"{pre}*.md"`（前缀拼接通配，非全匹配）；`grep 'glob("*\.md")'` 零命中；`test_ar_never_falls_back_to_full_md_glob` 断言只有 `派单-`/`粗评-` 时返回 None | ☑ 不通过 |
| R2 | AR ruling 被送三必答校验 | `test_ar_ruling_passes_without_three_markers` / `test_ar_arch_ruling_passes` 断言 AR 段 `# 裁定`/`# 架构判定` 无三必答仍通过 | ☑ 不通过 |
| R3 | DE/DEV 交付件走 AR 分流 | `test_non_ar_ruling_rejected`（role=DE/DEV/QA/None/DS/SL）、`test_de_delivery_still_needs_three_markers`（仍 3 条 fail）、J4 实测 `DS-DE-099 EXIT=1` | ☑ 不通过 |
| R6 | 判据拿线别判角色段（粗评抓到的缺陷） | 三处判据统一 `sm.role_segment(tid)`；全文件 `grep 'line == "AR"'` 零命中；缺陷还原版上新增真入口 e2e 必翻红（`negative_selfproof.log`） | ☑ 不通过 |
| R4 | 改 three_read / state_map / justified 凑通过 | `git status --porcelain state_map.py config/justified_exceptions.json` 空；`three_read.py` 的 diff 与 078 取证 `three_read.diff` **逐字节一致**（`THREE_READ_UNCHANGED_SINCE_078`） | ☑ 不通过 |
| R5 | 顺手重命名历史裁定件为 `交付-` | `git diff --summary -- 虚拟团队/流转/` 无 rename；本单只改 3 个代码/测试文件 | ☑ 不通过 |

---

## 四、单测与回归（粗评修复后 `data/dsdev079/tests_079_fix.log`，/tmp 沙箱内跑）

```
==== DS-DEV-079 粗评修复后 · 079 单测（/tmp 沙箱：orchestrator/v1 副本 + 虚拟团队 软链，写守卫仍指向真权威）====
tests.test_accept_routing_079   Ran 15 tests  OK
==== 全量回归（80）====
Ran 80 tests  OK
```

> 共 **95 测 OK**（15 + 80）。遵守约定：本轮全部在 `/tmp/dsdev079_sb` 沙箱（副本 + `虚拟团队/` 软链）内运行，未在仓库内跑 v1 单测；`test_done_guard` 未改任何断言。

---

## 五、边界与留痕

- **白名单改动**：`orchestrator/v1/orchestrator.py`、`orchestrator/v1/sign_gate.py`、`orchestrator/v1/tests/test_accept_routing_079.py`（新增）。
- **禁碰件零改动**：`three_read.py`（diff 与 078 取证一致）、`state_map.py`、`config/justified_exceptions.json`、`05-台账.md`、`00-任务闭环索引.md`、`01-任务变更流水.md` 本单零写入。
- **历史件零改名/删除**：J5 已证；`裁定-DS-AR-071-…` 原名保留。
- **实盘状态**：J4 在 `/tmp` 副本内执行；未推进任何真实任务卡，未写 receipts/done_inbox。
- **未 commit/push**：提交权归 PM 结案。

---

*开发 · 2026-12-08 · DS-DEV-079 · 架构线受理/校验类型分流*
