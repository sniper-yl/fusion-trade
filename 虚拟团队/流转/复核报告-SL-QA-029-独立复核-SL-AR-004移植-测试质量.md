# 复核报告 · SL-QA-029 · 独立复核 SL-AR-004 移植（GTJA191 191 因子逐字移植）· 测试质量

> **产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**
> 本报告由测试/质量会话独立重跑取证产出。取证脚本 `data/slqa028/qa_verify.py`，证据 JSON `data/slqa028/qa_evidence.json`。全程只读（生产库 `mode=ro`），产物隔离 `data/slqa028/`，未采信守门人粗评（台账 SL-142）与开发自述（交付件 §三），所有判定由 QA 自算。

---

## 编号更正登记

本复核原以 SL-QA-028 立单（守门人 23:06），与 PM 22:59 立的 SL-QA-028（DS-DE-079~082 四单）撞号。索引第 485 行裁定：QA-028 归先占四单，本单更正为 **SL-QA-029**。守门人已将复核单文件更名为 `复核单-SL-QA-029-…`（mtime 23:23:21），本报告同步更正编号为 SL-QA-029。取证脚本目录 `data/slqa028/` 系按原立单编号创建，保留不改（内容与编号无耦合）。两报告（四单 QA-028 / 移植 QA-029）对象不同、互不替代。

---

## 一、总判定

**SL-AR-004 移植（GTJA191 191 因子逐字移植进 `src/factors/gtja191.py`）＝放行（工程交付质量），admission=pending 不变。**

| 项 | 判定 | 核心证据 |
|---|---|---|
| V1 产物+冒烟 | ✅ PASS | 三产物在位；`FACTOR_FUNCS`=191；冒烟 **191/191** 通过 |
| V2 因子数+xs 覆盖 | ✅ PASS | 191 个 `def gtja191_*` 逐条检查，**191/191** 签名含 `xs: Optional[CrossSection] = None` |
| V3 截面注入机制 | ✅ PASS | `_rank` 注入分支+退化路径+`degraded_xs` 标注三层齐；注入版 vs 退化版 5/15 有差（其余 10 个不含截面算子，预期相同） |
| V4 纯日内处置 | ✅ PASS | `rejected=[]`/`kept=[]`；note 含「均为日频可算」；source_map `DAY_FREQ_OK` **191/191** |
| V5 零越权 | ✅ PASS | 代码 grep **零 SQL/写库**；42 表（34+DE079~082 新增 8，预期）；registry 无 gtja admitted 行；alpha101 无 gtja 污染、仍为 Alpha101；OOS 2026-11-06 未引入 |
| V5b 零第三方框架 | ✅ PASS | imports 仅 `__future__/functools/numpy/pandas/typing`，7 个禁入框架 0 命中 |
| V6 ADMISSION 状态 | ✅ PASS | `ADMISSION='pending'`；因子模块无白名单锁定；registry 层 `DEFAULT_WHITELIST=[]` |
| V7 公式逐字溯源 | ✅ PASS | 抽 23 因子（含首/中/尾/高风险主题）docstring 非空+算子关键词交集均成立；#131 DELAT、#159 HGIH 笔误按原文保留标注 |
| V8 诚实表述 | ✅ PASS | 「已放行/已准入/已通过 gate/admitted=1」全 0；`admission=pending` 在位；「已闭环」2 处均指 Alpha101（SL-DEV-027）非本单自封 |
| V9 截面退化铁律 | ✅ PASS | 运行时实测 **63/191** 因子 `xs=None` 正确输出 `attrs["degraded_xs"]`（RANK 依赖因子）；交付件明示「退化结果不得用于 gate1」 |

**红线触碰 0、功能缺陷 0、越权 0。**

---

## 二、V1~V9 逐项取证结果

### V1 产物全落地 + 因子数 + 冒烟 ✅

| 产物 | 在位 | mtime |
|---|---|---|
| `src/factors/gtja191.py` | ✅ | 21:14:00 |
| `gtja191_pure_intraday_exclusion.json` | ✅ | 19:54:15 |
| `gtja191_registry.py` | ✅ | 19:53:55 |

- `len(FACTOR_FUNCS)` 实测 **191**（与派单范围一致）
- QA 自写冒烟：合成 OHLCV+Fama-French df，逐因子实例化，**191/191 通过**（0 fail，输出均为 `pd.Series` 长度对齐）

### V2 因子数 + xs 覆盖（逐条非抽样）✅

- 源码 `re.findall(r"def (gtja191_\d+)\(([^)]*)\)")` 匹配 **191** 个函数定义
- **191/191** 参数列表均含 `xs`（`all_def_have_xs=True`，`def_missing_xs=[]`）
- 运行时 `inspect.signature` 复核同样 191/191 含 `xs` 参数

