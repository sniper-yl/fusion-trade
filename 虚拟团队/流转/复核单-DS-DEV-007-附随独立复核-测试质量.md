# 复核单 · DS-DEV-007 · S9 实时行情实施（TR-001 首批）· 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应派单**：`派单-DS-DEV-007-S9实时行情实施-开发.md`（mtime 2026-11-17 14:56:55）
> **复核对象**：`交付-DS-DEV-007-S9实时行情实施-开发.md`（开发，mtime 2026-11-17 16:01:58）
> **性质**：S9 实施单复核——验「TR-001 首批真实现、契约条款逐条落实、五项验收达标、零越界」；**不重新设计、不判 gate**
> **R11**：本报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

只读复核：不改交付件、不改 `src/`、不写生产库、不判准入/gate、不触样本外；核验仅读代码/测试/文档/配置。允许运行测试套件（`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`，测试库非生产库）。

---

## 二、V1~V6 逐项复核（独立取证）

### V1 TR-001 首批真实现（逐模块读码）
| 模块 | 独立取证 | 判定标准 |
|---|---|---|
| `src/data/realtime/quote.py` | 读码 | L1 字段（最新价/涨跌幅/成交量/成交额）+ L3 一档盘口（买一/卖一价量）+ source 三值 |
| `src/data/realtime/freshness.py` | 读码 + 跑测试 | ≤3 秒新鲜阈值 / ≤60 秒降级阈值 / 交易时段感知 |
| `src/data/realtime/degradation.py` | 读码 + 跑测试 | L0→L1→L2 三级降级状态机、显式告知、防混填（N-5） |
| `src/data/realtime/transport.py` | 读码 + 跑测试 | trust_env 铁律（DS-AR-033/DS-AR-006 §1.3）、调度、全不可用降级 |
| `src/data/realtime/service.py` | 读码 | TR-001 首批入口、L2/L4 接口位**留置不实装**（本单边界） |

### V2 契约/边界遵守
| 项 | 独立取证 | 判定标准 |
|---|---|---|
| L2/L4 不实装 | `grep -rn "tencent.*minute\|TR-002\|TR-003" src/data/realtime/` | 仅接口位/文档注释，无实装逻辑 |
| 不写生产库 | `grep -rn "INSERT\|to_sql\|UPDATE\|DELETE\|commit" src/data/realtime/ --include="*.py"` | 空（纯计算/传输层） |
| 不判 gate / 不触样本外 | 读码 + 交付件 §五 自证 | 无 gate 相关代码、无样本外数据引用 |
| 指标走统一入口 | `grep -rn "from src.indicators" src/data/realtime/` | 有引用则合法；无引用且无指标计算则中性 |

### V3 测试独立复跑
| 项 | 方法 | 判定标准 |
|---|---|---|
| 19 项测试全通过 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` | 19/19 PASS（测试库，非生产库） |
| 测试覆盖核对 | `grep -c "def test_" tests/test_s9_realtime.py` | 与交付声明用例数一致（19） |

### V4 复用组件未改动
| 项 | 方法 | 判定标准 |
|---|---|---|
| `src/parsers/ws_parsers.py` 等被复用文件 | `stat` mtime 对照 DS-DE-068/DS-AR-033 交付时间 | 未在本单时间窗内被改动 |
| `src/indicators/` 未改动 | `stat` mtime 对照 DS-DEV-005/006 | 未在本单时间窗内被改动 |

### V5 R11 三机械校验（报告自证）
①mtime 正序：派单 14:56:55 < 交付 16:01:58 < 本复核单 < 复核报告；②报告首屏署名「产出会话：测试/质量（真独立会话）」；③可复跑证据（测试命令、grep、stat）全列。

### V6 验收五项总判定
①TR-001 L1+L3+新鲜度实现且测试通过 ②N-5 降级显式化（有测试证明不静默）③L2/L4 接口位留置未实装 ④复用组件零改动 ⑤零越界自证。

---

## 三、判定与产出

V1~V6 全 PASS → 建议 PM 结案（L2 实装单、indicators 实时接入另立单）；任一 FAIL → 如实列明、退回开发。产出 `复核报告-DS-DEV-007-测试质量.md`。
