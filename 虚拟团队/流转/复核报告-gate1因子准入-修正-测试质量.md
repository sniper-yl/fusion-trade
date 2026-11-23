# 复核报告 · 阶段1 gate1 因子准入【修正版】（测试/质量 → 项目经理 + 守门人）

> 本报告由测试/质量会话独立产出，不采信开发自述；所有数字均由复核方独立重跑或构造探针得到。
> 日期：2026-11-04
> 依据：`派单-阶段1-gate1因子准入-修正-测试质量复核.md`、`交付-gate1因子准入-开发-修正.md`、原 `复核报告-gate1因子准入-测试质量.md`

---

## 一、独立性声明（R11 必填）

本报告由测试/质量会话独立产出，不采信开发自述；派单创建时间早于本报告，时序满足 R11，无 PM 代写。
文档 3 处修正逐一与落库/CSV 真实值比对；CLI 端到端、全量测试、12 表零增长全部复核方亲手重跑。

---

## 二、文档修正是否全部完成（3 处瑕疵逐条核）

### P3-1｜n_samples 范围 459~474 → 419~478 ✅
- 修正版第四/九节均写「419 ~ 478」。
- 独立查落库 `MIN(n_samples)=419` / `MAX(n_samples)=478`（is_latest=1），**一致**。

### P3-2｜gate 表 IC 值按 CSV 逐行更正 ✅
- 独立将修正版第二节 gate 表 7 项 IC 值与 `data/factor_admission.csv`（sh.600000）逐行比对：

| 因子 | 修正版 doc | CSV 真实值 | 判定 |
|---|---|---|---|
| flow_proxy | 0.0537 | 0.0537 | ✅ |
| dollar_volume_proxy | -0.1496 | -0.1496 | ✅ |
| ma_5 | -0.1536 | -0.1536 | ✅ |
| macd_dea | 0.0054 | 0.0054 | ✅ |
| macd_dif | -0.0174 | -0.0174 | ✅ |
| limit_up_flag | NULL | NULL | ✅ |
| limit_streak | NULL | NULL | ✅ |

**7/7 MATCH**。原 P3-2 偏差（flow_proxy 0.0926、dollar_volume 错值）已消除，R7 自述可验恢复成立。

### P3-3｜limit_up_flag / limit_streak 注明 IC=NULL ✅
- 修正版第二节 gate 表两行已标「IC/RankIC=NULL」；第九节 n_samples 行亦注明 limit_* = 478 上限但 IC 不可算。
- 独立核对落库/CSV 两因子 `ic` 列确为 NULL（数据不足，pending，非 0），**符合 R1 不造数**。

**结论：3 处瑕疵全部更正，无遗漏。**

---

## 三、端到端验证是否通过

### 1. CLI 因子准入端到端 ✅
独立重跑 `python -m src.factors.admission --codes sh.600000 sz.000001`：
```
csv: data/factor_admission.csv rows: 46
sh.600000: factors=23 passed=0 sg002=pending_fundamental_data
sz.000001: factors=23 passed=0 sg002=pending_fundamental_data
```
- is_latest=1 共 **46 行**；is_latest=0 共 1150 行（归档）；**46 + 1150 = 1196 总行数，归档守恒无丢失**。
- CSV 47 行（1 header + 46 data）。
- `passed` 全 0/None（D-9 方法未校准）。

> 注：本次重跑 CLI 会重新归档 + 重插 46 行，故 is_latest=0 由 1012 → 1150（含本轮历史），属 CLI 正常幂等行为，非异常。

### 2. 全量测试 + 12 表零增长 ✅
```
pytest tests/  →  68 passed / 0 failed (12.60s)
pytest 本身 12 表增量: NONE（干净基线，未跑 CLI 干扰）
```
- 测试零污染成立（pytest 全程 tmp 库副本，12 表跑前=跑后）。
- 开发声明「68 passed」属实（基线 64 + 4 条 caveatA 等权锁定用例）。

---

## 四、红线与约束复核

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 造数 | ✅ | N 值真实（419~478）；limit_* IC=NULL 不硬填；无填充/插值 |
| R2 过拟合 | ✅（gate1 未放行，符合预期） | passed 恒 None，无 admitted；未跳 gate |
| R3 跳 gate | ✅ | 开发不越权标 admitted，明确交守门人裁定 |
| R4 复权单点 | ✅ | load_hfq→apply_hfq 单点 |
| R7 自述可验 | ✅ | 文档 3 处修正后与落库/CSV 全一致（7/7 MATCH） |
| R9/R10 | N/A | 本轮无交易/成交 |

约束 C1–C8：全量通过；C8 仅 stdlib（csv/argparse/sqlite3）。

---

## 五、放行判定

### 文档修正
**3 处瑕疵（P3-1/P3-2/P3-3）全部更正，无遗漏 → 文档质量放行。**

### 端到端
**CLI 因子准入 + 全量测试 + 12 表零增长全部通过 → 可复现、零污染、零泄露（复核报告一已确认 IC 零未来泄露）。**

### gate1 准入实质
**维持原复核结论：gate1 准入未放行（D-9 结构限制，0 因子可采信）。**
- 修正版不改变这一实质：`passed` 恒 None，未跳 gate，开发不越权。
- 修正仅解决了 R7 自述可验的 3 处文档瑕疵，gate1「首批可采信因子」在 universe=2 下仍**结构上不可产出**。

### 总体判定
**放行（修正通过）。** 提交策略线守门人做 gate1 放行裁定。

---

## 六、给守门人的裁定提示（非测试/质量越权，仅供 gate1 判定参考）

gate1 的实质结论未变：`passed` 全 None、0 因子可采信。守门人二选一：
- **(a) 判 gate1 = 未放行·前置 D-9 未满足**（建议）：须先扩 universe≥30（前置 P1-3）+ 截面 IC 校准，再重跑 gate1；与 `METHODOLOGY.md` 架构备忘一致。
- **(b) 若接受「单标的时序 stats 即准入依据」**：须先改 `EVALUATION_METHOD` 校准逻辑/降门槛，超出 gate1 范围，另立架构决策，不得在 gate1 内直接放行。

> 通过 + 守门人 gate1 放行判定 → 用户拍板。