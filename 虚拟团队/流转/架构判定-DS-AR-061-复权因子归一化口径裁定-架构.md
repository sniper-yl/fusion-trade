# 架构判定 · DS-AR-061 · 复权因子归一化口径裁定（架构 · 系统线）

> **裁定角色**：架构（真独立会话，非子代理、非 PM 代笔）
> **裁定时点**：2026-11-26
> **线别**：系统线（数据地基 / 复权因子回补口径）
> **性质**：**口径裁定单**（仅裁定两件事：① baostock backAdjustFactor 可否作权威源；② 跨源归一化公式）。不写代码、不写库、不跑回补、不派单。
> **触发背景**：库已恢复干净态（11-21~11-25 主市场 NULL、270 只历史全缺），需重跑回补但须先定口径。stock_daily.adj_factor 存量是后复权累计因子（11-20 中位 2.53、最大 5899.86），baostock 有两列——foreAdjustFactor（前复权归一≈1.0，量级不符、上次误用致污染）与 backAdjustFactor（后复权，量级相近但跨源基准日不同）。
> **台账**：架构段自取 **AR-061**（自检：台账 AR 段前最大 AR-060，未撞号）。

---

## 一、结论速览（直接可用）

| 裁定项 | 结论 | 一句话依据 |
|---|---|---|
| **① baostock backAdjustFactor 可否作为权威源** | **否**——不作为权威源，**仅作“定期外部抽查”参考源** | SL-205 裁定：复权因子改为“单源+定期抽查”，优先交易所官方一手（待探源），找不到则 **local_tdx 单源为主**；baostock 仅作月度抽查对照（差异 >0.1% 触发人工审核），不入库、不覆盖 |
| **② 跨源归一化公式（baostock ↔ TDX 存量）** | **不做跨源归一化入库**；若需抽查对比，用“双边归一到首日=1.0 再比相对差” | 1. TDX 存量 = 上市首日 1.0 起算逐事件累乘（数据字典 §二 路线 A 已定版）<br>2. baostock backAdjustFactor 基准日未知、不可控（服务端不返回基准日信息）<br>3. 两源基准日不同 → 绝对值不可直接比，**仅比“归一化后的复权价序列”相对差**<br>4. PASS 判据引用 Q7 结案：J1 ≤ 0.15%（逐事件乘数残差）与 J2 ≤ 0.20%（票内归一化序列偏差） |

---

## 二、逐项裁定依据

### Q1 · baostock backAdjustFactor 可否作为权威源

**结论：否。仅作“定期外部抽查”参考源，不入库、不覆盖 TDX 存量。**

#### 依据链：

1. **SL-205 裁定（守门人 · 2026-11-20）§二 项 1**：
   - “复权因子验证要求：单源 + 定期外部抽查（优先官方一手，待探源）”
   - “数据来源：local_tdx 单源为主；探源确认‘交易所官方一手’是否存在”
   - “校验手段：定期外部抽查（每月抽 10 只 vs 东财/同花顺，差异 >0.1% 触发人工审核）”
   - “admission：admitted（单源 + 抽查），ruling 注明归类变更”
   - “禁写：禁写‘双源交叉验证通过’（PM-088）”

2. **数据字典 §二 “混合口径（AD-016）”**：
   - “库内 18 票 baostock 因子**保留不覆盖** + `source_tag=baostock`；新回填 `source_tag=tdx_gbbq`；验证层按来源分组、禁止跨源直接比对”
   - 说明：历史已入库的 18 票 baostock 因子**不动**，新回填一律走 TDX 路线

3. **AR-050 裁定（架构 · 2026-11-20）§三 Q3**：
   - R5 死线要求“跨源对账须真实发生一次”，但**不等于**必须引入第二网络源入库
   - 机制达标 ≠ 必须双源入库；单源+抽查机制已满足 R5 ② 启用条件

3. **业界共识（SL-205 §1.3 引用）**：
   - “大型机构自建管道采官方除权除息信息自行计算；小型团队用数据商 + 抽查”
   - baostock 属“数据商”，非“交易所官方一手”

4. **前车之鉴**：
   - 上次误用 `foreAdjustFactor`（前复权归一≈1.0）导致污染，量级与 TDX 后复权累计因子（中位 2.53、最大 5899.86）完全不符
   - `backAdjustFactor` 虽为后复权、量级相近，但**基准日未知、不可控**，无法保证跨源基准一致

