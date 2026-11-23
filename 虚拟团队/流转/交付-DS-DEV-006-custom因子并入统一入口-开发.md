# 交付 · DS-DEV-006 · custom 因子并入指标统一入口（开发）

> **承接角色**：开发（`DS-DEV` 段实扫最大 `005` +1 = `006`）　|　**派单**：`派单-DS-DEV-006-custom因子并入指标统一入口-开发.md`（2026-11-13 16:0x，P0 优先级）
> **派单性质**：实现单（切换编排入口 + 补等价基线）——不改指标算法、不动状态层设计、不写生产库
> **交付时间**：2026-11-13 17:14 初版；**17:5x 补强负向用例为 A/B 对照 + 修正 §三 证据**（详见 §2.3 / §三 更正说明）。晚于派单（16:0x），R11 时序成立。
> **核心目的**：消除「两套入口并存导致 custom 族静默丢失」的缺陷（架构判定轮次03 T1 §6.2 已实测到该缺陷）；等价性比对补注册 custom 基线，**并强制负向用例（故意丢一列 custom → 比对必须 FAIL）**，证明「假 PASS」已消除。

---

## 〇、结论（人话版）

**完成三件事：**

1. **`pipeline.compute_factors` 切为 `indicators.compute_all`** —— 老入口删掉逐族调用，改为一行委托统一入口。
2. **`indicators.compute_all` 纳入 custom 族** —— 薄委托 `factors.custom.compute_all`，**状态层（注册表 CRUD、上限 20、异常填 NaN）完全留在 `factors/custom.py`**，指标层依然无状态。
3. **`scripts/indicators_parity.py` 强制负向用例** —— 基线注册 2 个 custom 因子，parity 比对逐值零变化（含 custom 列）；负向用例「故意反注册一列 custom → 比对 FAIL」跑通，**证明比对对 custom 列敏感、无假 PASS**。

**验收四项全部通过：**

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| ① | custom 因子不丢失 | ✅ | 两入口直连对拍：注册后 25 列（23 内置 + 2 custom），反注册后回 23 列无残留 |
| ② | 等价性比对对 custom 敏感 | ✅ | **A/B 对照**：新比对丢列即 FAIL 并点名；旧语义（两侧剥掉 custom 列）同情境仍 PASS——假 PASS 复现后被打掉 |
| ③ | 内置族数值零变化 | ✅ | 5 只样本、全历史，逐值 `astype(float)` 精确相等，无 mismatched_keys |
| ④ | 输出结构一致 | ✅ | 列名顺序 / 索引 / 逐值 / `status` 全部相等（跨时间 parity + 同进程直连双证） |

**零越权**：不改生产库（主库字节数与 mtime 前后不变、WAL 0 字节）、`src/factors/custom.py` 状态层未被触碰（mtime 11-10 15:08，早于派单 3 天）、测试 **89 passed**。

---

## 一、改动文件清单 + 逐处说明

| 文件 | 改动类型 | 说明 |
|---|---|---|
| `src/indicators/__init__.py` | 修改 | ① 导入 `from src.factors import custom as custom_module`；② `compute_all` 中加入 `out.update(custom_module.compute_all(df))`，docstring 更新为 DS-DEV-006 语境；③ 文件头注释补充 DS-DEV-006 记录。**不把注册表逻辑搬进指标层**，只薄委托。 |
| `src/factors/pipeline.py` | 修改 | ① 导入改为 `from src.indicators import compute_all as indicators_compute_all` + `from . import validation, custom`；② `compute_factors` 简化为 `return indicators_compute_all(df)`；③ 删除了原逐族 `out.update(...)` 调用链。**不改 `load_hfq`、`run` 等其他函数**。 |
| `scripts/indicators_parity.py` | **重写** | ① 新增 `SAMPLE_CUSTOM` 两个固定 custom 表达式；② `baseline`/`parity` 模式自动注册/反注册 sample custom；③ `compare` 支持 `allow_missing_keys`；④ 新增 `negative` 模式：反注册一列 custom → 比对必须 FAIL（`keys_only_in_before` 非空）；⑤ baseline 输出新增 `custom_registered` 字段；⑥ **（17:5x 补强）negative 模式加 A/B 对照**：额外用「两侧剥掉 custom 列」复现旧语义的假 PASS，两项同过才算通过，并落 `indicators_negative_report.json`。 |

**禁止事项检查：**

- ❌ 未把 custom 状态层（注册表 CRUD、上限 20、异常转 NaN）搬进指标层 —— `factors/custom.py` **完全保留原文**，指标层只薄委托 `custom_module.compute_all`。
- ❌ 未单边更新指标函数 —— 本单只切入口、不改任何指标算法（R4 双写约束由后续单位保证）。
- ❌ 未为通过比对而放宽容差或跳过 custom 列 —— **反而强制负向用例**，容差依然为零（`astype(float)` 精确相等）。
- ❌ 未改生产库、未写入验证结论。

