# 复核报告 · SL-QA-124 · SL-AR-031 B-1 补正（build_h20 真实现）复测 · 独立复核

**产出会话**：测试/质量（独立会话，不判 gate / 不结案 / 不改索引·台账·复核单·粗评 / 不写库）
**复核对象**：SL-AR-031（索引 #5021）补完交付件 + 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py`（834 行 / sha `3807664b…` / mtime 15:05:45）
**对应 R11 前案**：SL-QA-123（FAIL：B-1 build_h20 无条件零计算桩 + D-1/D-2 登记）→ 架构 AR-081 三项补完 → 守门人 SL-325 亲核 PASS
**复核单**：`虚拟团队/流转/复核单-SL-QA-124-SL-AR-031-B1补正build_h20真实现复测独立复核-测试质量.md`（mtime 15:19:56）
**报告 mtime**：2026-12-18 16:30（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa124/`（13 件，独立于 `data/dsqa123/` 与 `data/slar031/`）

## 一、三层结论

### 第一层 · 事实独立实测

| # | 重点核 | 实测结果 | 证据 |
|---|---|---|---|
| 1 | B-1 补正真实性 | **原桩已闭环，但发现新阻断缺陷** | 探针 A/B/E-1/E-2（见下） |
| 2 | TRIAL 零桩逐字保留 | **PASS** — 四判据字段与锚点逐项一致，冻结证据结构未改 | 探针 C + 锚点 sha 比对 |
| 3 | 锁死判据零改动 | **PASS** — sha `4e6e6c93…95a7` + LOCKED_CONFIG 逐字段一致，篡改 rc=3 | 探针 F + config_sha.txt |
| 4 | fail-closed 不回退 | **PASS** — F1–F5 全 rc=6，含成熟度自检拒绝 | f1–f5_*.txt + f5_confirm_refused.txt |
| 5 | diff 边界 | **PASS** — +224/−17 净 +207=834，删除行仅 TRIAL 参数化 | git diff --no-index |
| 6 | D-1/D-2/D-3 补正核 | **PASS** — 数字全同步；DONE 落点正确但 sessions/ar/ 缺副本（登记项） | 交付件 grep + sessions/ar/ls |

### 第二层 · 判断

**结论：FAIL（打回）**

核心理由（B-1 闭环后的衍生阻断项）：

1. **B-1 原阻断项已闭环**（对应重点核 #1 的事实部分）：`build_h20(df, targets, run_nature)` 的 OFFICIAL 分支确为真实现——逐期按 `targets[reb]["h20"]["status"]=="mature"` 判定，熟则复用 `cross_section_h5(horizon=20)` 真实计算 fwd20 IC/rankIC/p 值 + BH-FDR(0.05)，不熟则 skip 并透传原因。TRIAL 分支冻结证据一字未改。
   - 探针 B（全不熟 OFFICIAL）：3 因子全 skip，零调用 cross_section_h5
   - 探针 E-1（真库 3 成熟期）：`cross_section_h5` 产出真实 fwd20 IC（alpha101_040: -0.0329、gtja191_144: -0.0140）——证明「熟则真算」非桩
   - 探针 E-2（真库 3 成熟期 OFFICIAL）：`cross_section_h5` 调用成功，但六门聚合在 :509 崩溃

2. **但发现新阻断缺陷**（对应重点核 #1 的判断部分）：OFFICIAL 六门聚合引用 `LOCKED_CONFIG["gates"]` 中**不存在**的键：
   - `g["G1_abs_rankic_min"]`（:503）
   - `g["G3_ic_win_ratio_min"]`（:509）
   - `g["G6_rankic_t_min"]`（:511）
   - `g.get("min_gates_pass", 4)`（:514，`.get` 带默认值，不崩溃但语义偏离）
   
   锁死区（:77-84）仅定义 `G1_abs_ic_min / G2_icir_min / G3_abs_t_min / G4_min_valid_periods / G5_bh_fdr_005 / fdr_alpha` 六键。真行使（≥2 期成熟进入聚合分支）直接 `KeyError: 'G3_ic_win_ratio_min'`，崩溃发生在产物写出前。

3. **影响判定**：崩溃在产物写出前 → R3 事实不被消耗（fail-closed），但 **OFFICIAL 入口当天不可用、不可行使**。该缺陷直接影响 #409 OOS 一次性判定权消耗，不满足 PASS_WITH_CAVEAT「登记项不得影响后续行使」。

4. **与 R11 前案对照**：SL-QA-123 FAIL 的 B-1（无条件零桩）已闭环；D-1（交付件 stale sha）已补正；D-2（DONE 缺失）已补正。但 B-1 闭环后衍生出新阻断项，需架构补正 + 重新 R11 复核。

### 第三层 · 建议

1. **架构补正**（对应新阻断项）：将六门聚合门槛键与锁死区 `LOCKED_CONFIG.gates` 定义对齐——要么删除 `G1_abs_rankic_min / G3_ic_win_ratio_min / G6_rankic_t_min` 三键引用（退化为锁死 G1-G5），要么在锁死区补全三键定义并重新计算 sha。补正后需重新 R11 复核。
2. **D-3 外观瑕疵**（不阻断）：`banner print(f"{TASK} · ...")` 中 `TASK="SL-AR-025"`（上一轮 TRIAL 重建遗留常量），应更新为 `"SL-AR-031"`。
3. **D-2 归档登记**（不阻断）：`orchestrator/v1/sessions/ar/` 仍为空目录（DONE 回执无副本），属归档登记项，不阻断 gate。

## 二、逐项证据

### 重点核 #1 · B-1 补正真实性

**A. 成熟/不熟期构造探针（monkeypatch）**

探针构造 3 因子 × 3 再平衡日，混合成熟/不熟状态：

```
alpha101_040: 2026-10-30(不熟)/2026-11-13(不熟)/2026-11-20(熟)
gtja191_144: 2026-10-30(熟)/2026-11-13(不熟)/2026-11-20(不熟)
```

**OFFICIAL 分支行为**：
- 不熟期（4 个）：skip，reason 透传 `fwd_not_mature` / `target_beyond_data_frontier`
- 熟期（2 个）：调用 `cross_section_h5` 真实计算 fwd20 IC

**TRIAL 分支行为**：3 因子全 skip，`valid_periods=0, reason="fwd20_not_mature", gate_eval_scope="TRIAL_ONLY"`

→ B-1 原描述「不熟则 skip 并标注原因、熟则真算」**属实**。

**B. 全不熟 OFFICIAL 探针**

3 因子 × 3 日全不熟 → 全部 skip，零调用 cross_section_h5 → 不触发聚合分支 → 零崩溃。

**C. TRIAL 字段 vs 锚点对齐**

| 字段 | 锚点 `oos_scorecard_full_r.json` | TRIAL stub | 一致 |
|---|---|---|---|
| factor | `gtja191_171` | `gtja191_171` | ✅ |
| horizon | `h20` | `h20` | ✅ |
| valid_periods | `0` | `0` | ✅ |
| status | `skipped` | `skipped` | ✅ |
| reason | `fwd20_not_mature` | `fwd20_not_mature` | ✅ |
| gate_eval_scope | `TRIAL_ONLY` | `TRIAL_ONLY` | ✅ |

结构差异：TRIAL 用 `periods`（list），锚点用 `period_status`（dict）——这是 TRIAL 冻结证据的结构，不视为漂移。

**D. 崩溃探针（内存补四键）**

在 `LOCKED_CONFIG["gates"]` 内存补 `G1_abs_rankic_min / G3_ic_win_ratio_min / G6_rankic_t_min / min_gates_pass` 后，OFFICIAL 六门聚合走通（gates 全 true 输出），证明崩溃点**仅**在键引用，不在计算逻辑。

**E. 真库成熟期探针（最关键）**

用**真库** 2026-11-20（alpha101_040 熟）/ 2026-11-13（gtja191_144 熟）替换内存 period_set，pool 取锁死期集首期 2026-10-30 的 `universe_snapshot`：

- E-1 单期真算：`cross_section_h5` 产出真实 fwd20 IC：
  - alpha101_040 → 2026-12-18: `ic=-0.0329, rankic=-0.0326, p=0.0823`
  - gtja191_144 → 2026-12-11: `ic=-0.0140, rankic=-0.0110, p=0.4642`
- E-2 OFFICIAL build_h20：`cross_section_h5` 调用成功，但六门聚合在 :509 崩溃：
  ```
  KeyError: 'G3_ic_win_ratio_min'
  崩溃位置 run_sl_ar006_oos_full_r.py:509
  代码行: "G3_ic_win_ratio": bool(summary["ic_win_ratio"] >= g["G3_ic_win_ratio_min"]),
  ```

→ **B-1 原桩已闭环**（熟则真算非桩），但 **OFFICIAL 入口当天不可用**（六门聚合 KeyError）。

### 重点核 #2 · TRIAL 零桩逐字保留

- TRIAL 块（:448-461）行为与 SL-QA-123 所测完全一致：`valid_periods=0, status="skipped", reason="fwd20_not_mature", gate_eval_scope="TRIAL_ONLY"`，注释「TRIAL 零桩冻结（证据锚点，一字未改）」在位
- diff 删除 -17 行：仅 TRIAL 硬编码字面量参数化（`fwd20_not_mature` → 通过 `slot.get("reason")` 透传），无判据逻辑改动
- 锚点 sha `869f402a` 未被覆盖（`--verify-manifest` rc=0）

### 重点核 #3 · 锁死判据零改动

- `--print-config-sha` = `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`（与 SL-QA-123 所测一致）
- LOCKED_CONFIG 逐字段：期集 `2026-10-30/11-13/11-20`、因子 `gtja191_171@h5 + alpha101_040/gtja191_144@h20`、六门 `G1_abs_ic_min:0.03 / G2_icir_min:0.5 / G3_abs_t_min:2.0 / G4_min_valid_periods:2 / G5_bh_fdr_005 / fdr_alpha:0.05`、hfq 口径、R3-GUARD — 全与 SL-QA-123 所测一致
- 篡改反例（改 h20 目标日期）：rc=3（R3-GUARD 正常触发）

### 重点核 #4 · fail-closed 不回退

| 探针 | 命令 | rc | 行为 |
|---|---|---|---|
| F1 | `--official`（裸跑） | 6 | STANDBY：未提供 --exercise-date |
| F2 | `--official --exercise-date 2026-12-17` | 6 | 早于窗口地板 2026-12-18 |
| F3 | `--official --exercise-date bad-format` | 6 | 格式非法 |
| F4 | `--official --exercise-date 2026-12-18`（缺 confirm） | 6 | STANDBY：未 --confirm-execute |
| F5 | `--official --exercise-date 2026-12-18 --confirm-execute` | 6 | 含成熟度自检输出（h20 P3 skipped），R3 未消耗，无产物落盘 |

四态全 rc=6 = `EXIT_OFFICIAL_STANDBY`。F5 今日仍被拒（前沿 12-17，P3 h20 skipped → 成熟度硬闸拒绝）。

### 重点核 #5 · diff 边界

- vs `data/slar031/run_sl_ar006_oos_full_r.py.orig`：`+224 / −17`（净 +207），`627 + 207 = 834`
- 删除行（-17）：仅 TRIAL 硬编码字面量参数化，无判据逻辑改动
- 脚本 git 未跟踪（data/ 红线正常）
- 交付件数字：`:13`（627→834, +224-17 net +207）、`:87`（sha `3807664b…`，834 行）、`:116`、`:148` — 全与磁盘真值一致

### 重点核 #6 · D-1/D-2/D-3 补正核

- **D-1**：交付件 :13/:87/:116/:148 数字与磁盘真值一致（834 行 / sha `3807664b`）— **PASS**（SL-QA-123 D-1 stale 已补正）
- **D-2**：DONE 回执落点正确：
  - `orchestrator/v1/state/receipts/DONE_SL-AR-031.md`（stage=dev，字段不规范：缺 `role`/`session`）
  - `orchestrator/v1/tasks/rejected/DONE_SL-AR-031.md`（stage=ar，role=architect，内容规范）
  - 但 `orchestrator/v1/sessions/ar/` 仍为**空目录**（无副本）— 属归档登记项
- **D-3**：`banner print(f"{TASK} · OFFICIAL 正式行使变体入口（SL-AR-031 准备）")` 中 `TASK="SL-AR-025"`（上一轮 TRIAL 重建遗留常量），应更新为 `"SL-AR-031"` — 外观瑕疵

## 三、红线与约束

| 条款 | 内容 | 适用点 |
|---|---|---|
| **R3** (§04 §一) | 策略线不得跳步，不得重复使用样本外数据 | 新阻断项导致 OFFICIAL 入口当天不可用，#409 OOS 判定权无法消耗 |
| **R7** (§04 §二) | 未提交 = 未交付；无实测证据不采信自述 | 所有结论自跑脚本/自写探针得到，不采信架构 AR-081 补记与交付件自述 |
| **R11** (§04 §二) | 角色不得越权代写复核报告 | 测试/质量独立会话，不判 gate / 不结案 / 不改索引·台账·复核单·粗评 / 不写库 |
| **C6** (§04 §三) | R11 独立复核须角色隔离 | 本报告由测试/质量独立会话产出，与 SL-QA-123（同角色不同会话）隔离 |

## 四、登记项（不阻断 gate 的观察）

| # | 登记项 | 定性 |
|---|---|---|
| D-2a | `orchestrator/v1/sessions/ar/` 仍空（DONE 回执无副本） | 归档登记项，不阻断 gate |
| D-2b | receipts/DONE_SL-AR-031.md stage=dev 字段不规范（缺 role/session） | 台账登记项，不阻断 gate |
| D-3 | banner TASK 常量 "SL-AR-025" 应更新为 "SL-AR-031" | 外观瑕疵，不阻断功能与证据链 |

## 五、与 R11 前案对照

| 维度 | SL-QA-123（前案） | SL-QA-124（本单） |
|---|---|---|
| 结论 | FAIL（打回） | FAIL（打回） |
| B-1 | 无条件零桩 → OFFICIAL 缺 h20 判定 | 零桩已移除，熟则真算已实现，但六门聚合 KeyError 阻断行使 |
| D-1 | 交付件 stale sha/行数 | 已补正（834 行 / sha `3807664b`） |
| D-2 | DONE 回执缺失 | 已补正（receipts/ + rejected/ 两处落点） |
| D-3 | — | 新增：sessions/ar/ 缺副本 + banner TASK 残留 |
| 衍生阻断项 | 无 | 六门聚合引用锁死 gates 不存在键（:503/509/511） |

## 六、下一步

1. **架构补正**：将六门聚合门槛键与锁死区 `LOCKED_CONFIG.gates` 对齐（删除三键引用或补全三键定义 + 重算 sha），补正后重新 R11 复核
2. **D-3 修复**：`TASK` 常量更新为 `"SL-AR-031"`
3. **D-2a 归档**：在 `orchestrator/v1/sessions/ar/` 落 `DONE_SL-AR-031.md` 副本着账

*测试/质量 · 2026-12-18 · SL-QA-124 · SL-AR-031 B-1 补正复测独立复核*