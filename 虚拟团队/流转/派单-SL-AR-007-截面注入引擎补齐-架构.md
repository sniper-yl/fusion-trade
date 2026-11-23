# 派单 · SL-AR-007 · 截面注入引擎补齐（按日 panel + CrossSection 真实注入 · 架构/开发）

> **派发角色**：守门人（策略线）  
> **承接角色**：架构（独立执行会话，含规范设计与实现；如需分工可另立开发单）  
> **编号**：SL-AR-007（策略线架构段，前最大 SL-AR-005）  
> **优先级**：P0（**SL-AR-005 解锁前置硬门**，阻塞 263 池合并验证）  
> **触发**：SL-AR-005 执行发现截面注入引擎缺失（详见 SL-AR-005 派单 §一.4/V7 + 守门人 SL-141 裁定）  
> **性质**：基建补齐单，**不判 gate、不触样本外、不写生产库**（暂存区 `admission: pending`）  
> **依据链**：`SL-AR-005` 派单 §一.4（截面注入硬门）+ 验收 V7 + 守门人 SL-141 裁定；`SL-AR-003` 复核闭环（SL-136）解锁 SL-AR-005；`01-红线与约束.md` R1/R4/R5/R11。

---

## 一、背景与阻塞（必须读懂再动手）

### 1.1 SL-AR-005 是什么
263 池合并验证（Alpha158 158 + Alpha101/学术4 105 = 263 因子，gate1 六硬门槛 + 合并 BH-FDR，产出追加《基准因子成绩单》）。**SL-AR-003 复核已闭环（SL-136），SL-AR-005 已解锁，正待执行。**

### 1.2 卡在哪里（硬阻塞）
Alpha101 101 因子中，**88 个用到 `rank/scale/indneutralize` 截面算子**（需同日跨票排序/缩放/行业中性化）。  
当前验证引擎 `run_cross_sectional` 只支持逐票循环，逐票无法做「同日跨票」截面 → 这 88 个因子全部退化为时序版（`xs=None` 时 `degraded_xs=['rank']`）。  
**派单 SL-AR-005 §一.4 + 验收 V7 硬门：退化版不得入 263 池、不得判任何门。**  
→ **88 个截面因子若无真实截面引擎，全部 `rejected_degraded_xs`，SL-AR-005 无法产出完整 263 池成绩单。**

### 1.3 需要什么（唯一解）
**按日 panel 截面计算框架 + CrossSection 真实注入**：
- 每个 rebalance 日，构造全部成分股的截面
- `CrossSection(rank_fn=截面百分位秩, scale_fn=截面标准化, indneutralize_fn=截面行业中性化)` 真实注入
- Alpha101 因子在 panel 模式下逐票调用，拿到真实截面算子结果
- `xs=None` 退化版仅作兼容，**不得冒充原公式进入 263 池**

---

## 二、任务范围（架构层职责：规范设计 + 实现）

| 项 | 要求 |
|---|---|
| **CrossSection 数据结构** | 定义 `CrossSection` 类/协议，含 `rank_fn`/`scale_fn`/`indneutralize_fn` 三个可注入函数，支持 `xs=CrossSection(...)` 注入 |
| **panel 计算入口** | 新增 `run_cross_sectional_panel(universe, factors, reb_dates, xs)`：输入 universe 成分股、因子注册表、调仓日期、注入的 `xs`；输出各因子在各调仓日的截面计算结果 |
| **逐票兼容层** | 既有 `run_cross_sectional` 逐票路径保留（`xs=None` 退化），新增 `run_cross_sectional_panel` 按日 panel 路径，**两路并存、互不干扰** |
| **Alpha101/学术4 适配** | `src/factors/alpha101.py` 与 `academic_classic.py` 的截面算子调用点，自动识别 `xs` 注入：`xs` 非空则走 panel 路径，空则走退化路径（`degraded_xs` 标注） |
| **与验证引擎衔接** | `validate_factor_cross_sectional` / `run_cross_sectional` 复用 panel 入口，保持 gate1 六门口径不变（IC/RankIC/ICIR/t/换手/衰减/相关中性） |

---

## 三、硬约束（红线）

