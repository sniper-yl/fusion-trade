# 交付：SL-AR-035 · OOS 守卫描述层微修（D-3/D-4）· 架构

> **单号**：SL-AR-035　**索引**：#5029　**台账**：AR-102
> **承接角色**：架构（会话 sess_b78d7ac2）　**派发角色**：守门人（策略线）　**交付**：2026-12-22
> **性质**：描述层微修（非判据改动）——只改 `data/sl-ar006/run_sl_ar006_oos_full_r.py` 的**声明 / 注释 / 留痕登记**，
> 不触 `LOCKED_CONFIG`、`LOCKED_CONFIG_SHA256`、`AR067_ANCHOR` 字面量、`compare_to_anchor` 判据/阈值/分支、
> R3-GUARD、`official_entry`；**不写库、不消耗 R3、不改 OOS 判定**。
> **R11**：适用（代码改动），预取 **SL-QA-129**（#5030，状态由守门人推进）；架构不自行派单、不写复核报告、不判 gate、不改索引。

---

## §一 三项微修落地（派单 §一 / SL-QA-128 D-3·D-4 逐条）

改动文件（唯一现役脚本）：`data/sl-ar006/run_sl_ar006_oos_full_r.py`

| 指纹 | 值 |
|---|---|
| 改前 | 945 行 · sha256 `3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881`（＝ SL-AR-033 交付件登记值，实证基线未被中途改动） |
| 改后 | **973 行 · sha256 `47cae0774791fda3e1d62309285fd1a15bbc9ecd7774711a8820f648e510e4b7`** · mtime `2026-12-22 10:29:56` |
| 净变化 | `+31 / −3`（31 行新增全为注释行 / 声明字串 / 留痕新键；3 行删除为被替换的原声明与原注释行） |

| # | 项 | 落地位置（改后行号） | 改前 → 改后 |
|---|---|---|---|
| **D-3** | `official_exercise_claim.gate_eval_scope` 因子族名串写更正 | `:123-127`（含新增取证注释 3 行，声明在 `:126-128`） | 原 `三因子（gtja191_040/144@h20、gtja191_171@h5）` → `三因子（gtja191_171@h5、alpha101_040@h20、gtja191_144@h20）` |
| **D-4a** | n 越 ±`N_TOL_UNIVERSE` 通道显式留痕登记 | docstring 标题 `:533`、docstring ⑤ `:545-553`、登记表声明 `:577-581`、append `:607`、`comparison_health` 新键 `:689-697` | 越通道 case 原仅 `ok=False` + 落逐期 `pollution` 局部表，而该表**既不随返回值落产物、n 行也不入 `fields`** → 产物中零痕迹；新增 `_n_exceeds_universe_channel`（逐期明细）+ `_n_exceeds_note`（说明串），**与 `_new_periods_excluded_from_anchor_check` 同模式**，经 `comparison_health` 落 scorecard；**不改 fail 判定、不改阈值、不改分类归属**（越通道仍按 ④ 计污染） |
| **D-4b** | summary 注释旧值残留更正 | `:662-664` | 注释「`DERIVED_REL_TOL=2.0`」→「`DERIVED_REL_TOL=10.0`」，与本函数 `:567` 声明一致；**常量数值一字未动** |

### D-3 更正依据（客观三源对账，非架构判断）

1. `LOCKED_CONFIG["factors"]` `:71-73` = `gtja191_171@h5` / **`alpha101_040@h20`** / `gtja191_144@h20`；
2. 既有产物 `oos_scorecard_full_r_OFFICIAL.json`（sha `b8872a2c7321…`）中 `h20[*].factor` = `['alpha101_040', 'gtja191_144']`、`h5.factor` = `gtja191_171`；
3. SL-QA-128 D-3 原文登记：「脚本 `:124` … 串写「gtja191_040/144@h20」，LOCKED_CONFIG `:73` 实物与 h20 输出均为 **alpha101_040**——纯声明字串笔误，不入判据路径」。
→ 更正后：声明 / 判据配置 / 产物因子名三源一致。全文件已无该串写残留（`grep -c "gtja191_040"` → **0**）；`040` 仅存于 `:73` 判据、`:123-124` 更正注释、`:127` 新声明三处。

### D-4a 落地形态（为什么这样登记）

