# 派单：SL-QA-163 · 独立复核 SL-AR-043 SL3 止血二次补交不达标止损与口径裁定 · 测试质量

> **单号**：SL-QA-163（#5092，策略线）｜**台账回合**：SL-450（本回合新立）｜**立单时间**：2026-12-30
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不消耗试验格/R3）
> **被复核单**：SL-AR-043（#5091，架构裁定，闸 3 止损 + 四类契约）｜**守门人粗评**：PASS（`粗评-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-守门人.md`，SL-450）
> **R11 依据**：SL-AR-043 属判据/门槛实质裁定（架构），按 `纲领/05-公共条款.md` §四 为 R11 适用单；派单 SL-AR-043 §一 明确「待交付受理且守门人粗评 PASS 后另取 SL-QA-* 号独立派发」——本单即该独立复核。原预取 `SL-QA-162`（#5090）随 #5089（SL-DEV-065）维持「暂缓」、不另派。

```yaml
conflict:
  writes_tables: []
  reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results, signals]
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-163`（票 `_queue/inbox/SL-QA-163.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-AR-043.1/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（24,502 B / MD5 `d5f91713f9a2318605248fba45619274`）——**先复算 MD5，不符即停手回报**；主仓副本 `虚拟团队/流转/裁定-SL-AR-043-*.md` 同稿（复算一致）；
3. **守门人粗评**：`虚拟团队/流转/粗评-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-守门人.md`（7,239 B；**本粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（19,712 B；§一 四项裁定任务 + §四 验收判据为唯一验收口径）；
5. **关联证据**：R3 粗评实测证据目录 `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/`（探针输出、c5 JSON、pytest 明细，供对拍）；SL-AR-042 已结案裁定件 `虚拟团队/流转/裁定-SL-AR-042-检验管线口径裁定-架构.md`（G1 双门/翻转五条件/m=170 来源，不得重新裁定）。

## §二 复核对象与范围

对 SL-AR-043 裁定件的**全部四类裁定结论**做独立复核（只读判定，不重新出裁定、不写库、不改码）：

- **① 闸 3 二选一**：主裁定 A（改标准：A 层机制正对照隔离夹具 + B 层生产终态分层）是否成立；对「生产 20 双负 3 异号、`window_end` 全 NULL、caveat `not calibrated` + 禁翻转/不耗试验格下真实截面正对照来源」的直答（无）是否有证据支撑；不选 B 的理由是否成立。
- **② 五重过滤与时点契约**：`factor_validation_results` 查询硬过滤 `code/evaluation_method/holding_period/level_tag/is_latest=1` + `direction=+1` 与 G1 双门的契约是否自洽、是否封死 R3 F2 口径混杂路径；`window_end` NULL/空 → `no_valid_data`、`as_of=None`/caveat 不放行 → 全局阻断全 pending（fail-closed）是否封死 R3 F1；与 SL-AR-042 衔接是否一致、无新引入口径。
- **③ 代码契约**：`label` 统一为运行时状态键、`level_tag` 仅作证据层级列的契约（封死 R3 F3 键名错配）；`engine.py __main__` 须输出「未校准，仅供研究」；`signals` 仅 `admitted` 放行、pending/空集写库边界与 N5 重入判据；C4 界面实显隔离取证标准是否在主仓禁 `npm run build` 约束下可执行。
- **④ 承接路径**：需改代码处由另立新 `SL-DEV-*` 单承接、`SL-DEV-065` 停止补交的裁定，是否严格满足闸 3「禁第 3 次补交」。

## §三 R11 必核项（逐条给结论与证据，≥8 条）

1. **裁定件形式与封章独立复算**：首行 `# 裁定：SL-AR-043`、E 表七列与 E1–E5+解释器行、三必答三字段（`未成交·未执行记录声明` 间隔号 `·`）逐项复算；`DONE_SL-AR-043.md` 与 `.accepted_manifest.json` 的封章真实性（done_at 时间、seal 生成，非手写）。
2. **E 表指纹独立复算**：6 行产物路径/size/mtime/MD5 逐行 `os.stat`+`hashlib` 复算一致（含粗评 R3、派单件、patch、探针输出实物）；E1–E3 中 `grep` 命令独立重跑，输出与摘要一致。
3. **闸 3 事实链独立核验**：R3 粗评 F1–F4 铁证是否真实（复跑其中至少 2 项轻量反例：不传 `as_of` 名称直通的 `engine.py` 源码行号核对 + `pipeline.py` 无 label 门禁的源码核对，或复用 R3 隔离探针目录抽查），并核对派单 §四 计次链（`.1`→`.2` 第 1 次实质补交、`.3` 纯形式不计次、`.4` 第 2 次）与 PM-1766 C4 口径一致。
4. **生产只读核查**：只读 URI `file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON` 抽验：`factor_pool_scale` 最新 caveat 含 `"not calibrated"`、23 项五重口径验证行 20 双负/3 异号/0 双正、`window_end` 全 NULL、`custom_factor_registry` 名称数——与裁定 B 层终态陈述一致。
5. **五重过滤契约自洽性**：将裁定的过滤字段逐项对照 `factor_validation_results` 真实 schema（`PRAGMA table_info` 只读），确认字段名存在、取值口径可落 SQL；评估 `as_of=None` 全局阻断与 caveat 精确放行规则是否构成闭环（无前视、不意外解锁）。
6. **键名与写库契约**：对照 HEAD 现役源码 `src/selection/engine.py`（`run()` 返回键 `"label"`）与 `src/signals/generator.py`、`src/selection/pipeline.py` 现状，判定裁定「统一 `label`、封 `level_tag` 错配」契约与现有代码事实一致、无与裁定冲突的既有约定；`signals` 表放行白名单契约与 `selection_results` 研究展示表边界明确。
7. **与 SL-AR-042 衔接一致性**：G1 双门（IC≥0.03/RankIC≥0.03）、负向翻转五条件、m=trial_cells=170 仅引已结案裁定，本裁定未重定门槛、未引入第三套口径。
8. **承接路径与闸 3**：裁定明确另立新 `SL-DEV-*` 号承接、`SL-DEV-065` 停止补交，无任何要求第 3 次 dev 补交或恢复 dev 票的表述；#5089 保持「执行中」+ `arch_escalation` 阻塞 HOLD、#5090（SL-QA-162）暂缓的流程落点与裁决一致（只读核对，不改状态）。
9. **独立性声明**：报告开头明示「本报告为 R11 独立复核，未采信守门人粗评结论，逐项独立复算/复跑」。

