# 复核报告：DS-QA-265 · 独立复核 DS-DE-291（adj_factor 口径污染码补真实复权因子）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DE-291（索引 #609）交付件 + 取证 `data/dsde291/` + 三时点快照 + 库内只读实测
**对应复核单**：R11 DS-QA-265（PM-1247 于 2026-12-10T04:38:05Z 签派发；判据唯一源＝源派单 `派单-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md` §三，E1~E6 + R1~R5 未改）
**复核时间**：2026-12-10 21:13 (+0800)
**独立性声明**：QA 不采信交付件/PM 粗评自述；全部结论由 QA 只读库内 select、快照 md5/基线复算、脚本重跑得到；QA 未写 PROD、未改交付件/索引/流水/卡片、未代签 PM close。

---

## 结论：**PASS（放行）**

| 维度 | 结论 |
|---|---|
| E1~E6 正向门槛 | 全过 |
| R1~R5 反向门槛 | 全拒（红线 0 触碰） |
| 约束边界 | 0 违反（写库量 0 / 无造数 / 无并发 / 未越权） |

**一层结论**：三时点快照（pre/post/idemp）md5 逐位相同＝`4b9ebef845402c79cab7e26211e8cdc6`，NULL 基线逐位相同（154 码 NULL=0 / 全表 NULL=1573 仅残余 3 码 / maxdate=2026-12-09）——写库量 0 坐实，交付声明「154 码已由 DS-DE-284 routeA 补完、本单仅 R3 登记」属实。

**二层结论**：154 码权威清单 154 条逐码落盘（code/null_before/null_now/routeA_dates/routeA_coverage/status），残余 3 码（sz.000805=783 / sz.000787=755 / sh.600003=35，合计 1573 行）保留 NULL + `unfillable_reason` + 源端证据；残余码 adj_factor=1.0 计数全 0（无造数/无默认值）。

**三层结论**：E5 回归 39 passed；本单相关 src/ 源码零改动；当前库 154 码出现 154 行 NULL 均属 2026-12-10 新交易日（交付 11:47 之后由 daily_chain 写入，归 DS-DE-242 常态化补数范畴，非本单缺陷）——登记项，不阻断。

---

## 一、独立实证（QA 自跑命令与原样输出）

### E1 污染码清单落盘
```
$ .venv/bin/python -c "import json; d=json.load(open('data/dsde291/pollution_code_list.json')); print('keys',list(d.keys())); print('codes',len(d['codes'])); print('summary',d['summary'])"
keys ['generated', 'scope', 'summary', 'codes']
codes 154
summary {'filled': 154, 'unfillable': 0, 'residual_null_rows': 0}
```
`_scope.json` 的 `codes_154_locked` 实测 **154** 条，与 `pollution_code_list.json` 的 154 码集合 **逐位相等**（`scope_n=154 / pollution_n=154 / equal=True`）。`classification.json` 157 码＝154 权威码 + 3 残余码（`in_authoritative_list=154, already_routeA_filled=154, residual_null_after_DSDE284=0, unfillable=3`）。E1 通过。

### E2 可补码 routeA 真实填充（交付时点 NULL=0）
```
$ .venv/bin/python -c "（三只读快照逐一）select count(*) from stock_daily where adj_factor is null and code in (154码); ..."
prod_dsde291_pre_20261210_112618.db    null154=0  null_all=1573  null_residual3=1573  maxdate=2026-12-09
prod_dsde291_post_20261210_113749.db   null154=0  null_all=1573  null_residual3=1573  maxdate=2026-12-09
prod_dsde291_idemp_20261210_114218.db  null154=0  null_all=1573  null_residual3=1573  maxdate=2026-12-09
```
交付时点 154 码 NULL=0、routeA dry-run 幂等 0 更新（`post_checkpoint.json`：`empty_routeA_update_count=0`、`filled_in_DSDE284=0`）。

routeA 真实值抽样（pre 快照，证非造数）：
```
ADJ_SAMPLE sh.600000 n=4065 min=3.8599 max=17.3916 ones=0
ADJ_SAMPLE sh.600036 n=4091 min=3.2002 max=8.0412   ones=0
ADJ_SAMPLE sz.000001 n=4042 min=99.7658 max=394.3208 ones=0
ADJ_SAMPLE sz.002594 n=3740 min=1.0 max=3.1623      ones=755
```
sz.002594 的 755 个 1.0 系 routeA「上市首日=1.0 起算」口径（AD-012，DS-DE-284 已验证通道），非本单填空值；且本单写库量 0，该值在 pre 快照即存在，非本次引入。E2 通过。

### E3 不可补码 NULL 保留 + 证据
```
$ .venv/bin/python -c "（只读）残余码 NULL 计数与日期范围、adj_factor=1.0 计数"
RESIDUAL sz.000805  783   RANGE 2010-01-04 ~ 2013-03-27
RESIDUAL sz.000787  755   RANGE 2010-01-04 ~ 2013-02-08
RESIDUAL sh.600003   35   RANGE 2010-01-04 ~ 2010-02-26
ONES_IN_RESIDUAL sz.000805 0 / sz.000787 0 / sh.600003 0
```
`residual_unfillable_codes.json` 三码逐条含 `status=unfillable` + `reason`（NULL 日期 2010+ 超出 .day 文件 1998-2006 范围、无 gbbq 事件）+ `routeA_coverage`；无默认值/无造数。E3 通过。

