# 派单：SL-DEV-066 · SL3 止血承接（SL-AR-043 口径契约修复） · 开发

> **单号** SL-DEV-066（策略线 #5093）｜**台账回合** SL-453｜**立单** 2026-12-30
> **派发角色** 守门人｜**承接角色** 开发（DEV / dev）｜**优先级** P0｜**性质** 代码修复、只读核对，非研究试验
> **R11** 适用；待本单交付、守门人受理和粗评 PASS 后另取 `SL-QA-*` 号独立派发（不预取）。批准只到止血，非准入、非阶段放行。
> **依据**：`SL-AR-043` 裁定（#5091，2026-12-30 结案）§4.2「另立新 `SL-DEV-*` 号承接」；用户 2026-12-30 同意派单并 `#5089` 转暂缓。

```yaml
conflict:
  writes_tables: []
  reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results, signals]
  external_source: ""
  workspace_paths: [src/selection/engine.py, src/selection/pipeline.py, src/selection/scoring_policy.py, src/signals/generator.py, src/scheduler/s14.py, src/backtest/engine.py, web/server.py, web/src/api.ts, web/src/copy.ts, web/src/components/WatchView.tsx, tests/test_s3_selection.py, tests/test_sldev066_scoring.py, tests/test_sldev066_outlets.py]
  parallel_ok: false
```

## §零 前置状态核实确认（守门人，2026-12-30 16:35 起）

| 核查项 | 核查方法 | 结果 |
|---|---|---|
| 白名单检查 | `./scripts/pre_dispatch_check.sh SL-DEV-066`（`echo y` 确认三源一致） | 非白名单，rc=0；hm_map/registry 写入及 SL-180 专项不适用 |
| 索引实行已读 | `00-任务闭环索引.md` 策略线表 | #5089 SL-DEV-065 执行中（本回合改暂缓）；#5090 SL-QA-162 暂缓；#5091 SL-AR-043 结案；#5092 SL-QA-163 结案；无同主题在办 SL-DEV 单；#5093 为新增行 |
| 台账最新回合已读 | `虚拟团队/05-台账.md` tail | 末回合 SL-452（SL-AR-043 结案评审通过并结案）；本回合 SL-453 立 SL-DEV-066 并记 #5089 转暂缓 |
| 交付件/依据 mtime 已读 | `stat`+`md5sum` | 裁定件 24,502 B mtime 1798611454；结案评审 4,607 B mtime 1798618728；复核报告 9,073 B mtime 1798615178；粗评件 7,239 B mtime 1798612909 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致 |
| G-4 取件指纹机出机核 | `scripts/fingerprint_check.py` | 下表为 `stat`+`md5sum` 机出；定稿后 `verify-dispatch --tid SL-DEV-066` 复核 |
| 用户确认 | 用户 2026-12-30 指示 | 「两件都同意，按裁定执行：1. 另立 SL-DEV-066 承接，派开发，对 clean HEAD 重新 git apply --check；2. #5089 改暂缓，台账记明」 |

> **派单人确认**：已完成上述核查，确认三源一致，同意派单。派单人：守门人；时间：2026-12-30。

### 取件指纹（G-4）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md` | 24502 | 1798611454 | `d5f91713f9a2318605248fba45619274` |
| `虚拟团队/流转/结案评审-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-守门人.md` | 4607 | 1798618728 | `d01300477e47b3811f86cc3a1ba8c7b9` |
| `虚拟团队/流转/复核报告-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md` | 9073 | 1798615178 | `5baf483f4f1349fe03affd473db581ec` |
| `虚拟团队/流转/粗评-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-守门人.md` | 7239 | 1798612909 | `8e1ce135e09715c5c6c4167356064a7e` |
| `虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md` | 19712 | 1798610834 | `3e925a6b2bcd99e2c493ee331a5049cb` |

## §一 任务目标

按主仓 `AGENTS.md` 启动顺序读纲领 00/01/05、`虚拟团队/agents/developer.md`、双线表与台账尾三回合，再读纲领 03/04/06、本单与 G-4 四件（裁定 §2/§3/§4.2、复核报告、结案评审、粗评）。**严禁把 `SL-DEV-065` 的 `.4` patch 当已验收直接补交**（R3 实质 FAIL：F1 无 `as_of` 名称直通 + `pipeline.main` 无门禁落库 3 行 hold/0.5；F2 四重口径未过滤混杂准入；F3 `generator.__main__` 查 `res.get("level_tag")` 误杀正对照 + `engine.__main__` 缺未校准字样；F4 C4/C5 证据不符、N5 偷换、三必答来源分布写错）。`.4` patch 仅可参考，开工必须对 clean HEAD 重新 `git apply --check`，并按下述口径重做。

**三个工作包同批交付**：