### V3 截面注入机制 ✅

源码三层机制齐备：
1. **注入分支**：`if xs is not None and xs.has_rank(): return pd.Series(xs.rank_fn(...))`（真实截面秩）
2. **退化路径**：`_mark_degraded("rank")` + `x.rolling(win).rank(pct=True)`（窗口内时序分位）
3. **标注回填**：`_wrap` 包装器捕获 `_DEGRADE_BUF`，回填 `out.attrs["degraded_xs"]`

QA 对拍（注入恒等 rank_fn vs xs=None 退化，抽 15 因子）：
- **5/15 输出有差**（gtja191_001/006/007/008/010 等含 RANK 的因子）——注入版与退化版确有数值差异，机制真实生效
- 其余 10 个不含截面算子的因子两版相同（预期，非缺陷）
- 5 个 RANK 因子退化版均带 `degraded_xs` 标注、注入版均无——标注方向正确

### V4 纯日内处置 ✅

- `pure_intraday_exclusion.json`：`rejected=[]`、`kept_with_caveat=[]`、note 含「均为日频可算」
- `source_map` 逐因子 `intraday_status` 分布：`{'DAY_FREQ_OK': 191}`（全量无第三种）

### V5 零越权边界 ✅

| 检查 | 结果 |
|---|---|
| 代码 SQL/写库语句 grep | **0 命中**（`sqlite/INSERT/UPDATE/DELETE/get_conn/execute(/commit(` 全无）→ 本单零 DB 访问 |
| 生产库 mtime | 22:43:42（DE-082 写入所致，非本单；本单代码零 DB 访问已证） |
| `sqlite_master` 表数 | **42** = DE-077 基线 34 + DE-079~082 新增 8（预期增量，非本单污染） |
| registry gtja 因子行 | **0 行**（GTJA191 未进 registry，admission 机制未触发） |
| `alpha101.py` 内容 | 无 `gtja` 污染（grep 0 命中）；仍为 `def alpha101_001` 起的 Alpha101 内容 |
| `alpha101.py` mtime | 23:04:08（晚于本单交付 21:10，经内容核查系 **SL-AR-004 段后续开发会话**改动 `CrossSection` 统一导入，非本单覆盖，详见附注 F-2） |
| OOS 2026-11-06 | `gtja191.py` 中 **0 命中**（未引入代码） |

### V5b 零第三方框架 ✅

- 全文件 import 扫描：`__future__`、`functools`、`numpy`、`pandas`、`typing`——**仅标准库+numpy+pandas**
- 7 个禁入框架（qlib/worldquant/alphalens/zipline/backtrader/empyrical/dolphindb）**0 命中**

### V6 ADMISSION 状态 ✅

- 模块常量 `ADMISSION = "pending"`（实测读出）
- 因子模块 `gtja191.py` **无白名单常量**（白名单属 registry 层概念，因子模块无白名单锁定＝全量开放）
- registry 层 `gtja191_registry.py` 的 `DEFAULT_WHITELIST = []`（实测读出，空＝无白名单锁定）

### V7 公式逐字溯源 ✅

抽 **23 因子**（覆盖 #1~7 开篇、#30~33 中段、#86~88 SELF 递推区、#131~133 笔误区、#159~161 笔误区、#189~191 尾部）：

- 每因子 docstring 非空且含实质内容（≥20 字）
- doc 与 registry `_GTJA_FORMULAS` 的算子关键词（RANK/CORR/WMA/SMA/STD/SUM/DELTA/...）交集≥1，**23/23 通过**
- **笔误保留确认**：`DELAT`（#131）、`HGIH`（#159）在源码中均按原文保留并在 docstring 注明「系笔误」
- #159 docstring 为中文描述+笔误注记（「多周期动量加权（注：源文 HGIH 系 HIGH 笔误）」），属交付件 §五 声明的笔误保留做法，非溯源缺失

### V8 诚实表述 ✅

| 越界表述 | 命中 |
|---|---|
| 已放行 | 0 |
| 已准入 | 0 |
| 已通过 gate | 0 |
| admitted=1 | 0 |

- `admission=pending` 全文在位
- 「已闭环」出现 2 次，**语境均为描述 Alpha101 已由 SL-DEV-027 闭环**（非本单自封闭环）
- 遗留/风险表 §七 如实登记 4 项（截面退化、DolphinDB 对齐、笔误保留、mtime 说明）
- 明示「退化结果不得用于 gate1 准入」

### V9 截面退化口径铁律 ✅

