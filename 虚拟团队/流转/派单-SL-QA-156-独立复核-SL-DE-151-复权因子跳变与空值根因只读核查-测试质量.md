# 派单 · SL-QA-156 · 独立复核 SL-DE-151 复权因子跳变与空值根因只读核查 · 测试质量

> **单号** SL-QA-156｜**索引** #5081｜**派单** 策略线守门人
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改现役脚本、不重抓源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-151（#5078，数据工程）｜**台账** SL-417

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-156`（票 `_queue/inbox/SL-QA-156.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-151.2/交付-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（18,751 B / MD5 `4f03506bd640995039dccad55d52d683`）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-151.2/粗评-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（6,390 B / MD5 `f9809cee0f390a5ae8fa7ebfaffd39eb`；**本粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（12,505 B / MD5 `0052b9b6ad9055bb94c4b88b18503758`）——判据 8 条 + §三-B 反例门槛 3 条为唯一验收口径；
5. **配套 patch 与脚本**：`虚拟团队/流转/_queue/outbox/SL-DE-151.2/patch-SL-DE-151-scripts.patch`（21,362 B / MD5 `20394379dbd7fc9b865f7f05a50a7d37`）→ 3 新脚本：`scripts/slde151_jump_null_audit.py`（14,417 B / `9c9b4b6c…`）、`scripts/slde151_counterexample.py`（3,778 B / `468e7b96…`）、`scripts/slde151_null_anchor_probe.py`（2,104 B / `ce27166e…`）。

## §二 复核对象与范围

- 只读核查交付件 `交付-SL-DE-151-…md`（18,751 B，191 行，attempt=2）与证据 `outbox/SL-DE-151.2/evidence/` 11 件（zero_write 9,186 B、jump_recalc 3,515 B、jump_detail_1102.csv 1,820 B、jump_detail_1209.csv 13,709 B、ab_plan_table 7,238 B、null_anchors_11codes 3,363 B、null_anchors_day_gbbq 2,390 B、downstream_windows 796 B、counterexample_1 1,187 B、source_probe、fingerprint.txt）；
- 主库只读 URI `mode=ro&immutable=1`；不复制生产库、不 ATTACH 可写库。

## §三 R11 必核项（逐条给结论与证据，≥8 条）

1. 零写库证据独立复算：主库 size / mtime / `PRAGMA data_version` 前后一致（交付 `unchanged=true`，size=9,372,573,696、mtime=1798495400、dv=1）；只读连接方式与全部执行命令列全；`data/` 无新增入 git。
2. 跳变复算独立重算（不引用 de 脚本输出）：11-02 = 20 跳变 / 3 真实 xdxr / 17 异常；12-09 = 150 / 8 / 142；合计 170 / 11 / 159 异常 / 154 异常码；两日重复异常码 5 只（sh.600008/600032/600038/600052/600055）；xdxr 事件判定口径写死零歧义；与派单差异（155 vs 154 码）逐条核 §十三说明。
3. 反例门槛复算 3 条：真实 xdxr 不误判；`sh.600000` routeA 重算 11-02 因子 17.391634200005885 与库内 cur 逐位相等（`cur_match=true`）；空值码 `.day`/gbbq 锚点独立探针。
4. A/B 方案对比表齐（影响行/码数、下游影响、口径一致性、回滚路径、成本/风险、可验收指标）+ 推荐 A 理由；5 只二次改写码逐只时间线（`ab_plan_table.json`、`downstream_windows.json`）。
5. 11 码根因表逐码核（`.day`/gbbq/停牌/事件证据、未回补原因、可回补 vs 保持 NULL 判定）；守门人自查见窗口 51 行 / 全时 62 行（12-10~12-25 窗 + 12-26/12-28 新增），QA 独立复算并核差异解释。
6. CAVEAT-1 核：`etl_run_log` adj/gbbq 相关仅 1 条（2026-11-29 续算）、`data/dsde200/logs/` 最早 2026-11-28、11-02 无日志——「执行者/写入时刻」未留痕是否成立，是否已标「未查证·待核」。
7. patch 反向/空树 `git apply --check` 可应用、3 脚本与工作区 MD5 一致；`git status` 仅本单产物（零越界改动、不触 `data/`、不改现役脚本）。
8. Evidence Matrix 七列与实物逐项复算一致、mtime 纯整数、三必答三字段齐；复核报告落 `虚拟团队/流转/_queue/outbox/SL-QA-156.1/` 并同步 `流转/`，结论仅 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` 附逐条证据（开头独立性声明 R11 必填）。

## §四 输出与流程

- 报告机检：`check_delivery` 通过；交付 `复核报告-SL-QA-156-独立复核-SL-DE-151-复权因子跳变与空值根因只读核查-测试质量.md`，首行 `# 复核报告：SL-QA-156`。
- 复核只读；不得改主体交付件、不得代写守门人/DE 产出、不得 `git add .`/`-A`；不写台账（守门人记）。
- 结论 FAIL 须列明缺陷项与证据指针，供守门人触发 #5078 打回（`R11 FAIL 打回`）与 DE 返工。

---

*守门人（策略线）· 2026-12-29*