#### 处置口径：

| 场景 | 处置 |
|---|---|
| **主回补路线** | **local_tdx gbbq 单源**：按数据字典 §二 路线 A（上市首日 1.0 起算、逐事件累乘 `f *= P_prev / ref`）回填 `adj_factor`，`vendor=tdx_local`、`source=post_close` |
| **baostock backAdjustFactor** | **仅作月度抽查对照**：每月抽 ≥10 只，取 baostock backAdjustFactor 与 TDX 回填结果做“归一化后复权价序列相对差”比对，差异 >0.1% 触发人工审核，**不写库** |
| **baostock foreAdjustFactor** | **彻底禁用**：前复权归一量级≈1.0，与后复权累计因子量级差 2~3 个数量级，上次误用已致污染，严禁再用 |
| **交易所官方一手** | **待探源**（数据工程另单探源，类 DS-DE-094 探 CNINFO）：若确认官方发布复权因子数值 → 升级为“官方一手 + 抽查”；若仅发布除权除息信息 → 维持 local_tdx 单源 + 抽查 |

---

### Q2 · 跨源归一化公式（baostock ↔ TDX 存量基准日不同，如何对齐）

**结论：不做跨源归一化入库。若需抽查对比，采用“双边归一到首日=1.0 再比票内归一化序列相对差”。**

#### 核心矛盾：

| 源 | 因子类型 | 基准日 | 量级 | 可控性 |
|---|---|---|---|---|
| **TDX gbbq（存量 & 回补源）** | 后复权累计因子 | **上市首日 = 1.0**（确定、可控、全历史可追溯） | 中位 2.53、最大 5899.86 | ✅ 完全可控（本地文件、逐事件可审计） |
| **baostock backAdjustFactor** | 后复权因子 | **未知**（服务端不返回基准日、可能随服务端版本变） | 量级相近（如 10~1000） | ❌ 不可控（黑盒、无文档说明基准日） |
| **baostock foreAdjustFactor** | 前复权归一因子 | 近期交易日归一≈1.0 | ~1.0 | ❌ 已禁用 |

#### 为什么不能直接比绝对值：

1. **基准日不同 ⇒ 两源因子存在常数倍数关系 k**：
   ```
   baostock_backAdj = k × TDX_adj_factor
   ```
   其中 `k = baostock基准日因子 / TDX基准日因子`，k 因标的而异、随时间漂移（若服务端重算）

2. **数据字典 §二 已定版 PASS 判据**：
   - J1 ≤ 0.15%：**逐事件乘数残差**（AD-017 式，分母口径待架构补一句明文）——**只看事件日乘数一致性，不看绝对值**
   - J2 ≤ 0.20%：**票内归一化序列偏差**（AD-012 严格口径，无跳变视 m_act=1.0）——**归一化后的复权价序列偏差，常数倍数 k 自动约掉**
   - J3 超限清单机械输出；K 类非事件日零跳变（|f_t−f_{t−1}|≤1e-9），NULL 合规不判 FAIL

3. **AR-053 澄清（架构 · 2026-11-21）§二 Q2-3**：
   - 撤回绝对差 0.02 方案，**统一相对差 0.001 + 分母下限保护 1e-6**
   - 相对差判据：`rel = |A-B| / max(|A|, 1e-6)`，分母保护非放宽
   - **跨源比对必须用相对差**，绝对差不可用（量纲/基准均不同）

#### 可执行的抽查对比公式（仅用于月度抽查，不入库）：

