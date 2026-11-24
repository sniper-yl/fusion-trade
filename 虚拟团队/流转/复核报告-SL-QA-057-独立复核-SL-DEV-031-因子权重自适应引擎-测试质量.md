# 复核报告 · SL-QA-057 · 独立复核 SL-DEV-031 因子权重自适应引擎（测试/质量）

> **产出会话**：**测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）**
> **复核对象**：`src/indicators/factor_weight_engine.py`（mtime 10:31:50）+ `config/factor_weight_config.json`（10:32:16）+ `tests/test_factor_weight_engine.py`（10:33:29）+ `src/indicators/__init__.py`（10:32:29）+ 交付件 `交付-SL-DEV-031-因子权重自适应引擎-开发.md`（10:35:00）
> **复核依据**：`复核单-SL-QA-057-…md`（mtime 10:46:20）、派单-SL-DEV-031（10:24:34）、`src/selection/engine.py::_factor_weights`（A-1 口径对照源）
> **复核时间**：2026-11-23 14:4x~14:5x
> **取证**：`data/slqa031/`（qa057_pytest.txt、qa057_behavior_probe.txt、qa057_logic_gate_probe.txt、本报告，全部可重跑）

## R11 三机械校验自证表（首屏必填）

| 校验项 | 结果 |
|---|---|
| 1. mtime 正序 | ✅ 本报告（14:5x）> 复核单（10:46:20）> 交付件（10:35:00）> tests（10:33:29）> __init__.py（10:32:29）> 配置（10:32:16）> 引擎（10:31:50）> 派单（10:24:34） |
| 2. 首屏真独立签名 | ✅ 「测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）」 |
| 3. 证据可复跑 | ✅ 12 例单测独立复跑 + 行为探针 + 逻辑门穷举三脚本，§五命令任何人可重跑 |

## 三个必答声明（复核侧）

- **数据口径声明**：本复核零写库（生产库 md5=`4c3164482ca10697ed6edaf883afd650` 复核时复算一致）；探针用临时目录副本测配置路径（`CONFIG_PATH` monkeypatch），未改任何生产配置文件。
- **指标来源声明**：全部行为结论来自本会话独立执行（pytest 独立复跑 + 自写行为探针 + AST import 扫描），不采信开发/守门人自述；口径对照源为 `src/selection/engine.py::_factor_weights` 函数本体（只读调用）。
- **未成交/未执行记录**：无信号、无回测、无写库；未判 gate/admitted、未触 OOS、未改任何 src/ 交付件/取证。

---

## §一 执行摘要（人话版先行）

**一句话：引擎本体干净（纯函数、零库、边界隔离坐实），12 例单测独立复跑全过，默认"不配=等权"保障成立；但发现一个交付文档没说的坑——配置文件里单独把 `enabled=true` 开关打开不会生效，还得多改一个 `default_mode` 字段才加权。这是配置易用性缺陷（默认行为不变、无过放权风险），不翻转任何验收项。总评 PASS_WITH_CAVEAT。**

| 层 | 结论 |
|---|---|
| V1 函数签名/两模式 | ✅ `compute_weights(icir_dict, mode='equal', min_icir=0.0)` 在位，行为与文档一致 |
| V2 单测独立复跑 | ✅ **12 passed / 0 failed**（2.73s，独立执行）；indicators 回归 26 passed 无破坏 |
| V3 配置文件 | ✅ 在位，`default_mode=equal`、`icir_weighting.enabled=false`；损坏/缺失回退默认 fail-safe（_read_config L52-59 实测逻辑） |
| V4 可读接口 | ✅ `get_current_weights(None)` 返配置元信息；`get(icir)` 默认走等权 |
| V5 零越权 | ✅ md5 一致、`src/factors/` 无 11-23 改动、引擎零 SQL、无 gate/提名单、OOS 未触 |
| V6 src/ 改动范围 | ✅ 引擎新建 + `__init__.py` 追加 import（既有 `from src.factors import custom` 非本单改动，登记非越权） |
| **新发现 C-1** | ⚠️ `enabled=true` 单一开关不生效（逻辑门 `eff_mode=='icir' and (mode=='icir' or enabled)` 在 default_mode=equal 时短路）——交付文档声称"改 enabled=true 自动加权"与实现不符；默认行为与 A-2 核心保障（默认不配=等权）不受影响 |

## §二 V1–V7 逐项复核

### V1 · compute_weights 函数在、签名、两模式 —— ✅

