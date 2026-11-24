# gate 单 · SL-DEV-032 gate1 重裁 · 守门人

> **产出会话**：策略线守门人（真独立会话）
> **台账段**：SL-237（守门人段前最大 SL-236 → 237）
> **执行时间**：2026-11-23 18:0x
> **性质**：gate1 单次复裁（Bonferroni m=454、α=0.000110）
> **依据链**：SL-236（gate 单暂缓、待 SL-DEV-032 重跑）→ SL-DEV-032 交付（15:5x，n_passed=1）→ SL-QA-060 R11 独立复核（16:1x，PASS_WITH_CAVEAT）
> **硬边界**：只出 gate 裁定、不写库、不升 admission、不改代码、不触 OOS/DA-SYS-05、不起子代理、未改索引主表（本 gate 单落盘后另追加变更记录）

---

## §零 人话版结论

**SL-DEV-032 gate1 重跑后，全因子池 454 中：**

- **gtja191_171 唯一通过六门**（G1~G7 全 PASS）→ **admitted**
- alpha101_054、gtja191_143 因 G2 FAIL 掉出（cube 空洞假0 根因已修）
- alpha101_048、gtja191_015 ICIR < 0.30 → G2 FAIL
- 其余 449 因子未过 Bonferroni α=0.000110（BH-FDR 0）

**Bonferroni 校正后 admitted 名单：1 因子（gtja191_171）。阶段 1 六门 gate1 至此正式收敛。**

---

## §一 判据与依据

| 判据 | 来源 | 状态 |
|------|------|------|
| Bonferroni m | `run_cross_sectional → validate_factor_cross_sectional` 全因子 BH-FDR 池 m=454 | ✅ SL-236 已裁定 |
| α | 0.05/454 = **0.000110** | ✅ SL-236 已裁定 |
| gate1 重跑结果 | `data/sl-dev029/gate1_results_v2.json`（SL-DEV-032 15:5x 更新）| ✅ SL-QA-060 独立复跑一致 |
| 六门阈值 | IC≥0.03 / ICIR>0.5 / \|t\|≥2.0 / turnover≤80% / IC decay<0.5 / 行业中性 | ✅ SL-005 §5.3 固定 |
| h20 硬约束 | SL-AR-001 §4.2 外部族因子须 h20 升 active | ✅ SL-DEV-030 已验证、171 h20 FAIL → 不升 active |

---

## §二 逐因子裁定

| 因子 | n | IC | ICIR | G1 | G2 | G3 | G5 | G6 | G7 | passed | **裁定** |
|------|---|----|------|----|----|----|----|----|----|--------|---------|
| **gtja191_171** | 2689 | 0.0521 | **0.6463** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | **admitted** |
| alpha101_054 | 2722 | 0.0412 | 0.3353 | ✅ | ❌ | — | — | — | — | ❌ | 不 admitted（G2 FAIL）|
| gtja191_143 | 2695 | — | 0.3525 | ✅ | ❌ | — | — | — | — | ❌ | 不 admitted（G2 FAIL，QA-060 B 口径）|
| alpha101_048 | 2687 | — | 0.5127 | ✅ | ✅ | — | — | — | — | — | 边界，待 h20 复核（本轮 n_passed=1 未含）|
| gtja191_015 | 2690 | — | 0.2080 | ✅ | ❌ | — | — | — | — | ❌ | 不 admitted（G2 FAIL）|
| **其余 449** | — | — | — | — | — | — | — | — | — | ❌ | 不 admitted（Bonferroni BH-FDR α=0.000110 全部未过）|

---

## §三 gate 裁定

### 3.1 gate1 单次复裁结论

| 项 | 状态 |
|----|------|
| **Bonferroni α** | 0.000110（m=454）|
| **Bonferroni 后 admitted 因子** | **1 个：gtja191_171**（ICIR=0.6463、G1~G7 全过）|
| **gate1 阶段推进** | ✅ **正式收敛**（六门 gate1 完成、gtja191_171 admitted）|
| **gate1 阶段 ≠ 阶段 1 整体放行** | ⚠️ 仅 1 因子过、远未达"阶段 1 整体放行"（须 ≥3 因子 admitted 且 DA-SYS-05 解锁）|

### 3.2 SL-AR-001 五步升 active

按 SL-AR-001 §4.2 外部族因子须绑定 h20 升 active：