## §四 输出与流程

- 报告机检：`check_delivery` 通过；交付 `复核报告-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md`，首行 `# 复核报告：SL-QA-163`，落 `虚拟团队/流转/_queue/outbox/SL-QA-163.1/` 并同步 `流转/`。
- 复核只读：不得改架构裁定件/派单件/R3 证据、不得改源码、不得 `git add .`/`-A`、不写台账（守门人记）。
- 结论仅 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` 并附逐条证据。FAIL 须列明缺陷项与证据指针，供守门人按纲领处理（R11 FAIL 打回机制不适用于本裁定单——若 FAIL，守门人报 PM 裁决是否要求架构重裁定或另指派）。

### 取件指纹（G-4）

以下由 Python `os.stat` + `hashlib.md5` 机出生成（未手抄）；派单前已过 `fingerprint_check.py verify-dispatch --tid SL-QA-163`。

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md` | 19712 | 1798610834 | `3e925a6b2bcd99e2c493ee331a5049cb` |
| `虚拟团队/流转/_queue/outbox/SL-AR-043.1/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md` | 24502 | 1798611451 | `d5f91713f9a2318605248fba45619274` |
| `虚拟团队/流转/粗评-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-守门人.md` | 7239 | 1798612909 | `8e1ce135e09715c5c6c4167356064a7e` |
| `虚拟团队/流转/裁定-SL-AR-042-检验管线口径裁定-架构.md` | 32186 | 1798438103 | `d010fb78baf12a899945324b3861e0cf` |
| `虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md` | 22868 | 1798610739 | `baac8d05a0ee86414da7e6ab8d6f1880` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch` | 49059 | 1798609250 | `fe449a1a8b5319c8004c99f4402f11d6` |

## §五 冲突与并行

以文首 `conflict:` 块为准（`writes_tables: []`、`workspace_paths: []`、`parallel_ok: true`）。本单只走 `qa` 角色票通道（stage=check，不占 dev 通道），不影响系统线在办 dev 单；但严禁借 `parallel_ok: true` 改任何代码或越界写文件。