`compare_to_anchor` 返回键只有 `status / source / fields / comparison_health`（`:700-705`），且 scorecard 以 `"comparison_to_AR067": comparison`（`:777`）整体落盘、**无字段过滤** → 把越通道明细放进 `comparison_health`，即可在不触碰 `fields` 现有结构（现网产物 10 条全为 ic/rankic/p 行）的前提下让越通道落产物。这是 D-4a 选用 `_new_periods_*` 同模式而非「并入 fields」的原因；「n 行并入 fields」的影响面更大（会改变既有产物 `fields` 长度与结构），列为观察项 O-2 交守门人。

---

## §二 判据不变性取证（before / after 同输入对照）

取证件（已落盘，供 SL-QA-129 独立复核；`data/` 不入 git，实物指纹如下）：

| 件 | sha256 |
|---|---|
| `data/sl-ar006/_slar035/before.py`（改前副本，只读取证、非现役） | `3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881` |
| `data/sl-ar006/_slar035/diff.patch`（完整 unified diff） | `fe042004a5dfa07f7c42662f3951a9c46657a1e675cd4c88589c3e7717658a9c` |
| `data/sl-ar006/_slar035/harness.py`（对照器：`importlib` 双载 + 递归 diff） | `a65323a6555fd8ddf272be3c3d0b52f6985ec09c55fc93f14115f156094499ab` |
| `data/sl-ar006/_slar035/harness.log`（**10 项 PASS / 0 项 FAIL**） | `218eb179dd31fcae39ba2047667a768593a35772ad68d9a7b341ee707eec6646` |

复现命令（全程不连库、不写产物）：
```bash
python3 -m py_compile data/sl-ar006/run_sl_ar006_oos_full_r.py
python3 data/sl-ar006/run_sl_ar006_oos_full_r.py --print-config-sha
diff -u data/sl-ar006/_slar035/before.py data/sl-ar006/run_sl_ar006_oos_full_r.py
PYTHONPATH=/home/super/workbuddy/fusion-trade python3 data/sl-ar006/_slar035/harness.py
```

| 取证项 | 结果 |
|---|---|
| `LOCKED_CONFIG_SHA256`（`:92`）before/after | `4e6e6c936e210795…831095a7` 同值 → **EQUAL** |
| 实算 `sha256(_canonical(LOCKED_CONFIG))` before/after | 同值 → **EQUAL**；after **实算 == 常量 → PASS**（R3-GUARD `:720-724` 拒绝路径不被本单触发） |
| `--print-config-sha` 实跑 | 输出 `4e6e6c93…95a7`，rc=0 |
| `AR067_ANCHOR` 字面量 before/after | **EQUAL**（逐字段等值） |
| 阈值赋值行 `:559`/`:562` `N_TOL_UNIVERSE = 10`、`:564` `POLLUTION_REL_TOL = 0.5`、`:567` `DERIVED_REL_TOL = 10.0` | 逐行文本与改前**完全一致**（diff 中出现的 `= 10.0` 两条命中均为本单新增**注释行**，非赋值） |
| **真实输入**（产物 `h5` 三期：2026-10-30 n=2700/ic=-0.0631、2026-11-13 n=None/ic=-0.0517、2026-11-20 n=2699/ic=-0.0721） | `status` **MATCH / MATCH**；`fields` 10 条**完全一致**；`source` 一致；`comparison_health` 原有 5 键值**完全一致**；递归 diff **差异条目数 = 2**，两条均为本单新增留痕键 → **差异仅限新增留痕键 PASS** |
| **构造越通道样本**（`2026-10-30` 期 n 2700→2711，Δ=18 > tol 10） | `status` **MISMATCH / MISMATCH** → **fail-closed 不变 PASS**；`fields` 一致（10/10）；改前健康度块查不到该 case（缺口实证）；改后 `_n_exceeds_universe_channel` = `[{"period":"2026-10-30","anchor":2693,"rebuilt":2711.0,"delta":18.0,"tol":10}]`，`_n_exceeds_note` = `EXCEEDS_UNIVERSE_CHANNEL（1 期 n 越 ±10：仍 fail-closed 拦、本字段仅显式留痕）`；**除新增键外无其他行为差异 PASS** |
| 编译 | `py_compile` OK |