### E4 写库合规（before/after 对账 + 快照）
```
$ md5sum data/dsde291/snapshots/*.db
4b9ebef845402c79cab7e26211e8cdc6  prod_dsde291_idemp_20261210_114218.db
4b9ebef845402c79cab7e26211e8cdc6  prod_dsde291_post_20261210_113749.db
4b9ebef845402c79cab7e26211e8cdc6  prod_dsde291_pre_20261210_112618.db
```
三快照字节逐位相同（写库量 0），符合 §五「写库前 db_snapshot.py、禁 cp 活跃库」。`post_checkpoint.json` 有 `regression_changed_codes=[]`、`regression_changed_examples=[]`、`md5_stable=true`。QA 复核前后 PROD md5 均 `52420f740d224cecd020a956e71398ad`（未写）。E4 通过。

### E5 回归不破坏
```
$ PYTHONPATH=scripts:. .venv/bin/python -m pytest tests/test_apply_hfq_regression.py tests/test_slde241_adj_baseline.py tests/test_s5_trades.py -q
39 passed in 43.57s
```
（`regression_changed_codes=[]` 与实跑一致。首次未带 PYTHONPATH 的调用因 `db_snapshot` 模块不可见报 3 failed/4 error，属测试调用方式问题，非交付缺陷；补 `PYTHONPATH=scripts:.` 后全绿。）

### E6 交付件落盘
交付件 `虚拟团队/流转/交付-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md`（4056B，mtime 11:47:03）在位，含清单摘要/逐类计数/before-after/快照路径/风险遗留/三必答/R7 追加。取证目录 `data/dsde291/` 7 文件非零。E6 通过。

### 反向门槛 R1~R5（全拒）
- **R1 默认值/造数**：残余 3 码 `adj_factor=1.0` 计数全 0；154 码补值来自 DS-DE-284 routeA 真实源（非本单写）；本单写库量 0 → 拒。
- **R2 绕 routeA/R3**：`routeA_metadata.channel` 明示 `scripts/dsde284_fill_adjfactor_null.py routeA (TDX gbbq recursion, R3-guarded)`；本单无写 → 拒。
- **R3 清单外/schema/清洗语义**：残余 3 码不在 154 权威清单（`RESIDUALS_IN_154=[]`）；`git status --short -- src/ scripts/ web/ | grep dsde291|dsde284|adj_factor` 零命中 → 拒。
- **R4 无对账/快照即宣称完成**：三快照 + post_checkpoint + classification + raw_null_counts 全套在位且非零 → 拒。
- **R5 并发占用 proc_lock/写库冲突**：三快照串行时间 11:26→11:38→11:42、写库量 0，无并发写证据 → 拒。

---

## 二、登记项 / 观察（不阻断）

1. **派单「代表码」口径偏差（PM-1247 已核销）**：派单 §零把 sz.000805/sz.000787/sh.600003 写作「154 污染码代表」，但实测三码 **不在** DS-DE-284 154 码权威清单（属 routeA 覆盖率 0 的残余码）。PM-1247 已裁定「派单代表码系 DS-DE-288 示例口径偏差，数据工程按权威清单分层交付正确，不返工」。QA 独立实测与 PM 核销一致，不阻断。
2. **当前库 154 码出现 154 行 NULL（均 2026-12-10）**：QA 只读复算 `NULL_154_BY_DATE=[('2026-12-10',154)]`、`NULL_OTHERS_BY_DATE=[('2026-12-10',5220)]`、全表 NULL 码 5223、总 NULL 行 6793。这些系交付（11:47）之后 daily_chain 写入的新交易日数据（`STOCK_MAX_DATE=2026-12-10`），adj_factor 待常态化补数（DS-DE-242 范畴），非本单范围。本单交付时点（三快照 maxdate=12-09）154 码 NULL=0 成立 → 不阻断，随单登记。
3. **`post_checkpoint.json` pre/post md5 字段口径**：`pre_md5=848a6647…` / `post_md5=4b9ebef8…` 名义不等，但三份物理快照字节逐位相同（4b9ebef8），写库量 0 由快照证据独立坐实；字段命名混用 live-db md5 与快照文件 md5，属表述不够清晰，非正确性缺陷（交付件 md5_stable 声明实质成立）。
4. **154 码权威清单生成时点**：当前 `data/dsde284/fill_result.json` 的 `polluted_codes=[]`、`codes_total=3`（mtime 11:28:50，系末次对 3 残余码 dry-run 的覆盖结果），与交付件「取自 fill_result.json polluted_codes 154 码」的字面存在时点差；权威 154 码清单已固化于 `data/dsde291/pollution_code_list.json`（154 条、与 `_scope.json` 逐位一致），可对账成立 → 不阻断。

---

## 三、边界声明

- QA 全程只读（`file:...?mode=ro` + `PRAGMA query_only=ON`），复核前后 PROD md5 未变；未写库、未造数、未改交付件/取证。
- QA 未改索引 #609、未改流水、未改台账主表、未动他人回合；台账仅自落 QA-258 回合。
- QA 自落 `sessions/qa/DONE_DS-DE-291.md`（front-matter task_id/stage/role=qa），R11 待办卡移入 `state/todo/done/`。
- QA 不判结案、不代签 PM close；PM 结案评审（预取 PM-1238）须对照本报告 PASS 结论。用户视觉确认属结案门。

---

*测试/质量 · 2026-12-10 · DS-QA-265 · DS-DE-291 R11 独立复核 PASS*