1. **评分准入（`src/selection/engine.py` + `scoring_policy.py`）**：`_admitted_factor_set` 改为**七项 SQL WHERE 硬过滤**（`factor = :name`、`is_latest = 1`、`code = 'CROSS_SECTION'`、`evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'`、`holding_period = 'h5'`、`level_tag = 'advice'`、`window_end IS NOT NULL AND trim(window_end) != ''`），不得只在 Python 层后过滤；`passed` 不得作准入代理；G1 双门 `IC≥0.03 且 RankIC≥0.03`（不取绝对值、不翻转）；准入要求验证行方向与 `FACTOR_META.direction` 一致（`ic`、`rankic` 同为正），负向/异号一律不准入；`as_of` 必须显式（`None` 或解析不到 → 全部 `pending`，fail-closed），窗口判据 `window_end <= as_of`；`caveat` 默认拒绝 + 允许清单（含 `not calibrated` 即拒）；运行时状态键统一 `"label"`，**禁止**用 `level_tag` 作运行时状态键；`factor_status` 枚举：全局阻断→`pending`；逐因子无合规行或 `window_end` 全 NULL→`no_valid_data`；`window_end<=as_of` 且 G1 双正→`admitted`；其余→`pending`；信号放行白名单 `{"admitted"}`。
2. **主链写库与调度（`src/selection/pipeline.py`、`src/scheduler/s14.py`、`src/backtest/engine.py`）**：`pipeline.py` 加 `--as-of`（或 `MAX(rebalance_date)` 派生；缺失 → fail-closed 全 `pending`）；`signals` 仅 `admitted` 放行，全 `pending`/`no_valid_data` 写 0 行；`compute_scores` 三元组第 2 位、`run()` 返回 dict 的 `"label"`、`selection_results.factor_library_status` 存同值；`run()` 透传 `as_of`、pending 写 0 行；`engine.__main__` 输出「未校准，仅供研究」；N5 重入判据与 C4 隔离实显按裁定 §3。
3. **出口与 Web（`web/server.py`、`web/src/api.ts`、`web/src/copy.ts`、`web/src/components/WatchView.tsx`、`src/signals/generator.py`）**：Web API 三态 `verification_status` 与旧记录只读；界面/报告/CLI 明示原文「未校准，仅供研究」，覆盖有结果、无有效项、存量批次读取（不回写旧数据）；`generator.__main__` 按 `label` 键判 `admitted` 正对照（不得误杀正对照）；不新增指标、不改权重算法、不改指标公式。

**串行**：只通过共用 dev 票盘单消费者排队；开工核对本人有效认领、无同通道并行施工及无先行返工占用，否则排队报守门人。不得自起第二会话、抢别单票或绕过 PM 的在执行任务。`SL-2` 不在本票；`SL-DEV-065` 已停止补交（#5089 转暂缓），不得恢复其 dev 票。

## §二 前两次漏洞 → 本单针对性硬化

| 漏洞（R3 实证） | 本单硬化 |
|---|---|
| F1 `engine.py:130 if as_of is None: return set(names)` 名称直通；`pipeline.py` 不传 `as_of` 且无条件 `persist_signals` | 七项 SQL 硬过滤 + `as_of` 显式 fail-closed + `pipeline` 写库门禁（仅 `admitted` 落库、pending 写 0 行）+ N5 重入判据 |
| F2 四重口径未过滤混杂准入（仅 4 项旧口径） | 七项硬过滤（含 `level_tag='advice'`、`window_end` 非空）+ G1 双门 + 方向同号 + caveat 允许清单 |
| F3 `generator.__main__` 查 `res.get("level_tag")` 键错配误杀正对照；`engine.__main__` 缺未校准字样 | 运行时键统一 `"label"` / `factor_status`；白名单仅 `admitted`；CLI 输出「未校准，仅供研究」 |
| F4 C4/C5 证据不符、N5 被偷换、三必答来源分布写错 | 验收逐项按 §三 C1–C6 出实物；E 表七列机出；三必答精确「数据口径声明 / 指标来源声明 / 未成交·未执行记录声明」 |

## §二-B 备份范围

不适用。纯代码与只读取证，`writes_tables=[]`，不创建快照、不跑生产写入口。涉及写分支只用仓内隔离空白夹具或 spy，无生产数据复制。

## §三 验收门槛

### A. 正向门槛