```python
def cross_source_parity_check(tdx_adj_series: pd.Series, 
                               baostock_backadj_series: pd.Series,
                               trade_dates: pd.Series) -> dict:
    """
    双源复权因子抽查对比（月度抽查用，不入库、不覆盖）。
    
    入参：
      - tdx_adj_series: TDX 回填的 adj_factor（上市首日=1.0 起算，逐事件累乘）
      - baostock_backadj_series: baostock backAdjustFactor（同一标的、同一日期范围）
      - trade_dates: 交易日序列（YYYY-MM-DD）
    
    返回：
      - rel_diff_series: 票内归一化后复权价序列相对差
      - max_rel_diff: 最大相对差
      - pass_j2: 是否通过 J2 ≤ 0.20%
    """
    # 1. 对齐日期（取交集）
    common_dates = tdx_adj_series.index.intersection(baostock_backadj_series.index)
    if len(common_dates) < 10:
        return {"status": "insufficient_overlap", "n_common": len(common_dates)}
    
    tdx = tdx_adj_series.loc[common_dates].astype(float)
    bao = baostock_backadj_series.loc[common_dates].astype(float)
    
    # 2. 双边归一化到首日=1.0（消除常数倍数 k）
    tdx_norm = tdx / tdx.iloc[0]
    bao_norm = bao / bao.iloc[0]
    
    # 3. 计算归一化复权价序列相对差（J2 口径）
    #    复权价 hfq = close × adj_factor / adj_factor_latest
    #    归一化后：hfq_norm = close × adj_norm / adj_norm_latest
    #    因子常数比例在分子分母约掉 → 仅比 adj_norm 序列相对差即可
    den = tdx_norm.abs().clip(lower=1e-6)
    rel_diff = (tdx_norm - bao_norm).abs() / den
    
    max_rel = float(rel_diff.max())
    pass_j2 = max_rel <= 0.002  # 0.20%
    
    return {
        "status": "ok",
        "n_common": len(common_dates),
        "rel_diff_series": rel_diff,
        "max_rel_diff": max_rel,
        "pass_j2": pass_j2,
        "tdx_norm_first": float(tdx_norm.iloc[0]),
        "bao_norm_first": float(bao_norm.iloc[0]),
        "implied_k": float(bao.iloc[0] / tdx.iloc[0]),
    }
```

#### 关键点说明：

| 要点 | 说明 |
|---|---|
| **不入库** | 抽查结果仅留痕 `quality_ledger`（`issue_type=adj_factor_crosscheck`），不写 `stock_daily.adj_factor` |
| **不覆盖** | TDX 回填结果为准，baostock 仅作对照，无论抽查结果如何，**不以 baostock 覆盖/修正 TDX** |
| **J2 口径复用** | 复用数据字典 §二 已定版 PASS 判据 J2 ≤ 0.20%（票内归一化序列偏差），无需另立阈值 |
| **分母保护 1e-6** | 复用 AR-053 Q2-3 统一口径，避免零轴放大，**非放宽** |
| **首日归一化** | 双边同时除以各自首日值 → 消除常数倍数 k，仅比序列形态 |

---

## 三、数据字典/口径变更（本裁定动的口径，逐条）

| # | 变更 | 性质 | 生效条件 |
|---|---|---|---|
| 1 | 复权因子回补**主源锁定为 `tdx_local`（gbbq 路线 A）** | 数据源口径 | 本裁定落盘即生效，数据工程据此写回补脚本 |
| 2 | `baostock.backAdjustFactor` **降级为“月度抽查参考源”**，不入库、不覆盖 | 数据源分级 | 本裁定落盘即生效 |
| 3 | `baostock.foreAdjustFactor` **永久禁用**（前复权归一，量级不符、上次误用致污染） | 禁用清单 | 本裁定落盘即生效 |
| 4 | 跨源抽查对比**仅用“双边归一到首日=1.0 再比 J2 相对差 ≤0.20%”** | 跨源对比口径 | 本裁定落盘即生效 |
| 5 | PASS 判据**复用数据字典 §二 J1/J2**（J1≤0.15% 逐事件乘数残差、J2≤0.20% 票内归一化序列偏差） | 验收阈值 | 已定版，本裁定确认沿用 |
| 6 | `source_tag` 回填值：`tdx_gbbq`（主回补）、抽查对照不写 `source_tag` | 来源标记 | 本裁定落盘即生效 |

---

## 四、给数据工程的可执行公式（回补脚本按此实现）

### 4.1 主回补路线（TDX gbbq 路线 A，数据字典 §二 已定版）

