# 复签单 · gtja191_171 admission 复签 admitted · 守门人

> **产出会话**：策略线守门人（真独立会话）
> **台账段**：SL-238（守门人段前最大 SL-237 → 238）
> **执行时间**：2026-11-23 19:3x
> **性质**：admission 正式复签（gate1 收敛后）
> **依据链**：SL-237（SL-DEV-032 gate1 重裁、gtja191_171 唯一 admitted）→ SL-005 §5.3（gate1 六门阈值）→ SL-AR-001 §4.2（h5 admitted 与 h20 升 active 分离）
> **硬边界**：只复签 h5 口径 admitted、不升 active（归 SL-AR-001）、不写库、不改 registry（registry 同步归数据工程另单）、不触 OOS/DA-SYS-05、不起子代理

---

## §零 人话版结论

**gtja191_171（外部族因子）正式复签 `admission: admitted`（h5 口径）。**

- gate1 六门全过（IC=0.0521、ICIR=0.6463、|t|>2、换手/衰减/中性全达标）
- Bonferroni m=454、α=0.000110 后唯一 admitted 因子
- **h5 admitted ≠ h20 active**：h20 已由 SL-DEV-030 + SL-QA-056 裁定 FAIL（ICIR=0.472<0.5），升 active 卡死，**归 SL-AR-001 另行评估**，不属本单范围

---

## §一 复签判据

| 判据 | 数值/状态 | 来源 |
|------|-----------|------|
| **gate1 六门** | G1~G7 全 PASS | SL-DEV-032 + SL-QA-060 R11 独立复核 |
| **IC** | +0.0521 | `gate1_results_v2.json` |
| **ICIR** | +0.6463 | 同上 |
| **|t|** | ≥2.0 | 同上 |
| **换手率** | ≤80% | 同上 |
| **IC 衰减** | <0.5 | 同上 |
| **行业中性** | PASS | 同上 |
| **Bonferroni m** | 454 | SL-236 裁定 |
| **α** | 0.000110 | 0.05/454 |
| **admitted 名单** | 1（gtja191_171）| SL-237 gate 单 |

---

## §二 admission 复签

| 字段 | 值 | 说明 |
|------|-----|------|
| **因子代码** | gtja191_171 | 外部族因子（GTJA191 171号）|
| **admission** | **admitted** | **正式复签**（h5 口径）|
| **holding_period** | h5 | 仅 h5 口径 admitted |
| **source** | external | 因子族：external（SL-AR-001 §4.2）|
| **gate1_passed** | true | 六门全过 |
| **h20_status** | FAIL | h20 ICIR=0.472<0.5，**不升 active** |
| **active** | false | 升 active 归 SL-AR-001 §4.2 五步 |
| **备注** | gate1 收敛后正式复签，h5 admitted | 不改 registry（同步归 DE 另单） |

---

## §三 h5 admitted 与 h20 active 的边界

| 概念 | 状态 | 依据 |
|------|------|------|
| **admitted（h5 口径）** | ✅ **true** | gate1 六门全过、Bonferroni 后唯一 admitted |
| **active（h20 口径）** | ❌ **false** | SL-DEV-030 + SL-QA-056：h20 G1/ICIR 跌破 0.5，**不升 active** |
| **SL-AR-001 §4.2** | — | 外部族因子须绑定 h20 升 active，**h5 admitted 只作短线参考** |

**结论**：gtja191_171 **admitted（h5）但不 active（h20）**。权重引擎在 `mode='icir'` 时可消费其 ICIR=0.6463，但系统线主链路（需 active）暂不可用。

---

## §四 后续动作（归各角色）

| 动作 | 归属 | 状态 |
|------|------|------|
| **registry 同步 admitted** | 数据工程（按 DS-DE-008 六步）| ⏳ 待数据工程单独派单 |
| **gtja191_171 h20 升 active 评估** | 守门人/架构（SL-AR-001）| ⏳ 待另行评估（不属本单）|
| **DA-STR-08 admission 推进** | 数据工程（SL-DE-095）| ⏳ 待 westock 历史深度探测结论 |
| **factor_validation_results 落库** | 守门人/架构 | ⏳ 待裁定（SL-237 C-2）|

---

## §五 边界自证

- **不写库/不改 registry**：本单仅出复签结论，registry 同步归数据工程按 DS-DE-008 六步
- **不升 active**：h20 升 active 归 SL-AR-001，本单明确不裁定
- **不越权**：不自行解冻 gate2~6、不自行触 OOS、不改他人回合
- **不触 DA-SYS-05**：SL-189 已解锁，本单不重裁

---

## §六 依据链

- SL-237（SL-DEV-032 gate1 重裁、gtja191_171 唯一 admitted、gate1 收敛）
- SL-236（SL-QA-055/056/057 复核确认、gate 单落盘）
- SL-005 §5.3（gate1 六门固定阈值）
- SL-AR-001 §4.2（外部族因子 h20 升 active 硬约束）
- `01-红线与约束.md` R5/R7/R11
- 台账 PM-088（双源分层）

---

*守门人 · 2026-11-23 19:3x · SL-238 · gtja191_171 admission 复签 admitted（h5 口径）· h20 不升 active · 零写库/未改 registry/未触 OOS/未升 active*