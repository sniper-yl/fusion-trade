# 交付 · SL-DE-128 · 历史债清理 holding_period NULL→h5 · 数据工程

**承接**：数据工程（真独立会话，非 PM/守门人/开发/架构自兼、非子代理）· 2026-11-25 11:13
**派单**：`派单-SL-DE-128-历史债清理holding_period补标-数据工程.md`（PM 守门人 11:0x）
**台账**：回合 **DE-193**（虚拟团队/05-台账.md，DE 段递增自取）
**性质**：历史 metadata 标注补全——`factor_validation_results` 1334 行 `holding_period=NULL` 补标 `h5`（SL-QA-065 O-1 观察项落地）

---

## 一、任务对应

- 表：`factor_validation_results`
- 对象：1334 行 `holding_period IS NULL`（id 1~1334，ts 2026-11-02~11-12），早期 IS gate1 重跑产物
- 补标依据：`src/factors/validation.py` L103/L166 硬编码 `_forward_return(df, horizon=5)` → 这批全部是 5 天 horizon = **h5 口径**，非推测

---

## 二、改了什么

| 项 | 改动 |
|---|---|
| 表 | `factor_validation_results` |
| 列 | `holding_period`：NULL → `h5` |
| 行数 | UPDATE rowcount = **1334**（幂等守卫：只改 IS NULL 行） |
| 写后残留 NULL | 0 |
| 写后 h5 总数 | 1338（原 4 行 h5 + 新补 1334） |

未改任何因子数值、icir、gates、passed、window_end、judgment 等其他列。

---

## 三、怎么验收（可复跑步骤）

```bash
# A. 统计验收
PY="C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$PY -c "
import sqlite3
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
con.execute('PRAGMA query_only=ON')
print('total:', con.execute('SELECT COUNT(*) FROM factor_validation_results').fetchone()[0])
print('NULL:', con.execute('SELECT COUNT(*) FROM factor_validation_results WHERE holding_period IS NULL').fetchone()[0])
print('h5:', con.execute('SELECT COUNT(*) FROM factor_validation_results WHERE holding_period=\"h5\"').fetchone()[0])
print('h20:', con.execute('SELECT COUNT(*) FROM factor_validation_results WHERE holding_period=\"h20\"').fetchone()[0])
"

# B. 证据文件（脚本自动落 data/slde128/）
cat data/slde128/slde128_commit_result_20261125_111344.json
cat data/slde128/slde128_fp_diff_20261125_111344.json

# C. 回滚（如需）
# data/slde128/backup_slde128_20261125_111344.db（全库备份）
```

---

## 四、自查结果（实测）

| 检查项 | 期望 | 实测 | 通过 |
|---|---|---|---|
| UPDATE rowcount | 1334 | 1334 | ✅ |
| fp_diff changed_tables | 仅 `[factor_validation_results]` | `[factor_validation_results]` | ✅ |
| fp_diff unexpected | `[]` | `[]` | ✅ |
| fp_diff target_changed | True | True | ✅ |
| 写后残留 NULL | 0 | 0 | ✅ |
| 写后 h5 总数 | 1338 | 1338 | ✅ |
| all_pass | true | true | ✅ |

- 备份：`data/slde128/backup_slde128_20261125_111344.db`（全库复制）
- fp_before：`data/slde128/slde128_fp_before_20261125_111344.json`（48 表指纹，目标表 FULL hash）
- fp_after：`data/slde128/slde128_fp_after_20261125_111344.json`
- fp_diff：`data/slde128/slde128_fp_diff_20261125_111344.json`（changed=[fv]、unexpected=[]、target_changed=true、pass=true）
- commit 结果：`data/slde128/slde128_commit_result_20261125_111344.json`（all_pass=true、新锚点 md5=`855c41bae3c61464245d12c7327c3a26`）
- 取证：`data/slde128/slde128_evidence_20261125_111344.json`（含 horizon=5 硬编码证据链）

---

## 五、数据口径声明（必答）

**本轮动过数据清洗/填充逻辑？否。** 纯 metadata 标注补全：只改 `holding_period` 列的 NULL→`h5`，不改任何因子数值/icir/gates/passed/window_end/judgment 等业务列。1334 行历史行补 h5 是事实还原（依据 `src/factors/validation.py` L103/L166 硬编码 horizon=5），非插值/填充/回填。

---

## 六、指标来源声明（必答）

**本轮未动指标计算逻辑。** 未改 `src/factors/validation.py` 或任何计算代码。补标仅是对历史行 `holding_period` 字段的事实性补全，不重算 ICIR/指标。盘后/实时口径：本单不涉实时因子，全部为盘后 IS gate1 口径（horizon=5），不触动后续消费链路。

---

## 七、未成交/未执行记录（必答）

**本单不涉回测或信号触发。** 纯数据层 metadata 补全，不跑选股、不跑回测、不产生交易信号。

---

## 八、遗留 / 风险

1. **h20 口径历史行（若有）**：本单只补 `NULL→h5`，若后续确认部分历史行实为 h20（需架构/守门人裁定），需另立更正单。当前依据是 gate1 检验代码硬编码 horizon=5，全批判定为 h5。
2. **窗口字段 window_end**：1334 行补标后 `window_end` 仍为 NULL，DS-DE-158（存量回填）会按 `T_last_closed+H` 公式回填。本单不越界处理 window_end。
3. **不升 active/不判 gate/admission**：本单仅补 metadata，下游调权/准入/active 归 DEV-016/守门人/PM 另单处置。

---

## 九、红线自查

- 纯 metadata 补全：只改 `holding_period` NULL→`h5` ✅
- 不改任何因子数值/icir/gates/passed/window_end ✅
- 不改 src/factors、不判 gate/admission、不升 active、不触 OOS ✅
- 只读核验 + commit 均留证（脚本自动落 data/slde128/）✅
- AR-063 新判据：fp_diff 仅目标表、unexpected=[]、target_changed=True ✅

---

*交付 · 数据工程（真独立会话）· 2026-11-25 · 台账 DE-193 · SL-QA-065 O-1 观察项闭环 · 待 PM 粗评 + R11 独立复核*