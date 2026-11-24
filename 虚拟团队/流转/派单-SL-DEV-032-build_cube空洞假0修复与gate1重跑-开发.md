# 派单 · SL-DEV-032 · build_cube 空洞假0 修复与 gate1 重跑（开发）

> **单号**：SL-DEV-032（策略线·开发段，前最大 SL-DEV-031 已占用；032 空闲已核实，全库 grep=0 自证）
> **派发角色**：守门人（策略线）
> **承接角色**：开发（独立执行会话，非子代理）
> **线别**：策略线
> **优先级**：**P0**（阻塞 gate1 整体结论重裁）
> **性质**：**SL-QA-055 FAIL 返工**——`build_cube.py` memmap 未预填 NaN + `finalize_validate.py` 以 isfinite 过滤 → shard 未写入的空洞 cell 默认 0.0 被当真实样本进入截面统计（假值），坐实 R1 违反；须修复后重跑全链

---

## 一、背景：SL-QA-055 FAIL 根因

SL-QA-055 独立复核（`复核报告-SL-QA-055-...md`，FAIL）发现 gate1 重跑的 **cube 组装缺陷**：

| 层 | 机制 | 后果 |
|---|---|---|
| `build_cube.py` L50-52 | `np.lib.format.open_memmap(CUBE, mode="w+", ...)` 建 1.67GB memmap | **无 NaN 预填**，磁盘初值为 0 |
| worker `run_gate1_v2_batched.py` L137-141 | 对每票每因子只写 `finite` 的 cell（NaN 不落键） | 合规（R1 不回看补值） |
| `finalize_validate.py` L122 | `if np.isfinite(fv) and np.isfinite(r)` 取样本 | **0.0 是有限值**，空洞与真 0.0 不可区分 |

**物证**：
- alpha101_054：cube 零 cell 309,428 vs shard 真实 0.0 仅 19,648 → **≈29 万空洞**，其中 **1,759 个假样本**进入统计
- 假样本 fwd 收益均值 16.78%/中位 8.13%，真样本仅 0.86%/0.73%——因子值恒 0 配最高收益，正相关机械放大
- gtja191_171：**24,741 个假样本**（4.0%）
- 全池空洞占样本比：median 0.03%、p90 0.3%、**max 20.1%（alpha101_071）**

**B 口径影响**：alpha101_054 ICIR 0.5177→**0.3353**（G2 FAIL、passed False）；gtja191_171 0.7563→0.6463（六门仍全 True）；gtja191_143 0.5821→**0.3525**（G2 FAIL）

---

## 二、任务内容

### A. 必修（build_cube + finalize_validate）

| 子任务 | 说明 |
|--------|------|
| A1 | `build_cube.py` L50-52 后加 `cube[:] = np.nan`（或改用显式 missing 语义） |
| A2 | worker 对"整票整因子未写入"须留计数日志（关联 V5 的 10 因子归因复核） |
| A3 | 重跑 `build_cube.py` → `finalize_validate.py` → `assemble` |
| A4 | 产出更正后的 `gate1_results_v2.json`（覆盖旧版） |
| A5 | 以真值口径重出 **alpha101_054、gtja191_171、gtja191_143、alpha101_048、gtja191_015** 六门（至少） |

### B. 补验收（派单 §5.3/§5.4）

| 子任务 | 说明 |
|--------|------|
| B1 | §5.3 分市况分组披露：按年度/牛熊/震荡分组，给出 IC 均值/ICIR/通过数（JSON 产物） |
| B2 | §5.4 `factor_validation_results` 落库（含 `cross_section_periods` 实际值）——本轮未落库，须补 |
| B3 | 交付件声明该偏差（§5.3/§5.4 未履行） |

### C. 清理

| 子任务 | 说明 |
|--------|------|
| C1 | JSON `summary.note_G5_G6decay_G7` 旧表述随重跑清除 |
| C2 | 交付件 R7 更正段与新 JSON 一致（R7 只增不改） |

---

## 三、验收口径

| 项 | 标准 |
|----|------|
| V1 | `build_cube.py` 建后预填 NaN、空洞 cell 为 NaN 非 0 |
| V2 | worker 留计数日志（每因子未写入的整票整因子计数） |
| V3 | 重跑 `gate1_results_v2.json` 以真值口径（无空洞假0）产出 |
| V4 | 边界 5 因子（054/171/143/048/015）六门以真值口径重出 |
| V5 | §5.3 分市况分组披露产出（或守门人裁定豁免并登记） |
| V6 | §5.4 `factor_validation_results` 落库（含 cross_section_periods） |
| V7 | JSON `summary.note_G5_G6decay_G7` 旧表述清除 |
| V8 | 零越权：生产库 md5 仅新表变化、src/ 未改、OOS 未传入 |
| V9 | R11 时序（交付 mtime > 派单 mtime） |
| V10 | 三个必答声明在位 |

---

## 四、边界与禁令

- ❌ 不写生产库业务表（`factor_validation_results` 是唯一例外、按 §5.4 补落库）
- ❌ 不改 src/factors/
- ❌ 不判 gate/admitted（归守门人 Bonferroni 复裁）
- ❌ 不触 OOS/样本外
- ❌ 不起子代理
- ❌ 不创建复核报告（R11）
- ❌ 禁造数（R1）
- ❌ 禁写"双源交叉验证通过"（PM-088）
- ✅ 仅在 `data/sl-dev029/` 修正产物

---

## 五、三必答声明

1. **数据口径**：HORIZON=5（SL-DEV-029 原口径）、IS 200 期、OOS 未传入、Bonferroni m=454 α=0.000110
2. **指标来源**：复用 `src/factors/validation.py::validate_factor_cross_sectional`（SL-DEV-023 口径）
3. **未成交/未执行记录**：无信号、无回测、无写库

---

## 六、编号核实

- SL-DEV 段前最大 SL-DEV-031 → 本单 SL-DEV-032（grep=0 自证）

---

## 七、依据

- `SL-QA-055` FAIL 复核报告 §六 返工建议（1~4 项）
- `SL-QA-056` PASS_WITH_CAVEAT（C-1 cube 空洞传染、C-2 fwd20 未复权）
- 守门人 gate 单 SL-DEV-029/030 重裁（alpha101_054/171/143 均需以真值口径重出）
- `01-红线与约束.md` R1/R3/R6/R7/R11、PM-088

---

## 八、提示词

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行（附二：提示词只在会话正文给、不写进任务单文件）