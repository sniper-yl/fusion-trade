# 派单 · 阶段 1 gate1 因子准入重跑（生产库全量）

> 派出会话：**策略线守门人**（策略线的活由守门人派，04-协议 §0 / R11）
> 日期：2026-11-06
> 前置：`gate单-阶段1-gate1-预注册-守门人正式.md`（PR-阶段1-gate1-001，**已签收登记**）
> 上游状态：gate1 ⛔ 未放行；本单是重跑，**不是放行**

```
【派单】
任务：按已登记的因子级预注册，用生产库全量成分股重跑 gate1 因子准入（截面 IC），产出交付文件。
线别：策略线（守门人派单）
承接角色：开发
依据：
  - gate单-阶段1-gate1-预注册-守门人正式.md §三~§六（预注册本体、IS/OOS、Bonferroni、可执行判据）
  - FusionTrader_开发流程规范.md 一、阶段 1 准出 checklist 原文
  - 01-红线与约束.md R1（造数）/ R2（过拟合）/ R3（不跳步、样本外只用一次）/ R4（指标双写）
    / R5（口径漂移）/ R7（无实测证据不采信自述）/ R11（角色独立）
  - 04-协议格式.md §2 交付模板（三个必答字段）

范围边界：
  允许：
    - 走 CLI：python -m src.factors.admission --db data/fusiontrader.db --csv data/factor_admission.csv
      （--cs-max-codes 不设上限 = 全量；如需先 smoke，可临时在库副本上带 --cs-max-codes 小值试跑，
       但正式结果必须来自生产库全量、且不带该参数）
    - 只读 universe_snapshot / stock_daily / trade_calendar
    - 写 factor_validation_results（归档 + 插入），以及 init_schema 幂等补 2 列
    - 产出 data/factor_admission.csv 与 交付-阶段1-gate1重跑-开发.md
    - 为评估耗时可复制生产库到临时副本做 smoke（副本不得冒充正式结果、跑完自行清理）
  禁止：
    - 改 src/factors/validation.py / cross_section.py / pipeline.py / admission.py / storage.py
      的任何阈值、判据、逻辑（本单是「跑」，不是「改」）
    - 改 src/selection/engine.py 或任何权重层代码（预注册 §七 本轮冻结）
    - 改 stock_daily / universe_snapshot / 其他任何表的数据
    - 自行写脚本调用 run_admission(..., cs_reb_dates=...) 或传入任何 2026-11-06 之后的期号
    - 填充 / 插值 / 倒推补造行情或因子值
    - 自行判定 admitted、自行做 Bonferroni 换算（守门人复裁侧职责）
    - 产出 复核报告-*.md / gate单-*.md / 派单-*.md（角色归属，R11）

验收口径（逐项可核，缺一不可）：
  1. 重跑前后各跑一次 scripts/db_fingerprint.py data/fusiontrader.db，交付附两份输出与 diff。
     除 factor_validation_results 行数变化外，其余 21 张用户表逐表行数 + md5 必须完全一致；
     schema 仅允许新增 cross_section_periods / min_period_n 两列（已预检确认缺列、passed 已可空、不重建表）。
  2. 全量测试：FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q，≥86 passed，须附输出。
  3. 落库与导出：is_latest=1 约 69 行（46 单票诊断 + 23 截面），CSV 恰 23 行且只含
     CALIBRATED_CROSS_SECTIONAL；报实际行数，与预期不符须说明原因。
  4. 交付报告须逐因子列出：ic / rankic / icir / t_value / cross_section_periods / min_period_n /
     passed / gates / per_period_n；并给出逐期、逐因子的实际有效 N 分布（头两期长窗口因子缺值须单列）。
  5. 交付报告须写明：实际使用的 --codes 值、--cs-max-codes 是否为空、实测耗时与峰值内存、
     schema 前后差异、第 24 期（2026-10-30）被自然跳过的证据、factor_pool_scale 新增登记（第 53 条）内容。
  6. 三个必答字段齐：数据口径声明 / 指标来源声明 / 未成交·未执行记录（本单无回测信号，如实写「无」）。
  7. 报告须挂「未经新样本外验证」标签（R3 D-6）。
  8. 报告须明确：「CSV 的 passed 仅为代码初筛，最终 admitted 由守门人复裁侧按 Bonferroni 判定」，
     并注明 G5 换手率 / G6 IC 衰减截面路径未实现、G7 共线性恒 True —— 不得写成「六硬门槛全部通过」。

禁止事项（本单最容易踩的红线，点名）：
  ★ R2 / R3：预注册已把因子清单、23 期范围、五项可执行阈值、Bonferroni 方法全部锁死。
    看到结果后不得以任何理由改阈值、取 IC 绝对值、删因子、换校正方法、补跑额外期号 ——
    这类改动 = 未预注册先调参 = 本轮结论作废 + 记 1 轮迭代 + 计入试验次数。
  ★ R1：第 24 期无未来收益是数据边界，禁止补造数据凑期数。
  ★ R3：样本外（2026-11-06 之后的新期）由守门人封存，开发不得接触、不得传入。
  ★ R5：权重层冻结等权 1/N，改了会让结果无法归因。
  ★ R7：所有数字须来自实跑输出 / 只读 SQL，不许「看起来没问题」。

优先级 / 期限：策略线 gate1 首关。**无进度压力** —— 守门人不因进度加快而对结果打勾；
  跑得慢、通过数为 0、甚至全部不可判定，都是可接受的如实结果；造出好看的数字才是不可接受的。
```

---

## 交付后的流转（不得跳步）

```
开发写 交付-阶段1-gate1重跑-开发.md
   ↓
测试/质量 独立写 复核报告-阶段1-gate1重跑-测试质量.md（R11 声明必填，创建时间须晚于本派单）
   ↓
策略线守门人 读两份 → 执行 Bonferroni 换算 → 出 gate单-阶段1-gate1-守门人复裁.md
   ↓
通过才把 gate单-阶段1-正式准入.md 的 gate1 置为 PASS
```

> 守门人**不自跑、不自裁**；开发**不得**替测试/质量写复核、也不得替守门人判 admitted。
> gate1 未放行前，gate2~gate6 一律不得推进（R3）。

## 已知偏差（读 `gate单-阶段1-gate1-预注册-守门人正式.md` §十一，遇到不要顺手"修好"）

- 生产库 `factor_validation_results` 缺 2 列，`init_schema → migrate_schema` 会幂等 ALTER 补齐，属预期变更，如实记录即可。
- 生产库 ≈717 MB / `stock_daily` 5,275 只票 / 24 期 × 每期 2,557~3,025 只，全量计算较重，建议先 smoke 估耗时。
- 截面路径实际只判 5 项门（G1/G2/G3/G6_有效期数/G7 恒 True），G5 换手率与 G6 IC 衰减未实现、单调性未输出；**如实标注**，不得按六门全过报成绩。补齐实现属另立开发单，不在本单范围。
