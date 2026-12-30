# 派单：SL-QA-164 · 独立复核 SL-DEV-066 SL3 止血承接（SL-AR-043 口径契约修复）· 测试质量

> **单号**：SL-QA-164（#5094，策略线）｜**台账回合**：SL-460（本回合新立）｜**立单时间**：2026-12-30
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不消耗试验格/R3）
> **被复核单**：SL-DEV-066（#5093，开发交付，SL-AR-043 口径契约修复）｜**守门人粗评**：PASS（`粗评-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-守门人.md`，SL-459）
> **R11 依据**：SL-DEV-066 派单 §六「R11 适用（粗评 PASS 后另取 SL-QA-* 号）」；其验收判据源自 SL-AR-043（#5091）架构裁定 §2–§3 的判据/门槛契约，按 `纲领/05-公共条款.md` §四 为 R11 适用单。本单即该独立复核。

```yaml
conflict:
  writes_tables: []
  reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results, signals]
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2026-12-30 20:1x 起）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5093 SL-DEV-066 索引「待复核」/ 台账 SL-459 粗评 PASS / 交付件与粗评件在流转根；`three_read.check` ok |
| 粗评 | PASS（SL-459），已签 `review --verdict pass` |
| 派单件前置机检 | `pre_dispatch_check.sh SL-QA-164` rc=0；`fingerprint_check.py verify-dispatch --tid SL-QA-164` G-4 5/5 |
| 台账水位 | 末回合 SL-459 → 本回合 SL-460 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-164`（票 `_queue/inbox/SL-QA-164.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DEV-066.1/交付-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md`（14,973 B / MD5 `e12cc4e8691e7f2bb860d94e4972bf5c`）与 `patch-SL-DEV-066-1.patch`（78,087 B / MD5 `07044be9680d695a3d0abb804fedc0d4`）——**先复算 MD5，不符即停手回报**；流转根同稿（`交付-SL-DEV-066-*.md`、`SL-DEV-066.patch`）；
3. **守门人粗评**：`虚拟团队/流转/粗评-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-守门人.md`（5,349 B / MD5 `06cf1912c26ad68012a9e8c7fb1c1503`；**「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md`（17,225 B / MD5 `f183be7d28bcf9655dd455a2b43f74a7`；§三 验收门槛 C1–C6 与 B 负向 5 条为唯一验收口径）；
5. **关联证据**：`虚拟团队/流转/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（24,502 B / MD5 `d5f91713f9a2318605248fba45619274`，口径唯一源）；交付证据目录 `虚拟团队/流转/_evidence/SL-DEV-066/`（E0–E6 + 补充 7 件，共 14 件）；SL-AR-043 的 R11 复核报告 `复核报告-SL-QA-163-独立复核-SL-AR-043-…-测试质量.md`（已结案，仅作对照，不重新裁定）。

## §二 复核对象与范围

对 SL-DEV-066 交付是否满足 **SL-AR-043 裁定 §2–§3 口径契约 + 派单 §三 C1–C6 / B 负向 5 条** 做独立复核（只读判定，不重新裁定、不改码、不写库、不应用 patch 到主仓）：

- **① 准入契约（C1）**：七项 SQL 硬过滤（`factor=:name` / `is_latest=1` / `code='CROSS_SECTION'` / `evaluation_method='CALIBRATED_CROSS_SECTIONAL'` / `holding_period='h5'` / `level_tag='advice'` / `window_end IS NOT NULL AND trim(window_end)<>''`）；G1 双门（`IC≥0.03 且 RankIC≥0.03`，不取绝对值、不翻转、方向与 `FACTOR_META.direction` 同号）；`as_of=None`/不可解析 → 全局阻断全 `pending`（fail-closed）；caveat 默认拒绝 + 允许清单精确放行（含 `not calibrated` 即拒）；`window_end` NULL → `no_valid_data`；`window_end<=as_of` 且 G1 双正 → `admitted`，其余 `pending`。
- **② 状态键与写库门禁（C2/C3）**：运行时状态键统一 `"label"`，`level_tag` 仅作证据层级列（运行时 0 处）；`run()`/`pipeline.main()` 非 `admitted` 或空集 → 0 行写入、永不写 `signals`；`signals` 仅 `admitted` 放行；N5 重入幂等（同日同 `(code, signal_type)` 去重）。
- **③ 评分集合与出口（C5/C4）**：水平量/重复组零叠权（`ma_20` 与 `boll_mid` 等价原式退出评分、`turnover_anomaly` 不叠权）；Web API `verification_status` 三态 + 旧记录只读 + 文案「未校准，仅供研究」；`engine.py __main__` 输出「未校准，仅供研究」。
- **④ 范围与形式（C6）**：13 文件范围与派单 `workspace_paths` 一致；patch 对 clean HEAD `master@a33bde69` 可应用。

## §三 R11 必核项（逐条给结论与证据，≥8 条）