**结论**：三项改动均为声明 / 注释 / 追加式留痕。`compare_to_anchor` 在真实与构造两类输入上的判定输出逐字段等值，差异只多出新留痕键；OOS 判定与 rc 语义零变化。

> 注（构造样本口径）：该 n=2711 扰动仅存在于 harness 进程内存，**未写任何产物**；真实期集 Δn=7/6 全在 ±10 通道内，故现网 `_n_exceeds_*` 为空表 + `NONE（无 n 越通道）`。

---

## §三 派单 §二 验收标准 1–7 逐条自测

| # | 验收标准 | 自测 | 证据 |
|---|---|---|---|
| 1 | 微修 3 项全部完成 | ✅ D-3 / D-4a / D-4b 全落 | §一表 |
| 2 | `LOCKED_CONFIG_SHA256` 一字未动（`4e6e6c93…95a7`） | ✅ 常量 + 实算双验一致，rc=0 | §二 1–3 行 |
| 3 | `AR067_ANCHOR` 字面量一字未动 | ✅ EQUAL；diff 仅在 `:533` 函数 docstring 标题追加本单署名（注释层） | harness.log；diff.patch |
| 4 | `DERIVED_REL_TOL` / `N_TOL_UNIVERSE` 数值未动（仅注释） | ✅ 四条赋值逐字一致 | §二阈值行 |
| 5 | `compare_to_anchor` 判据 / 阈值 / 分支逻辑未动（仅留痕登记） | ✅ 分支结构不变，仅追加登记位与两个新键；同输入输出等值 | §二对照表 |
| 6 | 不写库、不消耗 R3 | ✅ 未跑 `--official`（含 standby）；`data/fusiontrader.db` mtime 仍 `2026-12-21 22:43:33`；`oos_scorecard_full_r_OFFICIAL.json` `2026-12-19 00:23:13`、`manifest_OFFICIAL.json` `2026-12-19 00:23:14`、TRIAL 两件 `11-28 12:53` —— **既有产物零改写** | stat 实测 |
| 7 | R11 适用、预取 SL-QA-129 | ✅ 本件即复核对象；#5030 已派发（台账 AR-101）；R11.1 时序由 QA 保证（报告 mtime > 本件 mtime） | 索引 #5030 |

### 供 SL-QA-129 定位的行锚（本单落地后行号，派单 §一 的 `:124`/`:556`/`:645` 系改前行号）

| QA 点 | 命令 | 预期 |
|---|---|---|
| A1/A2 | `grep -n "040" data/sl-ar006/run_sl_ar006_oos_full_r.py` | 仅 `:73` 判据、`:123-124` 注释、`:127` 新声明；无 `gtja191_040` |
| A3 | `sed -n '533p;545,553p'` | docstring 标题已含 `+ SL-AR-035（D-4a 越通道留痕登记）`，⑤ 段说明留痕口径 |
| A4 | `sed -n '662,664p'; grep -c "REL_TOL=2.0"` | 注释与常量一致；`=2.0` 残留计数 0 |
| A5 | `sed -n '559,567p'` | `N_TOL_UNIVERSE = 10`（×2，见 O-1）、`POLLUTION_REL_TOL = 0.5`、`DERIVED_REL_TOL = 10.0` 数值未动 |
| A6 | `diff data/sl-ar006/_slar035/before.py data/sl-ar006/run_sl_ar006_oos_full_r.py` + `harness.py` | 6 处 hunk 全在声明/注释/留痕层；同输入输出等值 |
| A7 | `stat -c '%y' data/fusiontrader.db data/sl-ar006/*.json` | 产物与库 mtime 均早于本单动作 |
| A8 | `stat -c '%y' 虚拟团队/流转/交付-SL-AR-035-*.md` | 报告 mtime 须晚于本件与本派单 |

---

## §四 观察项（超本单 §一 范围，架构未动，交守门人裁决）