签名 `compute_weights(icir_dict, mode='equal', min_icir=0.0) -> dict` 与复核单字面一致；empty→{}（L92-93）、非法 mode→ValueError（L94-95）行为独立验证（test_05/08 复跑过 + 探针确认）。

### V2 · 单测独立复跑 —— ✅ 12 passed

本会话独立执行 `pytest tests/test_factor_weight_engine.py -v`：**12 passed in 2.73s**（`qa057_pytest.txt`），与交付声称一致；既有 indicators 相关测试 `pytest tests/ -k "factor_weight or indicators"` **26 passed** 无回归。

### V3 · 配置文件在位、默认值 —— ✅

`config/factor_weight_config.json` 结构完整（version/default_mode=equal/icir_weighting.enabled=false/min_icir=0.0/_note）；`_read_config` 缺失→默认、JSON 损坏→默认、非 dict→默认、字段类型守卫（L60-67）——fail-safe 而非 fail-open，R1 合规。

### V4 · get_current_weights 可读接口 —— ✅

`None`→元信息（default_mode/effective_mode/icir_weighting_enabled/min_icir/config_path/config_exists/note 全字段实测在位）；`{...}` 默认配置→等权 1/N（test_09 复跑 + 探针确认 0.5/0.5）。

### V5 · 零越权 —— ✅

md5 `4c316448…` 复核时复算一致；`find src/factors -newermt 2026-11-23` 空（本单未动）；引擎源码 grep 无 SQL 写/连接语句（test_10 同口径 + 本会话 grep 复验）；流转目录无 031 gate单/提名单；引擎不连库、不读行情（AST import 仅 __future__/json/pathlib/typing）。

### V6 · src/ 改动范围（R7）—— ✅

本单改动 = 引擎新建 + `__init__.py` 追加一行 import（L20-23 新增段，其余为 DS-DEV-005/006 既有内容，mtime 10:32:29 在本单窗口内但 diff 仅限追加段）；`from src.factors import custom` 系 005 时代既有 import、非本单越权。

### V7 · 三个必答声明 + 可复跑命令 —— ✅

交付 §六三声明实质在位且与实测相符；§九复跑命令 `python -m pytest tests/test_factor_weight_engine.py -v` 有效（本会话按此独立跑通）。

## §三 关注点 A-1~A-4 独立裁定

### A-1 · 与 selection `_factor_weights` 口径是否真不冲突 —— **不冲突，等权逐位一致**

直接调两函数对比（探针 S 组）：N=5/2/1 三种规模下 `compute_weights(equal)` 与 `_factor_weights(names)` 输出**完全相等**（1/N）；等权结果与传入 ICIR 数值无关（0.1/9.9 与 5.5/-2.0 两组输入同输出 0.5/0.5）——无前视、不混用。引擎 icir 模式是 selection 等权的**超集**（仅配置/显式启用时），两模块并存不互推。✅

### A-2 · "默认未启用"是否真强制保障 —— **核心保障成立；启用路径存在实现缺陷（C-1，caveat）**

- **默认不配坐实**：默认配置下 `get_current_weights(icir)` 返回等权 0.5/0.5（即使传 ICIR 值）——"默认行为不变"核心保障 ✅；
- **启用路径缺陷（新发现）**：交付 §1.2/§七.4 声称"只有显式 mode='icir' **或配置 enabled=true** 才加权"、"改 enabled=true 之后 get(icir) 自动走 ICIR 加权"。本会话逻辑门穷举（`qa057_logic_gate_probe.txt`）实测：
  - S2：`enabled=true` + `default_mode=equal` + 默认路径（不传 mode）→ **仍等权 0.5/0.5**——单一 enabled 开关被短路忽略（门逻辑 L149 `eff_mode=='icir' and (...)`，eff_mode=equal 时第一条件即 False）；
  - S3：`enabled=true` + `default_mode=icir` + 默认路径 → 加权 0.4066/0.5934——须两个字段同改才生效；
  - S4：显式 `mode='icir'` → 加权（文档声称的显式路径有效）。
- **定级**：实现 bug（配置语义与文档不符）+ 单测盲区（12 例未覆盖 enabled=true 场景，test_09/09b 只测默认配置）。**不构成 FAIL**：默认行为（等权）正确不变、无过放权风险（多改一个字段不会意外触发加权——反过来"少改一个不生效"是保守方向）。**caveat 登记，建议补一单修**（改 L149 门逻辑为 `eff_mode=='icir' or enabled`，或文档如实改称"须同时设 default_mode=icir + enabled=true"，并补 enabled=true 单测用例）。