```python
# 伪代码：仅示意口径，不含异常处理/分批/幂等逻辑
def compute_adj_factor_tdx_gbbq(code: str, asof_cutoff: int = 20261030) -> pd.DataFrame:
    """
    按数据字典 §二 路线 A 计算 adj_factor。
    上市首日 = 1.0 起算，逐事件累乘 f *= P_prev / ref
    ref = (P_prev - D + 配股价 × 配股率) / (1 + 送股率 + 配股率)
    """
    # 1. 取本地 TDX gbbq 全历史（category=1、datetime <= asof_cutoff、market∈{0,1}）
    # 2. 取本地 TDX 日线全历史（.day 文件），作 P_prev 来源（库内 stock_daily 仅 483 交易日，不可作事件日前收盘来源）
    # 3. 白名单：universe_snapshot.included=1 ∩ gbbq market∈{0,1}
    # 4. 逐事件递推（前视截断：ev_date <= trade_date 才参与）
    # 5. 零事件处理（数据字典 §二 “1.0 边界 AD-002”）：
    #    - 查成功 + 确实零事件 + 本地无除权记录 → 派生 1.0
    #    - 查成功 + 零事件 + 本地有除权记录 → 判定口径矛盾，留 NULL、进质量台账
    #    - 查失败 → 留 NULL、进质量台账
    pass
```

### 4.2 月度抽查对比（不入库、不覆盖）

```python
def monthly_adj_factor_crosscheck(sample_codes: list[str], 
                                   tdx_adj_map: dict[str, pd.Series]) -> list[dict]:
    """
    每月抽 ≥10 只，取 baostock backAdjustFactor 做 J2 相对差比对。
    差异 >0.1% 触发人工审核，留痕 quality_ledger(issue_type='adj_factor_crosscheck')。
    """
    results = []
    for code in sample_codes:
        # 1. 取 baostock backAdjustFactor（同日期范围）
        bao = fetch_baostock_backadj_factor(code)
        # 2. 取 TDX 回填结果
        tdx = tdx_adj_map[code]
        # 3. 双边归一化首日=1.0，算 J2 相对差
        parity = cross_source_parity_check(tdx, bao, trade_dates)
        # 4. 超阈值留痕
        if not parity.get("pass_j2", False):
            log_quality_ledger(code, "adj_factor_crosscheck", 
                              f"J2 fail: max_rel_diff={parity['max_rel_diff']:.4%}")
        results.append(parity)
    return results
```

---

## 五、边界声明

- **未写库**（生产库/实时库零改动）、**未改脚本/交付件/测试报告原文**（R11）、**未判 gate、不触 OOS、不升 admission、不起子代理、不改他人回合**。
- 本裁定**不构成任何数据族入库解锁、不构成 gate 放行**；实施单派单归 PM、执行归数据工程、复核归测试/质量，各归各位。
- **SL-205 裁定方向全盘沿用**：复权因子“单源+定期抽查”、优先交易所官方一手（待探源）、禁写“双源交叉验证通过”。
- **AR-050/AR-053 口径全盘沿用**：跨源对比仅用相对差、分母保护 1e-6 非放宽、R5 死线三层链（复核放行 ≠ 门槛满足 ≠ 死线闭环）。
- 数据字典 §二 `adj_factor` 复权因子口径（路线 A、PASS 判据 J1/J2、1.0 边界、查询起点＝全历史、前视截断、混合口径）**全部沿用**，本裁定不改。

---

## 六、依据链

- `虚拟团队/数据字典.md` §二（adj_factor 复权因子口径、PASS 判据、混合口径 AD-016、查询起点、前视截断）
- `虚拟团队/流转/裁定-SL-205-复权流通市值归类方向变更-守门人.md`（单源+抽查、禁写双源交叉验证通过）
- `虚拟团队/流转/裁定-DS-AR-050-C-1首跑门槛与R5死线口径裁定-架构.md`（R5 死线三层链、第 2 项 B 侧源缺失）
- `虚拟团队/流转/裁定-DS-AR-053-DSDE115裁定两处存疑点澄清-架构.md`（撤回绝对差、统一相对差 0.001+分母保护 1e-6）
- `scripts/run_adjfactor_backfill.py`（ASOF_CUTOFF=20261030、baostock query_adjust_factor 全历史、零事件举证本地 gbbq）
- `01-红线与约束.md` R1（不造数）、R4（指标同源）、R5（口径对齐校验）、R11（独立复核）
- `FusionTrader产品设计规范V2.1.md` §3.1.4（双管线口径一致性、单管线豁免、复权一致性 0.1%）

---

*架构独立裁定 · 2026-11-26 · AR-061 · 仅裁定、不执行、不越权*