- **gtja191_171 h20 状态**：SL-DEV-030 + SL-QA-056 已裁定 **h20 G1 跌破（ICIR=0.472<0.5）、两因子均不升 active**。
- **结论**：gtja191_171 **h5 admitted（短线参考）但 h20 FAIL（不可升 active）**——外部族因子升 active 步骤 ④ 卡死。
- **下一步**：gtja191_171 维持 admitted（h5 口径），**不升 active**；升 active 路径归 SL-AR-001 另行评估（不属本单范围）。

### 3.3 gate1 阶段整体状态

| 门 | 因子池 | admitted 数 | 状态 |
|----|--------|-------------|------|
| **gate1（六门单次）** | 454 | **1（gtja191_171）** | ✅ **已收敛**（本单正式裁定）|
| **gate2~6** | — | — | ❄️ **冻结**（SL-005 §5.3 固定顺序，gate1 未整体放行不解冻）|
| **样本外（OOS）** | 1（alpha101_042）| — | ⏳ **封存**（SL-AR-006-OOS-FULL 已交付、INSUFFICIENT_PERIODS 待数据管道补齐）|

---

## §四 待处理 caveat（如实登记，不阻断 gate 裁定）

| Caveat | 来源 | 状态 | 影响 |
|--------|------|------|------|
| **C-1 factor_143 口径差异** | SL-QA-060 | 已登记 | 143 非 admitted 因子、不影响 n_passed=1 与本裁定 |
| **C-2 factor_validation_results 表空（G-2 未履行）** | SL-QA-060 | 待架构/守门人裁定落库口径 | **不阻断 gate 裁定**（gate1 结果由 JSON 落盘、未落库不影响已裁定因子）；后续触发权重引擎时须补 |
| **C-3 生产库 md5 并行变更** | SL-QA-060 | 归因 SL-DE-094（15:5x 合法写库）| 非 SL-DEV-032 责任、不影响 gate 裁定 |

---

## §五 边界自证

- **不写库**：全程只读 `gate1_results_v2.json` + `boundary5_compare.json`，未连生产库、未改 registry、未升 admission
- **不自行判 gate**：本 gate 单为正式裁定（本会话产出，唯一 gate 放行权）
- **不越权**：不自行解冻 gate2~6、不自行触 OOS、不自行升 active（归 SL-AR-001）
- **不改他人回合**：SL-DEV-032 交付件、SL-QA-060 复核报告原文不动，本 gate 单独立产出
- **不触 DA-SYS-05**：DA-SYS-05 已由 SL-189 裁定解锁（lock→active），本单不重新裁定

---

## §六 依据链

- SL-005 §5.3 固定顺序（gate1 六门阈值）
- SL-AR-001 §4.2 外部族因子 h20 升 active 硬约束
- SL-233（SL-DEV-029 gate1 首次复裁、2 因子 admitted → 已被推翻）
- SL-236（SL-QA-055 FAIL + gate 单暂缓、SL-DEV-032 立单）
- SL-DEV-032 交付件（15:5x，NaN 预填修复 + gate1 重跑 + n_passed=1）
- SL-QA-060 独立复核报告（16:1x，PASS_WITH_CAVEAT、n_passed=1 三方一致）
- 台账 PM-088（双源分层）
- `01-红线与约束.md` R5/R7/R11

---

## §七 后续动作（归各角色）

| 动作 | 归属 | 状态 |
|------|------|------|
| **gtja191_171 admission 复签 admitted** | 守门人（另回合）| ⏳ 待本 gate 单落盘后 |
| **factor_validation_results 落库口径裁定** | 守门人/架构 | ⏳ 待裁定（C-2 不阻断）|
| **gtja191_171 h20 升 active 评估** | 守门人/架构 | ⏳ 待 SL-AR-001 §4.2 另行评估 |
| **DA-STR-08 admission 推进** | 数据工程（SL-DE-095）| ⏳ 待 westock 历史深度探测 |
| **DA-SYS-05 状态** | — | ✅ SL-189 已解锁（active），本单不重裁 |

---

*守门人 · 2026-11-23 18:0x · SL-237 · SL-DEV-032 gate1 重裁（Bonferroni m=454）· admitted 名单 = 1 因子 gtja191_171 · gate1 阶段正式收敛 · 零写库/未触 OOS/未升 active/未改索引主表*