| 项 | 依据出处 | 证据来源与交付 | 四问：单位 / 对比对象 / 可得性 / 独立性 |
|---|---|---|---|
| C1 七项 SQL 硬过滤 + G1 双门 + 方向同号 + `as_of` fail-closed + caveat 允许清单 + `factor_status` 四态枚举 | 裁定 §2.1–2.7、§3.1 | E1 只读查询与隔离夹具：正对照（合规 admitted 行）产信号、混合行仅 admitted 放行、`as_of=None` 全 pending、`window_end` NULL → `no_valid_data`、caveat 含 `not calibrated` 拒 | 符号/布尔/集合 / 裁定硬规则 / 已有库只读 / 不复用实现自证 |
| C2 运行时键统一 `label`/`factor_status`；`generator.__main__` 正对照不误杀；`engine.__main__` 输出「未校准，仅供研究」 | 裁定 §3.1、§3.2 | E2 三入口实跑输出、源码 grep `level_tag` 运行时用法为 0、CLI stdout 原文 | 原文 / 裁定契约 / 已有 / 以实跑为准 |
| C3 `pipeline --as-of`/派生 + 缺失 fail-closed + pending 写 0 行 + 写库门禁（N5 重入） | 裁定 §3.2、§3.3 | E3 临时 sqlite 夹具库实跑：全 pending 写 0 行 `signals`/`selection_results`；混合场景仅 admitted；`as_of` 缺失报错不写 | 行数/标签 / 裁定 / 已有 / 夹具实跑 |
| C4 Web API 三态 `verification_status` 与旧记录只读；界面/报告明示「未校准，仅供研究」 | 裁定 §3.4 | E4 接口响应与页面实显（非只查源码）、旧批次读取不回写 | 原文 / 指定文案 / 现有出口 / 以渲染及输出为准 |
| C5 水平量与重复组零叠权（`ma_20` 与 `boll_mid` 等价原式、重复组不叠权）；两组等价原式对照 | 裁定 §4.2 保留项 4/5 | E5 `scoring_policy.py` 权重与贡献探针：剔除项无权重、无贡献 | 无量纲权重/贡献 / 原式 / 已有 / 独立预期 |
| C6 13 文件范围干净、clean HEAD `git apply --check`、无越权改动 | 裁定 §4.2 保留项 7 | E6 `git diff --stat`、`git apply --check`（对 clean HEAD `master@a33bde69`）、逐路径核对 | 文件数/字节 / clean HEAD / 已有 / 机出 |

### B. 负向门槛（反例必须被拒/停）

- 不传 `as_of`、仅 `custom_factor_registry` 登记名称（如 `limit_streak`）→ 全 `pending`、0 信号、写 0 行（不得复现 F1）。
- 库内已有异号 `ic=0.0361/rankic=-0.0011` → 不准入（不得复现 F2）。
- `res` 仅含 `label="admitted"` 正对照 → `generator.__main__` 不误杀、正常放行（不得复现 F3）。
- `engine.__main__` 无「未校准，仅供研究」字样 → 判 FAIL（不得复现 F4）。
- 全 `pending` / `no_valid_data` 不得用零分、原全列或默认方向补齐。

## §四 结论分档

- **PASS**：C1–C6 全部满足、B 类反例全部拦住、E 表七列机出齐全、三必答齐全。
- **PASS_WITH_CAVEAT**：仅剩非阻断备注（不影响验收硬项），由守门人粗评裁定。
- **FAIL**：任一硬项不满足或反例复现，回原步骤返工（严禁第 3 次补交限制仅针对 SL-DEV-065，本单为独立新单）。

## §五 执行约束

- 仓根 `/home/super/workbuddy/fusion-trade`，基线 **clean HEAD `master@a33bde69`**（派单时 HEAD；若开工时 HEAD 漂移，停报守门人）。仅在仓内 `.worktrees/SL-DEV-066` 隔离施工，基于该提交，交付注明实际分支/提交；主仓只接收交付件、patch、证据和票据。不得污染共享暂存区；禁代签、改台账/索引、提交或推送。基线相关路径漂移或须扩围时停报。
- 禁改权重体系、信号阈值、指标公式、准入登记或库结构；不新增指标，不校准、不寻优、不做正式检验、不用 OOS、不消耗任何试验格、不产生交易指令。原权重算法只对有效集合运行。禁止用跨时点补值或把研究排序接入信号。
- 生产仅 `file:data/fusiontrader.db?mode=ro`（主仓根解析，`query_only=ON`），限所列只读输入、按需限界。禁写库/复制库、碰分钟库、改 `data/`、外部取数；不在主仓构建前端，禁止覆盖 `web/dist/`。所有 Python 调用 `.venv/bin/python`，不得升级系统 Python。

## §六 交付与取证