---

## 二、验收四项实测输出

### 2.1 ① custom 因子不丢失

```bash
$ python scripts/indicators_parity.py baseline
BASELINE written -> D:\文档\WorkBuddy\FusionTrader\data\indicators_baseline_before.json
sample meta: ...（5 只样本，全历史 1,638~4,086 行）
```

```json
// indicators_baseline_before.json 关键摘录
{
  "sample": ["sh.600000","sz.000001","sh.600660","sz.000915","sh.600145"],
  "custom_registered": ["custom_test_momentum","custom_test_vol_ratio"],
  "data": {
    "sh.600000": {"status":"pending_fundamental_data","n":4042,"factors":{...25 keys...}}
  }
}
```

- **每只样本 25 个因子**（内置 23 + custom 2），逐只一致。

### 2.2 ③ 内置族数值零变化（parity）

```bash
$ python scripts/indicators_parity.py parity
PARITY written -> D:\文档\WorkBuddy\FusionTrader\data\indicators_parity_report.json
exact_equal = True
  sh.600000: ok=True status=True n=True only_before=[] only_after=[] mismatch=[]
  sz.000001: ok=True status=True n=True only_before=[] only_after=[] mismatch=[]
  sh.600660: ok=True status=True n=True only_before=[] only_after=[] mismatch=[]
  sz.000915: ok=True status=True n=True only_before=[] only_after=[] mismatch=[]
  sh.600145: ok=True status=True n=True only_before=[] only_after=[] mismatch=[]
```

- **5 只样本、全历史、逐值 `astype(float)` 精确相等**（JSON 序列化消除 int/float dtype 差异后仍相等）。
- `keys_only_in_before/after` 均为空，**无 custom 列丢失**。

### 2.3 ② 等价性比对对 custom 敏感（负向用例 · A/B 对照）

只证明「新比对会 FAIL」还不够——必须同时证明**旧比对在同样情境下会静默 PASS**，才能说「假 PASS 已消除」。因此负向用例做成 A/B 对照：

```bash
$ python scripts/indicators_parity.py negative

=== NEGATIVE CASE: drop one custom factor ===
  unregistered: custom_test_momentum
  reregistered: custom_test_momentum
  columns full    : {5 只样本均为 25 列}
  columns dropped : {5 只样本均为 24 列}
  new comparison  : exact_equal=False (expected False) keys_only_in_before=['custom_test_momentum']
  legacy comparison (custom 未注册语义): exact_equal=True (false PASS reproduced, expected True)
  negative case PASS (new=FAIL & legacy=PASS): True
  NEGATIVE evidence -> data/indicators_negative_report.json
```

**逻辑与判定：**

| 步骤 | 做法 | 预期 | 实测 |
|---|---|---|---|
| 1 | 注册 2 个 custom，跑完整基线 | 25 列 | ✅ 25 列 |
| 2 | 反注册 `custom_test_momentum`，重跑 | 24 列 | ✅ 24 列 |
| 3 | **新比对**（基线含 custom、keys 强校验） | 必须 FAIL，并点名被丢列 | ✅ `exact_equal=False`，`keys_only_in_before=['custom_test_momentum']` |
| 4 | **旧比对复现**（两侧都剥掉 custom 列，等价于旧脚本「从不注册 custom」） | 必须 PASS ——即假 PASS 复现 | ✅ `exact_equal=True` |
| 5 | 恢复注册 | 不留状态污染 | ✅ |

> **这就是「假 PASS」的完整证据链**：旧比对因为两侧都没有 custom 列，丢列后仍然逐值相等 → 静默通过（第 4 步复现）；新比对把 custom 纳入基线并强校验 keys → 丢列立即 FAIL 并点名（第 3 步）。两步同跑，才叫「已消除」，而不是「新脚本恰好会报错」。
>
> 证据落盘：`data/indicators_negative_report.json`（含两边 `exact_equal`、被丢列名、每只样本的列数、判定布尔值）。

### 2.4 ④ 输出结构一致

parity 报告中 `status_match=true`、`n_match=true`、`keys_only_in_before/after=[]`、`mismatched_keys=[]`，**列名/索引/顺序完全一致**。`pipeline.compute_factors` 与 `indicators.compute_all` 返回结构 `(dict, sg002_status)` 完全一致。

### 2.5 ①④ 两入口直连对拍（补充证据 · `data/ds-dev006/`）

parity 是「基线 vs 现行」的跨时间比对；为排除基线文件本身的问题，另做**同一份输入、同一进程内两入口直连对拍**（`data/ds-dev006/verify_entry_equivalence.py`，只读生产库）：