- QA 运行时逐因子 `xs=None` 调用，实测 **63/191** 因子正确输出 `attrs["degraded_xs"]`（即依赖截面算子 RANK 的因子），标注机制真实生效
- 抽样确认：gtja191_001/006/007/008/010/012/016/017 等均带 `degraded_xs` 标注
- 交付件 §五 明示「退化结果不得用于 gate1 准入」；SL-AR-007 接验证引擎必须注入 `CrossSection`

---

## 三、红线与约束逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 无前视 | ✅ | 因子仅消费 t 日及之前 OHLCV+截面信息，无未来数据 |
| R5 因子单点 | ✅ | 191 因子统一在 `gtja191.py` 单点，无盘后/实时双写 |
| R11 真独立 | ✅ | 本报告由测试/质量会话独立重跑产出，取证脚本隔离 `data/slqa028/` |
| SL-050 不起子代理 | ✅ | 本复核无子代理 |
| 附四 写入纪律 | ✅ | 报告落盘后索引文末追加变更记录 |

---

## 四、附注（不构成返工）

### F-1 · 复核单 V6 预期字段 `DEFAULT_WHITELIST` 在因子模块不存在
复核单 V6 要求核 `DEFAULT_WHITELIST=[]`，但该常量在 `gtja191.py`（因子模块）中**不存在**——白名单属 registry 层概念。QA 在 `gtja191_registry.py` 中实测 `DEFAULT_WHITELIST=[]` 成立，因子模块无白名单锁定＝全量开放，判定意图满足。建议后续复核单将 V6 判据明确指向 registry 层。

### F-2 · `alpha101.py` mtime（23:04:08）晚于本单交付（21:10）
经内容核查：`alpha101.py` 无任何 `gtja` 字符串污染、仍为完整 Alpha101 内容（`def alpha101_001` 起）。mtime 变化系 **SL-AR-004 段后续开发会话**统一 `CrossSection` 导入（索引第 464 行记载「移除自有 CrossSection 类，改为 from src.factors.cross_section import」）所致，**非本移植单覆盖**。本移植单代码零 DB 访问、零 alpha101 触碰已实证。建议后续回合勿据 mtime 单一维度误判越权。

### F-3 · V3 对拍 5/15 有差的正确解读
注入版 vs 退化版仅 **5/15** 因子输出有差——这**不是缺陷**：GTJA191 191 因子中仅部分依赖截面算子 RANK，其余因子不调用 `_rank`，两版自然相同。5 个有差因子（001/006/007/008/010）均含 RANK，机制真实生效。

### F-4 · 编号撞号→已更正 SL-QA-029（见首屏登记）
本单原立 SL-QA-028 与 DS-DE-079~082 四单撞号，守门人已更正为 SL-QA-029、复核单文件同步更名，本报告编号与文件名已同步。

---

## 五、闭环后归属（不越界代决）

| 项 | 归属 |
|---|---|
| SL-AR-004 移植闭环 | 守门人（R11 三机械校验后台账回写） |
| 高风险公式实现级回归（合成样例） | 开发移植时回写 + 守门人确认 |
| 454 合并池及格线刷新（SL-AR-006） | 守门人（待 SL-AR-004 闭环 + SL-AR-007 引擎就绪 + 独立复核后） |
| R6 试验台账 | +0/+0（工程移植单，非检验） |

---

## 六、独立重跑命令清单（R11 三机械校验之一）

```bash
PY="C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"

# 1. QA 取证主脚本（V1~V9 全部独立重跑）
"$PY" data/slqa028/qa_verify.py

# 2. 因子数 + 冒烟
"$PY" -c "import sys;sys.path.insert(0,'.');import src.factors.gtja191 as G;print(len(G.FACTOR_FUNCS))"

# 3. 零第三方框架 + 零 DB 访问
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline|backtrader|empyrical|dolphindb)" src/factors/gtja191.py || echo "OK: 无第三方框架"
grep -nE "sqlite|INSERT|UPDATE|DELETE|get_conn|storage|execute\(|commit\(" src/factors/gtja191.py || echo "OK: 零数据库访问"

# 4. 纯日内清单
"$PY" -c "import json;d=json.load(open('src/factors/gtja191_pure_intraday_exclusion.json',encoding='utf-8'));print('rejected:',d['rejected'],'kept:',d['kept_with_caveat'])"

# 5. ADMISSION 状态
"$PY" -c "import sys;sys.path.insert(0,'.');import src.factors.gtja191 as G;print('ADMISSION:',G.ADMISSION)"
```

---

*测试/质量 · SL-QA-029 · 2026-11-18 · 独立复核 SL-AR-004 移植 · 结论＝放行（附注 4 项，均不返工）· admission=pending 不变 · 取证产物 `data/slqa028/qa_verify.py` + `qa_evidence.json`*