| 约束 | 细节 |
|---|---|
| **真实截面注入** | `rank/scale/indneutralize` 在 panel 模式下必须跨票计算（同日所有成分股），**逐票循环不得冒充截面** |
| **退化版隔离** | `xs=None` 产出必须标注 `degraded_xs`，**不得进入 263 池、不得据以判任何门**（V7/§一.4） |
| **零越权** | 生产库 `mode=ro`，**不写生产库、不跑正式 gate1、不判 admitted、不触样本外**（OOS ≤2026-11-06 封存） |
| **口径锁死 SL-AR-003** | universe=`cs_mv_30e_200e_hs_v1`（交易标的池）、HORIZON=5、六门阈值、BH-FDR q≤0.05、**逐字一致** |
| **不改既有因子** | Alpha158/既有注册表/白名单/Alpha101 纯时序因子/学术4 全不动，只补引擎 |
| **零第三方框架** | 不引入 Qlib/WorldQuant/第三方框架，纯 numpy+pandas 实现 |

---

## 四、验收清单（R11 + PM-174 结案三问）

- [ ] **① mtime 正序**：派单 < 交付 < 复核单 < 复核报告
- [ ] **② 首屏署名**：「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」
- [ ] **③ 可复跑证据** ≥5 类命令
- [ ] **V1 引擎落地**：`src/factors/cross_section.py`（CrossSection 定义）、`src/factors/panel_engine.py`（panel 入口）、既有 `alpha101.py`/`validation.py` 适配改动
- [ ] **V2 Alpha101 88 截面因子 panel 模式跑通**：逐因子 `degraded_xs` 为空、输出与退化版逐行有差、gate1 六门正常触发
- [ ] **V3 105 因子全量并入 263 池**：Alpha101 101 + 学术4 4 + Alpha158 158 = 263 行成绩单，BH-FDR 合并池 m=263
- [ ] **V4 零越权**：mode=ro、生产库 mtime 不变、无写库语句、OOS 未触碰
- [ ] **V5 未判 gate/准入、未触样本外**：`admission: pending` 全 263 因子
- [ ] **V6 回归不降**：既有 Alpha158 158 因子 gate1 结果与 SL-AR-003 复核值逐行一致

---

## 五、后续流程

**引擎就绪 + 独立复核放行后**：守门人立即启动 **SL-AR-005**（263 池合并验证），复用本单产出的 panel 引擎跑完整 263 池。

---

## 六、边界

- **不判 gate、不触样本外、不写生产库**（暂存区 `admission: pending`）
- **不改 Alpha158/既有注册表/白名单/Alpha101 纯时序因子/学术4**
- **不创建/修改任何 `复核报告-*.md`（R11）、不起子代理**（PM-174 / PM-196）
- **如需分工开发实现**，架构出规范后由守门人另立 `SL-DEV-xxx` 派单开发；**架构会话可直接实现**（首选）

---

## 七、依据链

- `SL-AR-005` 派单 §一.4（截面注入硬门）+ 验收 V7
- 守门人 SL-141 裁定（2026-11-18 22:0x，「截面注入引擎缺失属架构/开发职责，走选项 A 立单补齐」）
- `SL-AR-003` 复核闭环（SL-136）解锁 SL-AR-005
- `01-红线与约束.md` R1/R4/R5/R11
- `SL-AR-003` 复核报告（SL-QA-026）PASS

---

*守门人派单 · 2026-11-18 22:1x · SL-AR-007 截面注入引擎补齐 · 为 SL-AR-005 解锁 · 架构/开发独立执行、零越权、截面注入硬门、不判 gate*

---

📌 **提示词（给架构，SL-AR-007）**：你是 FusionTrader 的架构会话。请读 `D:\文档\WorkBuddy\FusionTrader\虚拟团队\流转\派单-SL-AR-007-截面注入引擎补齐-架构.md`，**正文 §一.2/§二/§三 必读**——本单核心是补齐「按日 panel 截面注入引擎 + CrossSection 真实注入」，解锁 SL-AR-005 的 88 个 Alpha101 截面因子硬阻塞。交付落 `流转/交付-SL-AR-007-截面注入引擎补齐-架构.md`，台账取架构段最大号+1。如需分工开发实现，完成规范设计后告知守门人立开发单。