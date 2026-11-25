# 派单 · SL-DE-128 · 历史债清理：factor_validation_results 1334 行 holding_period NULL→h5 · 数据工程

**派发**：项目经理（守门人，只写脚本+派单，不亲自执行生产库写库）
**派发时间**：2026-11-25 11:0x
**性质**：历史 metadata 标注补全（数据工程执行·真独立会话·非 PM/守门人/开发/架构自兼·非子代理）
**来源**：SL-QA-065 复核 O-1 观察项落地（"历史 1334 行 NULL-period 统一补标"治理待办）

---

## 一、任务背景

`factor_validation_results` 表有 **1334 行 `holding_period=NULL`**（id 1~1334，ts 2026-11-02~11-12），是早期 IS gate1 重跑产物，当时 schema 还没有 holding_period 列、后加列时这批历史行留空。SL-AR-009 双口径并行后，holding_period 成为关键区分字段，这批 NULL 是历史债。

**PM 已取证确认补 h5 的依据（非假设）**：当年 gate1 检验代码 `src/factors/validation.py` 第 103/166 行**硬编码 `_forward_return(df, horizon=5)`** → 这 1334 行全部是 5 天 horizon = **h5 口径**。补 h5 是事实还原。

## 二、任务（数据工程执行）

运行 PM 已写好并 dry-run 验证的脚本，对生产库 commit：

```bash
# 脚本路径（已 dry-run 验证：准确定位 1334 行、指纹机制正常、URI/全表hash 已修）
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe \
  D:/文档/WorkBuddy/FusionTrader/data/slde128/slde128_holding_period_backfill.py --commit
```

- **操作**：`UPDATE factor_validation_results SET holding_period='h5' WHERE holding_period IS NULL`（预期 1334 行）
- **脚本已内置**：DS-DE-008 六步 + AR-063 指纹（备份→副本验证→主库写→fp_before/after 同进程→diff unexpected 一票否决→锚点留痕），全程取证落 `data/slde128/`
- **幂等守卫**：只改 `holding_period IS NULL` 行，重跑不重复

## 三、验收判据（AR-063 新判据）

| 项 | 期望 |
|---|---|
| UPDATE rowcount | 1334 |
| fp_diff changed_tables | 仅 `[factor_validation_results]` |
| fp_diff unexpected | `[]` |
| fp_diff target_changed | True |
| 写后残留 NULL | 0 |
| 写后 h5 总数 | 1338（原 4 + 新 1334）|
| all_pass | true |

## 四、红线（数据工程会话）

- **纯 metadata 标注补全**：只改 `holding_period` 列的 NULL→h5，**不改任何因子数值/icir/gates/passed/judgment/window_end**
- 不改 src/factors、不判 gate/admission、不升 active、不触 OOS 封存、不跨表
- 只读核验 + commit 均须留证；**执行归数据工程真独立会话**（PM/守门人不亲自写生产库）
- 若 dry-run 预检 NULL 行数 ≠ 1334（如已被别人处理），如实登记并停止、报 PM

## 五、交付物

- commit 运行日志 + `slde128_commit_result_*.json` + fp_before/after/diff（脚本自动落 `data/slde128/`）
- 交付件 `虚拟团队/流转/交付-SL-DE-128-历史债清理holding_period补标-数据工程.md`（附验收判据逐项对照）
- 权威台账回合（`虚拟团队/05-台账.md`，DE 段递增自取，勿写根目录小台账）

## 六、闭环路径

```
SL-DE-128 清理（本单，数据工程 commit）
  → 1334 行 holding_period 补齐 h5
  → SL-QA-065 O-1 观察项闭环
  → 与 12-18 OOS 判定无耦合（纯 metadata，下游现算不读此字段）
```

---

*派单 · PM（守门人）派发 · 2026-11-25 · SL-DE-128 · 历史债清理 holding_period NULL→h5（依据 validation.py horizon=5 硬编码取证）· 脚本已 dry-run 验证 · 生产库写库归数据工程执行*