### A-3 · 引擎是否真不 import src/factors —— **引擎本体坐实；包层既有 import 登记（非本单）**

AST 扫描引擎全部 import = `__future__/json/pathlib/typing`，**零 src.factors、零 sqlite、零网络**（R4 边界隔离 ✅）。注意登记：`src/indicators/__init__.py` L18 `from src.factors import custom` 系 DS-DEV-005 既有行为（custom 族薄委托）、非本单引入——本单仅在 L20-23 追加引擎 import 段，包层既有耦合不属 031 越权。

### A-4 · 交付件 §八 口径偏差与边界登记是否诚实 —— **四项登记实质在位；新增一项须补（C-1）**

逐条核：①与 selection 口径关系（"并存、不冲突、本单未改 engine.py"）与 A-1 实测一致 ✅；②"ICIR 加权默认未启用、须 enabled=true"——方向诚实但**机制描述与实现不符**（单一开关不生效，见 A-2）⚠️；③"引擎不计算 ICIR、调用方传入"坐实（无 IC 计算代码，AST 确认）✅；④"未接线选股/组合、升 active 权重生效是后续单"坐实（grep selection/engine.py 本单未改、weight_adaptive 引用为 DS-DEV-013/014 既有）✅。**结论**：§八登记整体诚实，C-1 应作为第五项偏差补登。

## §四 R11 三机械校验（复核侧自证）

| 项 | 结果 |
|---|---|
| mtime 晚于复核单 | ✅ 本报告 14:5x > 复核单 10:46:20 |
| 产出会话为测试/质量真独立会话 | ✅ 本会话，非子代理 |
| 证据可复跑 | ✅ §五三脚本全落盘 |

## §五 可复跑命令（证据在 data/slqa031/）

```bash
# 环境：项目解释器，勿用 PATH 裸 python（PM-144）
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# V2 单测独立复跑（12 例）+ indicators 回归
cd D:/文档/WorkBuddy/FusionTrader
$PY -m pytest tests/test_factor_weight_engine.py -v > data/slqa031/qa057_pytest.txt
$PY -m pytest tests/ -k "factor_weight or indicators" -q

# V1/V4 行为探针（A-1 口径对照 + A-2 默认保障 + A-3 import 隔离）
$PY <(见 data/slqa031/qa057_behavior_probe.txt 内嵌命令)

# C-1 逻辑门穷举（enabled=true 场景 S1~S4）
$PY <(见 data/slqa031/qa057_logic_gate_probe.txt 内嵌命令)

# V5 零越权
$PY -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"   # = 4c316448…
grep -in "sqlite\|INSERT\|UPDATE\|DELETE" src/indicators/factor_weight_engine.py   # 空=零 SQL
find src/factors -newermt "2026-11-23" -name "*.py"   # 空=未改
```

## §六 结论

**总评：PASS_WITH_CAVEAT。**

**通过依据（实质复算，非流程）**：引擎本体合规坐实——纯函数/零库/零写/边界隔离/等权与 selection 逐位同口径（A-1 实测）/默认"不配=等权"核心保障成立（A-2 实测）；12 例单测独立复跑全过 + 26 例回归无破坏；配置文件 fail-safe 合规；零越权全项通过（V5/V6）。本单交付物"引擎模块落地、默认行为不变、未接线"的实质目标**已达成**。

**Caveat（1 项，不翻转结论）**：
- **C-1（启用路径实现缺陷 + 文档不符 + 单测盲区）**：`enabled=true` 单一开关在 `default_mode=equal` 下不生效（L149 逻辑门短路，S2 实测等权），交付 §1.2/§七.4 声称"改 enabled=true 自动加权"与实现不符；12 例单测未覆盖 enabled=true 场景。**保守方向**（少改不生效、不过放权），默认行为零影响。建议：补一开发小单（二选一：修 L149 门逻辑或更正文档声称）+ 补 2 例单测（enabled=true × default_mode∈{equal,icir}）+ 交付件 §八补登第 5 项偏差。归 PM 立单，本复核不代修。

**边界声明**：本报告不判 gate/admitted、不改任何 src/ 交付件/取证/配置/registry、未触 OOS、零写库（md5 前后一致）；C-1 修复与单测补强归后续开发单，启用 ICIR 加权的裁定归守门人（D-1 受控）。