| # | 观察项 | 实证 | 建议 |
|---|---|---|---|
| **O-1** | `N_TOL_UNIVERSE = 10` **重复声明两次**（`:558` 注释块 + `:562`，同值不同注释）——即派单 §一 D-3 行曾提及的「常量声明位置」问题 | 直读；§二 A5 行 | 本单 §二 验收 4 要求数值未动、§一 未列入 3 项 → **不改**。建议守门人点名后并入下轮描述层微修删除 `:562`（零行为影响） |
| **O-2** | 越通道**仍未并入 `fields`**；且逐期 `pollution` 局部表（含 `rebuilt_missing`、逐期 ic/rankic/p 污染）**不随返回值落产物**——SL-QA-128 D-4① 原文「health 只读 pollution_all，n 行不入 fields」只处置了一半：越通道现已在 `comparison_health` 可见，但 `fields` 仍无 n 行 | `:700-705` 返回键；harness.log 第 28 行 `before 返回键是否含逐期 pollution 表: False` | 并入 `fields` 会改变既有产物结构（10 条 → 含 n 行），超出本单「仅留痕登记」授权 → 建议另立描述层微修，由守门人定是否要求 |
| **O-3** | **既有 OFFICIAL 产物仍带 D-3 串写**：`official_exercise_claim.gate_eval_scope` 在 `oos_scorecard_full_r_OFFICIAL.json` / `manifest_OFFICIAL.json`（12-19 00:23）内仍为旧串 | 直读产物（§一 D-3 依据 2） | 声明更正只对未来运行生效。要产物反映新串须复跑 OFFICIAL，而复跑将重写已结案 #5026/#5027 证据链产物、R3 一次性已在 12-19 行使成立 → **是否复跑，或改为在结案文档追加更正注记，交守门人拍板；本单未复跑** |
| **O-4** | **台账预取水位冲突**：派单 §四② 写「架构交付 AR-100」，但 AR-100 / AR-101 已被守门人后续两个派发回合（SL-DEV-034 / SL-QA-129）占用 | 台账回合标题实测；`grep -o "AR-[0-9]\{3\}" \| sort -u` 最大 AR-101 | 本交付按水位顺延取 **AR-102**，请守门人结案时更正预取登记（架构不擅改他单号、不改索引） |

---

## §五 边界声明（零越权）

- 只动 `data/sl-ar006/run_sl_ar006_oos_full_r.py` 一个现役脚本，加写本交付件、台账 AR-102 回合、`data/sl-ar006/_slar035/` 取证目录；
- **未改**锁死判据区、门槛、期集、复权口径（无第三套，R7 无涉）、R3-GUARD、`official_entry`、`config-sha`；
- **未写库、未行使、未消耗 R3、未改写任何既有产物**；`_slar035/` 为本单取证副本，结案由守门人同批清理（同 `~/.cache/geth` 型临时件处置口径）；
- **未跑** `--official`（含 standby）、未做 gate 复裁、未写复核报告（测试质量权责）、未改任务闭环索引 / 未派单（守门人权责）；
- **不提交 git**：结案由守门人执行。**特别提示**：`data/` 在 `.gitignore:4` 内，本脚本**不受 git 跟踪**（`git check-ignore` 实测命中），改动留痕只能以本件登记的 sha256 + mtime + `_slar035/diff.patch` 锁定，请守门人结案时按实物指纹点名核验；git 侧可提交的仅本交付件与台账回合。

---

## §六 回执

| 字段 | 值 |
|---|---|
| 产出会话 | 架构（本会话 sess_b78d7ac2） |
| 台账编号 | **AR-102**（预取 AR-100 已被占用 → 见 O-4） |
| 交付件 | 本文件 |
| 微修文件 | `data/sl-ar006/run_sl_ar006_oos_full_r.py`：945 → **973 行**，sha `3342128676…` → **`47cae0774791…`**，mtime 2026-12-22 10:29:56 |
| 三项状态 | D-3 ✅ / D-4a ✅ / D-4b ✅（锁死区零动 + 同输入输出等值实证） |
| 取证件 | `data/sl-ar006/_slar035/{before.py, diff.patch, harness.py, harness.log}`（10 PASS / 0 FAIL） |
| 观察项 | O-1 重复声明 / O-2 fields 未并入 / O-3 既有产物串写 / O-4 台账水位 |
| R3 状态 | 未消耗（本单零行使、零写库） |
| 下一步 | 索引 #5029 由守门人推「待复核」→ **SL-QA-129**（#5030）独立复核 → gate → 结案 |

*架构（本会话 sess_b78d7ac2）· 2026-12-22 · AR-102 · 状态只认索引受控六词 · 不提交 git（结案由守门人）*
