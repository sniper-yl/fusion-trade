# 派单 · SL-DE-127 · 双口径落库基建（holding_period 标注 + C2 补录）· 数据工程

**派发**：项目经理（SL-AR-009 双口径裁定生效后）
**时间**：2026-11-24 16:0x
**性质**：落库基建——为双通道转正提供 `holding_period` 标注载体（SL-AR-009 裁决⑤）
**前置**：`架构判定-SL-AR-009`（双口径并行生效）+ `会签单-SL-AR-009-裁决①③④守门人会签`（守门人已会签）

---

## 一、为什么先做这单（转正登记的前置）

SL-AR-009 双口径并行裁定要求：每个因子升 active 时**绑定唯一持有期口径**（h5/h20），注册表与验证记录须携带 `holding_period` 标注。但实测：

| 表 | 现状 | 缺口 |
|---|---|---|
| `custom_factor_registry` | 3 列（name/expr/ts）| **无 holding_period** |
| `factor_validation_results` | 26 列 | **无 holding_period** |

**不加这列，171/040/144 转正升格时没地方写持有期标注** → 双口径无法落库、权重引擎无法按口径过滤。本单是转正执行单（SL-DEV-035）的前置。

## 二、任务项

### 任务① schema 变更：加 holding_period 标注

- `custom_factor_registry` 加 `holding_period` 属性（h5/h20），`factor_validation_results` 加 `holding_period` 列（或等效表内显式标记）
- **验收口径**（架构裁定 §五裁决⑤）：必须有该标注方可落库；混存一行即口径污染
- **schema 变更走 R7 只增不改**：加列不删不改既有列，迁移走 DS-DE-008 六步留痕 + AR-063 指纹（fp_diff 仅目标表、unexpected=[]）

### 任务② C2 补录（新因子验证记录落库）

- 按 SL-237 C-2 口径，把 gate1 已过因子（gtja191_171@h5、040@h20、144@h20）的验证记录补进 `factor_validation_results`
- **每条记录必带 `holding_period`**（h5/h20 分行）
- **`ts` 字段 = 验证真实完成时刻，禁回填**（架构裁定 §五裁决⑤第 2 条 + AR-063 事项②：禁止为"让调权生效"把 ts 回填到调仓日前——R4 前视死线反面教材）

### 任务③ 权重引擎按口径过滤验证

- 验证 `load_icir_from_validation` 能按 `holding_period` 过滤取数（h5 因子与 h20 因子分开取）
- **禁混合加权**（会签硬约束）：验证权重引擎不会把 h5 与 h20 ICIR 放进同一截面加权

## 三、红线

- 不造数：只落真实验证记录，缺失如实登记
- 不改 src/factors 因子逻辑（本单是落库/标注层）
- schema 变更走六步 + 指纹；ts 禁回填
- 不判 gate/admission、不升 active（归 SL-DEV-035 转正执行单）
- 不触 OOS

## 四、交付物

- schema 变更后生产库（两表带 holding_period）+ AR-063 指纹取证
- C2 补录的验证记录（171@h5 / 040@h20 / 144@h20，各带 holding_period、ts 真实）
- 权重引擎按口径过滤验证证据
- 交付件 `流转/交付-SL-DE-127-...md` + 权威台账回合

## 五、闭环

```
本单基建（holding_period 列 + C2 补录）→ 数据工程交付 → 粗评 + R11
  → 解锁 SL-DEV-035 双通道转正执行（升格登记有 holding_period 载体）
```

---

*派单 · PM 派发 · 2026-11-24 · SL-DE-127 · 双口径落库基建（holding_period 标注 + C2 补录 + ts 禁回填）· 转正执行前置*
