# 复核单 · DS-DEV-009 · `src/indicators/` 接入实时流（S9 全链路）+ N-1 措辞校正 · 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应派单**：`派单-DS-DEV-009-indicators接入实时流-开发.md`（mtime 2026-11-17 17:16:33）
> **复核对象**：`交付-DS-DEV-009-indicators接入实时流-开发.md`（开发，mtime 2026-11-17 17:43:17）
> **性质**：S9 桥接层复核——验「R4 单点遵守、逐因子等价成立、替换逻辑正确、降级透传、残缺 bar 拒绝、N-1 措辞校正、零越界」；**不重新设计、不判 gate**
> **R11**：本报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

只读复核：不改交付件、不改 `src/`、不写任何库、不判 gate、不触样本外；允许运行测试套件（`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`）。

---

## 二、V1~V9 逐项复核（独立取证）

### V1 R4 单点：桥接层零指标公式
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| bridge 引用 `src.indicators` | `grep -n "from src.indicators\|import src.indicators" src/data/realtime/indicators_bridge.py` | **非空**（应有 `compute_all` 引用） |
| bridge 零指标公式 | `grep -n "def ma_system\|def macd\|def rsi\|def bollinger\|def compute_all\|\.rolling\|\.ewm\|\.mean\|\.std" src/data/realtime/indicators_bridge.py` | **0 命中**（不含指标计算逻辑） |
| bridge 调用 `compute_all` | `grep -n "indicators_compute_all\|compute_all" src/data/realtime/indicators_bridge.py` | 非空，确认调用了 `src.indicators` 统一入口 |

### V2 逐因子等价测试（防 R5 漂移，最重要项）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 等价测试用例存在 | `grep -n "equivalence\|pipeline.compute_factors\|rtol" tests/test_ds_dev009_bridge.py` | 非空，含 `assert_allclose` 或 `numpy.testing` 断言 |
| 等价测试通过 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q tests/test_ds_dev009_bridge.py::test_equivalence_with_pipeline_compute_factors -v` | PASS，`rtol=1e-9`、`atol=1e-12` 量级 |
| 逐因子键集相等 | 复核用例内部断言是否覆盖因子字典键集（MA/MACD/RSI/BOLL/flow/dollar_volume_proxy 等） | 全键集相等 |

### V3 替换 vs 追加逻辑
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 替换用例 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q tests/test_ds_dev009_bridge.py::test_current_day_replaces_not_duplicates -v` | PASS，`action=="replaced"`，长度不增，close 被改写 |
| 追加用例 | `tests/test_ds_dev009_bridge.py::test_append_when_new_day -v` | PASS，`action=="appended"` |

### V4 降级三态透传（N-5）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 降级测试通过 | `tests/test_ds_dev009_bridge.py::test_degradation_source_transmitted -v` | PASS，`source` ∈ {`realtime`, `realtime_degraded`, `post_close`} 可区分 |

### V5 残缺 bar 拒绝计算（R1）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 残缺拒绝测试 | `tests/test_ds_dev009_bridge.py::test_invalid_bar_rejected -v` | PASS，price=0/volume=0 而历史有量 → `BarRejected` |

### V6 N-1 措辞校正（`src/data/realtime/__init__.py` docstring）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 校正 docstring 存在 | `grep -n "不等于已接入\|表述超前\|接入前\|接入后" src/data/realtime/__init__.py` | **非空**，含否定/校正语境 |
| "已接入"式虚假主张 0 残留 | `grep -rn "已接入.*统一入口" src/data/realtime/ | grep -v "不等于\|曾写\|属\|校正"` | **空**（无虚假主张） |

### V7 指标定义零改动（R4 单点佐证）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| `src/indicators/` md5 未变 | `md5sum src/indicators/*.py` 与交付件 §五 md5 对比 | 7 文件 md5 完全一致（`__init__`/`contract`/`custom_eval`/`flow`/`fundamental`/`sentiment`/`technical`） |

### V8 全量测试通过（验收⑤）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 339 passed | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` | 339 passed / 0 failed，285 基线不回退 + 6 新增用例 |

### V9 R11 三机械校验 + 零越权

| 校验项 | 实测 | 判定 |
|---|---|---|
| mtime 正序 | 派单 17:16:33 < 交付 17:43:17 < 复核单 < 本报告 | ✅ |
| 首屏署名 | 报告含「产出会话：测试/质量（真独立会话）」 | ✅ |
| 可复跑证据 | §X 列出所有 grep/命令 | ✅ |
| 零越权 | `stat src/data/storage.py` 早于派单；`grep -rn "INSERT\|UPDATE\|DELETE" src/data/realtime/indicators_bridge.py` 空 | ✅ |

---

## 三、判定与产出

V1~V9 全 PASS → 建议 PM 结案；任一 FAIL → 退回开发。产出 `复核报告-DS-DEV-009-测试质量.md`。