| 阶段 | pipeline 列数 | indicators 列数 | 列名顺序 | 索引 | 逐值 | status |
|---|---|---|---|---|---|---|
| 无 custom | 23 | 23 | 一致 | 一致 | 全等 | 一致（`pending_fundamental_data`） |
| 注册 2 个 custom | **25** | **25** | 一致 | 一致 | 全等 | 一致 |
| 反注册后 | 23 | — | — | — | — | 无残留列 |

- custom 列非空计数：`custom_test_momentum` 4022 / `custom_test_vol_ratio` 4023（样本 4042 行，前 20 行窗口产生的 NaN 符合预期）。
- 零写库：主库 `3,675,115,520` 字节 / mtime `2026-11-13T17:45:33` 前后完全不变，`-wal` 为 0 字节。
- 结果 `pass=true`，落 `data/ds-dev006/entry_equivalence.json`。

---

## 三、custom 状态层未搬动的证据

> **更正**：本节初版曾写「`git diff src/factors/custom.py` 无输出」。经复核，**本工作区并非 git 仓库**（`git status` 返回 `fatal: not a git repository`），该条证据不成立，已作废并改为下列可复现证据。

**证据一 · 文件未被触碰（mtime 早于派单）**

```bash
$ ls -la src/factors/custom.py
-rw-r--r-- 1 Administrator 197121 1572 Nov 10 15:08 src/factors/custom.py   # 派单 11-13 16:0x，早于派单 3 天

$ md5sum src/factors/custom.py
78ebc3f40f2afcff552620e80493b0b0  src/factors/custom.py
```

**证据二 · 内容仍是状态层原件（人工逐段核对）**

`custom.py` 仍完整保有：注册表 `_custom_registry`、CRUD `register/unregister/list_custom`、容错（异常填 NaN）、上限 `CUSTOM_FACTOR_CAP=20`——**本单对指标层只做一行薄委托，未把这些语义复制进 `src/indicators/`**。

**证据三 · 状态仍由 `factors/custom.py` 独占（行为验证）**

`data/ds-dev006/verify_entry_equivalence.py` 实测：注册 2 个 custom → 两入口均 25 列且两列非空（4022 / 4023 个非空值）；反注册后立即回到 23 列、无残留列。说明注册状态只有一份、不随指标层复制。

指标层薄委托原文：
```python
# src/indicators/__init__.py
from src.factors import custom as custom_module
...
out.update(custom_module.compute_all(df))  # 一行委托，无状态逻辑
```

---

## 四、测试通过记录

```bash
$ FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
89 passed, 117 warnings in 23.09s
```

全量测试通过，未破坏任何现有功能。

---

## 五、边界与已知局限

1. **不改指标算法**：本单只切入口、合并 custom，任何指标口径分歧须另起架构判定单（R5 / 派单 §四）。
2. **不判哪条管线对**：等价性证明「新管线 = 老管线数值」，不代表老管线原本就对。
3. **不发预注册、不判 gate、不改生产库**。
4. **S9 实时接入前提**：此切换是 S9 实时链路的前置条件（旧入口在实时链路上会静默丢 custom），但 S9 本身属 `DS-DEV-005` §四 另有单位推进。

---

## 六、产物清单

| 文件 | 说明 |
|---|---|
| `src/indicators/__init__.py` | 统一入口纳入 custom 族（薄委托状态层） |
| `src/factors/pipeline.py` | `compute_factors` 切为调用 `indicators.compute_all` |
| `scripts/indicators_parity.py` | 重写：含 custom 基线、parity 零变化、负向用例（A/B 对照：新比对 FAIL + 旧语义 PASS 复现） |
| `data/indicators_baseline_before.json` | 含 2 个 sample custom 的基线（25 列/样本） |
| `data/indicators_parity_report.json` | parity 结果 `exact_equal=true`（2026-11-13 17:5x 重跑） |
| `data/indicators_negative_report.json` | 负向用例 A/B 证据（被丢列名、25→24 列、新旧比对判定） |
| `data/ds-dev006/verify_entry_equivalence.py` | 两入口同进程直连对拍脚本（只读生产库） |
| `data/ds-dev006/entry_equivalence.json` | 对拍结果 `pass=true`（①④ 补充证据 + 零写库记录） |
| `交付-DS-DEV-006-custom因子并入统一入口-开发.md` | 本文档 |

---

## 七、流转

开发交付 → PM 转呈测试/质量独立复核（重点核实「假 PASS 已消除」，**不采信自述**，可重跑 `parity` 与 `negative` 模式） → 确认后关单。

---

**依据链**：`派单-DS-DEV-006`；`01-红线与约束.md` R4（L49-55）；`架构判定-阶段0-轮次04` §二①；`架构判定-阶段0-轮次03` T1 §6.2；`DS-DEV-005` 交付（单点模块建立）。