1. 主仓 `虚拟团队/流转/交付-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md`，首行 `# 交付：SL-DEV-066 · SL3止血承接（SL-AR-043 口径契约修复）`，首屏三必答「数据口径声明 / 指标来源声明 / 未成交·未执行记录声明」。列真实落点、覆盖与未覆盖、差异清单、逐项结论。
2. 同批导出主仓 `虚拟团队/流转/SL-DEV-066.patch`（含新增文件，不含他单）及 `_evidence/SL-DEV-066/` 下 E1–E6 实物和反例。交付写路径、mtime、size、实算 MD5、基线、`git diff --stat`、干净基线 `git apply --check` 与主仓可复跑命令。
3. 精确二级标题 `## Evidence Matrix`，七列（编号、实跑命令、实际输出摘要、仓根相对路径、mtime 秒、字节、MD5）；表内强制 `解释器` 行，命令 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，实测 3.14.10。自检 `scripts/interpreter_version_check.py`。
4. 仅原认领者将同稿、同 patch、证据、`DONE_SL-DEV-066.md` 放主仓 `虚拟团队/流转/_queue/outbox/SL-DEV-066.1/` 并 `queue_ticket.py seal --tid SL-DEV-066 --stage check`；回执 `task_id: SL-DEV-066`、`role: dev`、`stage: check`（以实际票为准）、`attempt: 1`、`status: done`，按协议投 `orchestrator/v1/sessions/dev/`，不伪造、不投 receipts，不重复领取。

## §七 零越权边界

限 §十三 列出的代码与测试路径，必要才改；不改调度机制、成交逻辑、数据接入、其他页面与平台工具。不代写独立报告。R1–R12 + R11.1、C1–C8 适用。

## §八 后续流程

正式派单 → 开发真实交付 → 守门人受理检查并亲自粗评 → PASS 后另取 `SL-QA-*` 号派 R11 独立复核 → 守门人结案评审、按阶段证据判 gate 后依规归档提交。评审失败回原步骤；不提前签字，不因本单推进阶段 1。

## §九 依据与业界对照

- 【适配】[Qlib IC/RankIC 定义](https://qlib.readthedocs.io/en/v0.8.1/component/report.html)：Pearson 与 Spearman 分列、按同标签对齐；不引入其准入结论，G1 双门取 SL-AR-042 §〇 第 2 条。
- 【适配】[Qlib 分数排序](https://github.com/microsoft/qlib/blob/main/docs/component/strategy.rst)：分高在前、方向与名次单调性对拍，不引入其组合/权重算法；沿用现有 pandas/测试工具，无新增依赖。
- `裁定-SL-AR-043`（#5091）§2/§3/§4.2、`复核报告-SL-QA-163`（#5092）、`粗评-SL-AR-043`、`结案评审-SL-AR-043`；纲领 01/03/04/05/06 与 `scripts/dispatch_template.md`。项目专属验收按 §8.2 闸 4 每十回合回看。

## §十 Git 结案提交锁定

① **归属**：策略线，止血服务策略验证，守门人结案提交；不授权前端发布。

② **编号**：派前水位 SL-452，2026-12-30 预取 SL-453（本单立项及结案提交引用，台账后续回合按当时水位另取，不复用）；主体 `SL-DEV-066` / 索引 #5093；R11 另取 `SL-QA-*` 号待粗评 PASS 后定。

③ **结案判据**（验收通过硬条件，全部 ☑ 即结案）：
- [ ] 判据 1：C1 七项 SQL 硬过滤 + G1 双门 + 方向 + `as_of` fail-closed + caveat 清单 + 四态枚举（§三 C1）
- [ ] 判据 2：C2 `label`/`factor_status` 键统一、正对照不误杀、CLI 输出未校准字样（§三 C2）
- [ ] 判据 3：C3 `pipeline --as-of` + pending 写 0 行 + 写库门禁/N5（§三 C3）
- [ ] 判据 4：C4 Web API 三态 + 旧记录只读 + 界面/报告明示（§三 C4）
- [ ] 判据 5：C5 水平量/重复零叠权 + 两组等价原式（§三 C5）
- [ ] 判据 6：C6 13 文件范围干净 + clean HEAD `git apply --check`（§三 C6）
- [ ] 判据 7：B 类反例全部拦住 + E 表七列机出 + 三必答齐全

④ **交付边界**：限 §十三 `workspace_paths` 13 路径与 §六 交付件/patch/`_evidence/SL-DEV-066/`；不改库、不改他单、不碰 `web/dist/`、不碰 `data/`。

## §十一 建卡与 §十二 发票

- 建卡：`orchestrator.py create --index-row 5093 --task-id SL-DEV-066 --role DEV --title "SL3 止血承接（SL-AR-043 口径契约修复）"`；索引 #5093 标「已派发」。
- 发票：`SL-DEV-066.1`（`dev/check/P0/attempt=1`），经 `advance --only SL-DEV-066` 同步投 `dev`；只经共用 dev 票盘单消费者领取。

## §十三 冲突标注

`writes_tables: []`；`reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results, signals]`（只读）；`external_source: ""`；`workspace_paths` 见文首 yaml（13 文件）；`parallel_ok: false`（与在办任务互斥，共用 dev 通道串行）。与 `SL-DEV-065`（#5089，已转暂缓）无并行施工。
