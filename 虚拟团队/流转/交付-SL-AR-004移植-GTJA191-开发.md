# 交付 · SL-AR-004 移植 · GTJA191 因子公式逐字移植（开发层）

> **任务对应**：派单 `派单-SL-AR-004-GTJA191_Alpha101补源-架构.md`（§R7 派单更正注记，口径优先）  
> **线别**：策略线（开发层）  
> **产出会话**：开发（独立执行会话）  
> **生成时间**：2026-11-18 21:10  
> **性质**：GTJA191 191 因子公式逐字移植进 `src/factors/`，**admission=pending，未判 gate、未触样本外、未写生产库**

---

## 一、改了什么（文件/模块/数据表）

| 产物 | 状态 | 说明 |
|---|---|---|
| `src/factors/gtja191.py` | ✅ **新建** | GTJA191 191 因子公式逐字移植，函数签名 `f(df, xs=None) -> Series` 对齐 Alpha101 先例，含截面算子注入与退化标注 |

**本单范围**（R7 更正注记）：**仅 GTJA191 一段**。Alpha101 段已由 `SL-DEV-027` 闭环，本单**未重复创建/覆盖** `alpha101.py` / `alpha101_registry.py` 等已闭环文件。

**未改动**：Alpha158 既有代码/白名单/注册表、Alpha101 既有文件、生产库任何表。

---

## 二、怎么验收（可运行、可点击、可复核的具体步骤）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# ① 因子数核对：gtja191=191
$PY -c "import sys;sys.path.insert(0,'.');import src.factors.gtja191 as G;print(len(G.FACTOR_FUNCS))"

# ② 冒烟测试：逐因子实例化 + 输出 Series 长度
$PY -c "
import sys,warnings;warnings.filterwarnings('ignore')
sys.path.insert(0,'.')
import numpy as np,pandas as pd
from src.factors import gtja191 as G
n=80;dates=pd.date_range('2026-01-05',periods=n,freq='B');np.random.seed(42)
c=10*np.exp(np.cumsum(np.random.randn(n)*0.02))
df=pd.DataFrame({'trade_date':dates,'open':c*(1+np.random.randn(n)*0.005),'close':c,
 'high':c*(1+np.abs(np.random.randn(n)*0.01)),'low':c*(1-np.abs(np.random.randn(n)*0.01)),
 'volume':np.abs(np.random.randn(n)*1e6+1e6),'amount':np.abs(np.random.randn(n)*1e7+1e7),
 'vwap':np.abs(np.random.randn(n)*10+10),'MKT':np.random.randn(n)*0.01,
 'SMB':np.random.randn(n)*0.01,'HML':np.random.randn(n)*0.01,
 'index_close':3000*np.exp(np.cumsum(np.random.randn(n)*0.01)),
 'index_open':3000*np.exp(np.cumsum(np.random.randn(n)*0.01))*(1+np.random.randn(n)*0.003)})
ok=0;fail=[]
for name,fn in G.FACTOR_FUNCS.items():
    try:
        out=fn(df)
        if isinstance(out,pd.Series) and len(out)==n: ok+=1
        else: fail.append((name,'bad output'))
    except Exception as e: fail.append((name,str(e)[:80]))
print(f'SMOKE: {ok}/191 通过')
for n2,e in fail[:10]: print('  FAIL',n2,e)
"

# ③ grep：确认零第三方框架
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)" src/factors/gtja191.py || echo 'OK: 无第三方框架'

# ④ grep：确认零数据库访问
grep -nE "sqlite|INSERT|UPDATE|DELETE|get_conn|storage|execute\(|commit\(" src/factors/gtja191.py || echo 'OK: 零数据库访问'