1. **封章件形式与指纹独立复算**：交付件首行 `# 交付：SL-DEV-066 · SL3止血承接（SL-AR-043 口径契约修复）`、三必答三字段、Evidence Matrix 七列 + 解释器行 `3.14.10`；`outbox/SL-DEV-066.1/DONE_SL-DEV-066.md` 与 `.accepted_manifest.json` 封章真实性（非手写）；14 件证据 size/mtime/MD5 逐件 `os.stat`+`hashlib` 复算。
2. **patch 对 clean HEAD 独立复跑**：`git worktree add --detach /tmp/<dir> a33bde69` + `git apply --check`（须通过，无 fuzz/offset）+ 应用后 `git status --short` 13 文件与派单 `workspace_paths` 完全一致；`grep` 核查 `level_tag` 运行时用法为 0。
3. **B 负向 5 条独立复跑（隔离夹具，不碰生产库）**：B1 不传 `as_of`（登记名 `limit_streak`）→ 全 `pending`、0 信号、写 0 行；B2 异号 `ic=0.0361/rankic=-0.0011` → 不准入；B3 `res` 仅 `label="admitted"` 正对照 → `generator` 不误杀、正常放行；B4 `engine.__main__` 出口含精确文本「未校准，仅供研究」；B5 全 `pending`/`no_valid_data` 不补零、不原全列。
4. **七项 SQL 过滤逐项破坏**：分别构造 `is_latest=0` / `code='TIMESERIES'` / `evaluation_method='CALIBRATED_POOL'` / `holding_period='h20'` / `level_tag='B1_ROLLING'` / `window_end=NULL` / `window_end > as_of` 的验证行，逐项确认不 `admitted`；合规行（`window_end<=as_of`、`ic=rankic=0.05`）→ `admitted`。
5. **caveat 与 G1 双门**：最新 `factor_pool_scale.caveat` 为 `not calibrated…` → 全 `pending`；`calibrated_ok` → 放行；`ic=0.05/rankic=0.02` 单门不足 → 不准入；负值不取绝对值。
6. **生产只读核查**：`file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`：五重过滤 23 行 `window_end` 全 NULL、最新 caveat 含 `not calibrated`、`custom_factor_registry` 名称数、`universe_snapshot` 最新 `rebalance_date` → 核对生产终态全 `pending`/0 信号（fail-closed），与裁定 A 层 B 层终态陈述一致。
7. **写库门禁与 N5**：`run()` 非 `admitted` 0 行、`pipeline` 无 `as_of` fail-closed、同日同型重复 `persist` 去重（1 行）；`signals` 只经 `admitted` 放行。
8. **评分集合**：`FACTOR_META` 23 项 = `keep` 12 + `exclude_level` 10 + `exclude_dup` 1；`select_scoring_factors(["ma_20","boll_mid","rsi_14",…])` 剔水平量/重复组；零叠权。
9. **Web C4 三态**：E4 三态 JSON（有结果 / 仅旧记录 / 空）均带 `verification_status: 未校准，仅供研究`；旧记录只读未改写；`copy.ts`/`WatchView.tsx` 文案一致；C4 隔离构建未在主仓执行 `npm run build`。
10. **独立性声明**：报告开头明示「本报告为 R11 独立复核，未采信守门人粗评结论，逐项独立复算/复跑」。

## §四 输出与流程

- 报告机检：`check_delivery` 通过；交付 `复核报告-SL-QA-164-独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md`，首行 `# 复核报告：SL-QA-164`，落 `虚拟团队/流转/_queue/outbox/SL-QA-164.1/` 并同步 `流转/`。
- 复核只读：不得改交付件/派单件/裁定件/粗评件/证据、不得改源码、不得 `git add .`/`-A`、不写台账（守门人记）。
- 结论仅 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` 并附逐条证据；FAIL 须列明缺陷项与证据指针，供守门人按 `纲领/06-协议格式.md` §8.2 处置（本单为 SL-DEV-066 第 1 次交付，FAIL 则回 dev 返工，不受 SL-DEV-065「禁第 3 次补交」限制）。

### 取件指纹（G-4）

以下由 Python `os.stat` + `hashlib.md5` 机出生成（未手抄）；派单前已过 `fingerprint_check.py verify-dispatch --tid SL-QA-164`。

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md` | 17225 | 1798619827 | `f183be7d28bcf9655dd455a2b43f74a7` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-066.1/交付-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md` | 14973 | 1798626112 | `e12cc4e8691e7f2bb860d94e4972bf5c` |
| `虚拟团队/流转/粗评-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-守门人.md` | 5349 | 1798633737 | `06cf1912c26ad68012a9e8c7fb1c1503` |
| `虚拟团队/流转/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md` | 24502 | 1798611454 | `d5f91713f9a2318605248fba45619274` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-066.1/patch-SL-DEV-066-1.patch` | 78087 | 1798626112 | `07044be9680d695a3d0abb804fedc0d4` |

## §五 冲突与并行

以文首 `conflict:` 块为准（`writes_tables: []`、`workspace_paths: []`、`parallel_ok: true`）。本单只走 `qa` 角色票通道（stage=check，不占 dev 通道），不影响系统线在办 dev 单；但严禁借 `parallel_ok: true` 改任何代码或越界写文件。

## §六 依据

- SL-DEV-066 派单 §三（C1–C6 / B 负向）、§六（R11 适用）、§十；
- SL-AR-043 裁定 §2.1–§2.7、§3.1–§3.4；
- `纲领/05-公共条款.md` §四（R11 判据）、`纲领/06-协议格式.md` §8.2。

 *守门人 · 2026-12-30 · SL-460*