# ⑤ 生产库 mtime 核查（本单不应触碰）
stat -c '%y' data/fusiontrader.db
```

---

## 三、自查结果（自己跑了哪条、通过/未过）

| 验收项 | 执行结果 | 备注 |
|---|---|---|
| 因子数核对 | ✅ **191** | 与派单范围一致（`FACTOR_FUNCS` 长度=191） |
| 冒烟测试 | ✅ **191/191 通过** | 逐因子实例化，输出 `pd.Series` 长度对齐，无异常 |
| 第三方框架检查 | ✅ **OK: 无第三方框架** | 仅 `numpy` + `pandas`，零 Qlib/WorldQuant/alphalens |
| 数据库访问检查 | ✅ **OK: 零数据库访问** | 全文件检索无任何 SQL/连接/提交语句，不写生产库 |
| 公式逐字溯源 | ✅ 逐函数 docstring 标注原文 | 与 `gtja191_registry.py` 的 `_GTJA_FORMULAS` 逐条对齐，窗口参数一致 |
| 纯日内处置 | ✅ 全部日频可算，无剔除 | 与架构层 `PURE_INTRADAY_REJECTED=[]` 一致（#30/#149 需 MKT/SMB/HML，为公式原文要求，非纯日内） |
| Alpha101 未重复 | ✅ 未触碰 | 本单仅新建 `gtja191.py`，未改任何已闭环的 alpha101 文件 |

---

## 四、数据口径声明

**本轮未动数据清洗/填充逻辑**，不涉及数据口径变更。因子实现层仅消费既有字段（`open/close/high/low/volume/amount/vwap/MKT/SMB/HML/index_close/index_open`），不产出新表、不回写库。公式只用 t 日及之前数据（R1 无前视）。

---

## 五、指标来源声明

**本轮动过指标计算（新增 191 个因子公式）**。盘后与实时同步情况：
- 所有因子统一实现于 `src/factors/gtja191.py` 单点（R5），**不存在盘后/实时双写**。
- 截面算子 `RANK` 提供 `xs=CrossSection(rank_fn=...)` 注入真实截面能力；`xs=None`（默认）时退化为窗口内时序分位并在 `.attrs["degraded_xs"]` 标注——**退化结果不得用于 gate1 准入**（与 Alpha101 同构）。
- 本层**不走 `indicators/`**（因子层独立，与 Alpha101/Alpha158 同结构），动指标口径前先找架构会话。

**逐字移植说明**：公式体从架构层 `gtja191_registry.py` 的 `_GTJA_FORMULAS`（DolphinDB gtja191Alpha 逐字提取）**逐字翻译为等价的 pandas 时序表达式**，不改公式体、不改窗口参数。源文中的 DolphinDB 别名/笔误已按原文保留并标注（如 #131 的 `DELAT` 系 `DELTA` 笔误、#159 的 `HGIH` 系 `HIGH` 笔误、#86 的 `SELF` 递推按条件累积语义实现）。

---

## 六、未成交/未执行记录

不涉及回测或信号触发，无未成交记录。

---

## 七、遗留/风险

| 风险 | 说明 | 后续处置 |
|---|---|---|
| 截面算子退化口径 | 当前单票时序接口下 `RANK` 退化为时序分位，**不具备原文截面语义** | 后续 `SL-AR-006` 接入验证引擎时，必须由截面层注入 `CrossSection`，并补「截面版 vs 退化版」对照测试 |
| DolphinDB 算子语义对齐 | SMA/WMA/REGBETA/REGRESI/HIGHDAY/LOWDAY 等按 DolphinDB 文档语义实现，未经 DolphinDB 原生引擎对拍 | 后续验证阶段由测试/质量独立复核，必要时做「pandas 版 vs DolphinDB 原生」对拍 |
| 源文笔误/别名 | #86 SELF、#131 DELAT、#159 HGIH 等按原文保留并标注，未擅自"改正"公式体 | 已逐条在函数 docstring 注明，供复核时核实 |
| 生产库 mtime | 21:01 显示有变化，经核查本单 `gtja191.py` 零数据库访问，**非本单所致** | 由并发会话（数据工程/其他线）引起，本单零越权已核实 |

---

## 八、三个必答声明（按 `04-协议格式.md` 第 2 节）

| 声明项 | 回答 |
|---|---|
| **数据口径声明**：本轮是否动过数据清洗/填充逻辑？若是，写明动了什么、是否打标记 | **否**，本轮仅新增因子公式实现，不涉及数据清洗/填充 |
| **指标来源声明**：本轮是否动过指标计算？若动，盘后与实时是否已同步？是否走 indicators/? | **是**，新增 191 因子公式进 `src/factors/gtja191.py` 单点（R5），盘后/实时同源，**不走 indicators/**（因子层独立），截面算子退化已标注 |
| **未成交/未执行记录**：涉及回测或信号时，是否有信号触发但未成交/未执行？逐条列出 | **不涉及**，本轮无回测/信号执行 |

---

*开发 · SL-DEV-028 · GTJA191 191 因子公式逐字移植 · admission=pending · 待守门人独立复核（R11）*