# 派单：SL-AR-043 · SL3 止血二次补交不达标止损与口径裁定 · 架构

> **单号**：SL-AR-043（#5091，策略线）｜**台账回合**：SL-449（本回合新立）｜**立单时间**：2026-12-30
> **派发角色**：策略线守门人｜**承接角色**：架构（SL-AR-* 段，票 role=ar / stage=check）｜**优先级**：P0
> **性质**：只读口径裁定单（**只出裁定件**：零写库、零改码、零回测/OOS、不消耗试验格/R3）
> **触发依据**：纲领 `06-协议格式.md` §8.2 闸 3（`:254` 同一验收补交 2 次仍交不出 → 禁止第 3 次补交，强制升级架构二选一「不可达 / 改标准」）；`SL-DEV-065` 原派单 §四；R2/R3 粗评末段
> **R11**：适用（判据/门槛实质裁定）。独立复核单 `SL-QA-*` 待本单交付受理且守门人粗评 PASS 后**另取号另派**，本回合不预取 QA 号。
> **提示词**：见会话正文（场景 B · 派单已落盘），本文件不内嵌提示词。

```yaml
conflict:
  writes_tables: []
  reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results]
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

## §零 背景与已发生事实（守门人实测，直接采信不必重跑大规模探针；可抽查复核）

1. **止血主链三次交付轨迹**：`SL-DEV-065`（#5089）首次交付 `.1` 经 SL-441 退回；第 1 次实质补交 `.2` 经 R2 粗评 FAIL（`limit_streak` 仅登记名称仍 `admitted` 出信号、整行空值 C 发 `hold/0.5`）；第 2 次补交送审 `.3` 因手写 DONE 未过 seal 且 E 表/三必答纯形式缺项被值班员机械退入 `bad/`——按 PM-1766 C4 统一口径（台账 SL-447）**纯形式退件不计实质补交次数**；`.4` 由用户手工 OpenCode 并行推进，于 2026-12-30 13:42:56 正式 `seal` 封章（patch 与 `.3` 逐字节一致，代码实质未变）。
2. **`.4` 守门人粗评 R3 结论 = 实质 FAIL**：详见 G-4 第 1 件 `粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md`。保留项（`generate_signals` 白名单、空行 `no_valid_data` 不补零、显式 `as_of` 且 `window_end` 非空时方向/窗口过滤、水平量与重复零叠权、两组等价原式、Web API 三态 `verification_status` 与旧记录只读、13 文件范围干净）**真实有效**；但四条实质失败铁证成立：
   - **F1**：`src/selection/engine.py:130` `if as_of is None: return set(names)`——不传 `as_of` 时仅凭 `custom_factor_registry` 名称直接准入。R2 原反例（不传 `as_of`、仅登记 `limit_streak`）复跑仍得 `label=admitted, weights={'limit_streak': 1.0}`、B `buy`（0.8536）/A `sell`（0.1464）。`src/selection/pipeline.py` 调 `run` 不传 `as_of` 且无条件 `persist_signals`（无 label 门禁代码）：临时 sqlite 夹具库实测「仅登记名称无验证行」与「库内已有异号 `ic=0.0361/rankic=-0.0011`」两场景均输出 `label: admitted` 并**向 `signals` 表落库 3 行 `('hold', pos=0.5)`** 及 3 行 `selection_results`（与开发三必答「`pipeline.main` 已加 label 门禁」自述直接矛盾）。
   - **F2**：`_admitted_factor_set` SQL 未过滤派单 §二 的 `code='CROSS_SECTION'` / `evaluation_method='CALIBRATED_CROSS_SECTIONAL'` / `holding_period='h5'` / `level_tag='advice'`。传 `as_of` 下仅给 `h20`（`ma_bias_20`）、个股 `SH600000`（`macd_dif`）、`level_tag='raw'`（`boll_width`）、`evaluation_method='OTHER_METHOD'`（`amount_ratio`）的正向 G1 行，4 项**全部错误准入 weights**。
   - **F3**：`engine.run()` 返回键为 `"label"`，而补丁 `src/signals/generator.py` `__main__` 门禁查 `res.get("level_tag")`——3 行合规 admitted 正对照被报 `缺状态禁写: level_tag=None selected=3 → 跳过 persist` 并以 `SystemExit(0)` 退出（正对照 100% 零信号）。另 `engine.py` 脚本 `__main__` 出口 stdout 实测**不含**「未校准，仅供研究」。
   - **F4**：C4 无界面渲染实显证据（E4 仅源码 grep）；E1 只有 3 因子非 23 行对照；E2 无公式文本与逐值/掩码表（等价本身守门人已补测成立）；E5 交合成「6 有效+4 空行」得「10→6 可执行行」（文件名却为 `10_to_0`），非真实截面对拍（守门人生产只读真实 10 股截面 asof=2026-12-28 实测基线 10 信号 → 补丁 0 信号全 pending）；N5 被偷换为「重复跑不改准入集合」；E3 摘要写「缺键→0」但命令未测缺键 `{}`；三必答「指标来源声明」写 `technical 14 + flow 5 + fundamental 4` 而代码 `FACTOR_META` 实测为 `technical 14 + flow 5 + fundamental 1 + sentiment 3`。
3. **生产现实约束（只读核查背景）**：生产 `factor_pool_scale` 最新 caveat 含 `"not calibrated"`，使 `_admitted_factor_set` 入口短路返回空集——当前生产真实库各入口全部 pending/0 信号（保守止血方向本身正确，代码路径缺陷在校准态测试库/夹具下暴露）。23 项五重口径验证行实测 20 双负、3 异号、**0 项 G1 双正**，`window_end` **全 NULL**；生产 `custom_factor_registry` 现仅 1 个名称。
4. **流程闸口现状（不得越过）**：
   - `SL-DEV-065` **已触发闸 3**，主表 `#5089` 保持「执行中」并挂 `arch_escalation` HOLD，卡停 `pm-review/accept`；守门人**不签回 dev、不发第 3 次补交票**。`SL-QA-162`（#5090）继续「暂缓」。
   - `SL-2` 继续等 `SL-3` 结案；阶段 1 不放行；四账 +0（累计试验 170 / 校正分母 172 / 样本外 1 次锁定 / 事件轴第 1 轮）。

## §一 任务（闸 3 强制二选一 + 三项口径裁定，逐条给死结论，禁「视情况/再研究」）

出一份裁定件，对下列问题给出可直接执行的明确裁定；每条给「结论 / 依据（文件+行号或只读查询证据） / 风险与边界 / 后续承接方式」。

### 1. 核心二选一：「不可达 / 改标准」（闸 3 必答首项，必须明确勾选其一为主裁定，另一项写明为何不选）

原 `SL-DEV-065` 试图同时满足约束集 S = {禁方向翻转、不预注册/不耗试验格（四账 +0）、不改 G1 阈值（IC≥0.03 且 RankIC≥0.03）与权重/预算、必须有可用时点证据、不同期/个股/非 advice 不拼接、保持有效已准入正对照不得靠全关信号过验}，而生产真实库现实为 R = {23 项 20 双负 3 异号、`window_end` 全 NULL、caveat `not calibrated`}。请裁定：

- **主裁定 A（改标准——按「机制正对照 vs 生产终态」分层澄清正对照判据）**：若认定可达，须把「保持有效已准入正对照」改写为无歧义验收标准——即「代码机制在输入满足既有合规准入条件（给定精确状态定义）时必须保留评分与信号能力；生产真实库当前因 0 项 G1 双正且 caveat `not calibrated` 而全 pending/0 信号属止血正确终态，不算『靠全关信号过验』」，并给出合成正对照必过的入口清单与生产真实库预期状态的可测判据。
- **主裁定 B（不可达 + 改标准）**：若认定「真实截面必须产出正对照信号」或现有约束组合整体不可达，须逐条指明 S 中哪几条与 R 冲突导致不可达，给出「改标准」具体放宽哪一条（如时点证据字段替代规则、正对照验收层级、或准入/校准前置条件），并明确列出哪些变更**须升级用户或 PM 拍板**（架构不得代批翻转、试验格、G1 阈值放宽）。
- 无论选 A 或 B，都必须正面回答：在生产 20 双负 3 异号、`window_end` 全 NULL 且禁翻转/不耗试验格的前提下，是否存在任何不放宽约束的真实截面正对照来源；有则指名因子与证据行，无则直书「无」。

### 2. 方向/验证口径过滤与可用时点标准（重立开发或收口时必须写死的契约）

- **五重过滤**：确认（或修正并给理由）`_admitted_factor_set` 查询 `factor_validation_results` 必须同时硬过滤 `code='CROSS_SECTION'`、`evaluation_method='CALIBRATED_CROSS_SECTIONAL'`、`holding_period='h5'`、`level_tag='advice'`、`is_latest=1`（外加方向 `direction=+1` 既有口径与 G1 双门）。若保留 caveat `"not calibrated"` 短路，给出 caveat 判定的精确保留/调整规则（不得因文案微调意外解锁）。
- **`window_end` 全 NULL 与 `as_of` 契约**：先只读 `PRAGMA table_info(factor_validation_results)` 与抽样核查 `window_end` / `decision_date` 等时点相关字段的实际含义与覆盖率（只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`）。裁定：
  - 在时点字段为 NULL 时，是否一律判「可用时点未知 → 不准入」（fail-closed）；若允许替代时点字段，写明精确字段名、非空与去重规则、与 `as_of` 的比较式，并论证无前视。
  - `as_of` 缺省（`None`）时的唯一合法行为：本守门人意见为**强制 fail-closed（拒绝准入或强制要求显式传入 as_of）**，严禁 `as_of=None` 退化为按 registry 名称直通。请裁定具体签名/行为契约。
- **与 SL-AR-042 的衔接**：明确 SL-AR-042 已结案的 G1 双门、负向翻转五条件、多重检验校正（m=R6 `trial_cells`）与本单「不改方向、不耗试验格」的关系；给出运行时 `factor_status` 状态枚举（如 `admitted` / `pending` / `no_valid_data` 等）的精确产生条件与信号放行白名单。

### 3. 代码契约判据与后续承接路径（裁定后如何落地，严禁第 3 次补交）

- **状态键与入口契约**：`compute_scores` / `run` / `pipeline.main` / `generator.__main__` / `s14` / `backtest` 适配层的状态键名（统一 `"label"` 还是 `"level_tag"`，或返回契约明确映射）、脚本入口正对照放行行为、`engine.py __main__` 是否必须输出「未校准，仅供研究」（本守门人建议必须，与 C4 对齐）。
- **写库与重入（N5）契约**：`run` 内部写 `selection_results`（研究展示表）与 `pipeline.main` 写 `signals`（信号表）的边界——pending/空集时各自允许写几行、是否允许写 `signals` 表；「忽略 label 调用方 / 历史批次 / 空结果重入」N5 的可测判据（含是否幂等、旧批次是否被改写）。
- **界面实显证据标准**：在 AGENTS.md §七「PM 主仓工作区不跑 `npm run build`、现网产物只准 PM 构建」约束下，裁定 C4「界面实显」的可执行证据标准（例如隔离 worktree 独立目录构建+无头渲染取证，或明确哪些组件渲染测试/快照可接受），给后续执行者不留歧义。
- **后续承接单路径（必须二选一明确，且遵守闸 3 禁第 3 次补交）**：
  1. 若裁定标准调整或收口后**无需再改 `SL-DEV-065` 代码**（例如以现状保守止血+已澄清口径即可收口），给出原单后续验收/处置建议（注意：结案或改「暂缓」仍须按纲领 `01-状态与流程定义.md:77` 走对应评审与裁定权限，架构不代签结案）。
  2. 若裁定仍需代码修改落实新口径，**必须裁定「另立新开发任务号（新 `SL-DEV-*` 单）承接剩余代码契约修复，`SL-DEV-065` 停止补交」**，并给出新开发单的最小范围（可继承的保留项清单 + 必改文件与判据清单）；**严禁在裁定中要求对 `SL-DEV-065` 做第 3 次 dev 补交或恢复原 dev 票**。

## §二 边界与红线（硬约束）

- **只读裁定**：`writes_tables=[]`；不改 `src/`、`scripts/`、`orchestrator/`、`web/` 任何代码或配置；不复制生产库（查库只用 `file:...?mode=ro&immutable=1` 只读 URI 并按需加 `PRAGMA query_only=ON`）；不跑回测/OOS、不消耗 R3/试验格、不新增/翻转因子方向。
- 复权口径不引入第三套（`adj_factor` / `level_tag` 口径核对一致）；禁 `git add .` / `git add -A`；`data/` 永不进 git；只推 gitea。
- **越界禁令**：不得改 `SL-DEV-065` 代码/patch/交付件；不得改 `#5089` / `#5090` 索引状态列或主表其他行；不得派 dev 票；不得代 PM 或用户批准阈值/翻转/试验格变更；不得触碰 DS-* 系统线文件与卡片。
- 只写策略线本单文件：本单 outbox 交付件、主仓 `虚拟团队/流转/` 同名裁定件副本、本角色自有台账回合（若角色规则要求记 AR 回合：先 `grep -c '^## 回合 <候选号>' 虚拟团队/05-台账.md` 查重为 0 再追加，**只追加不改历史**，不与守门人 SL-449 重号）。

## §三 交付与机检硬规格（防 seal 反复失败，务必逐字照做）

1. **文件名与首行**（`scripts/queue_ticket.py:346-356`）：
   - outbox 主交付件路径：`_queue/outbox/SL-AR-043.<attempt>/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（glob 必须 `裁定-SL-AR-043-*.md`，**outbox 该目录内只放这一份主文档**，`_find_main_doc` 取 sorted 首个）。
   - 首行（首个非空行）必须是：`# 裁定：SL-AR-043`（全角冒号，不要写 `# 交付：`）。
   - 同稿复制一份到 `虚拟团队/流转/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（供骨架三读 `read_artifacts` 在流转根识别 `裁定-*.md`）。
2. **三必答声明**（建议首屏 `## 三必答声明`，正文必须同时出现以下三个精确子串）：`数据口径声明`、`指标来源声明`、`未成交·未执行记录声明`（注意中间是间隔号 `·`，不是连字符 `-`）。内容须与本单「零写库、未改代码、未跑回测/交易」事实一致。
3. **Evidence Matrix**：
   - 独立小节标题精确写 `## Evidence Matrix`（字面含 Evidence Matrix）；紧随其后表格表头七列精确为：
     `| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |`
   - 表体**只放 `E1`、`E2`、`E3`、`E4`、`E5` 五行 + 一行 `解释器`**（机检强制 `E1`–`E5` 标签存在且按 `E([1-5])` 精确匹配值校验；不要写 `E3b`、`E6` 或带括号/空格的行标签）。建议 E1–E5 对应：E1 核心二选一与不可达/改标准证据、E2 五重过滤与字段时点核查证据、E3 `as_of`/状态键/写库契约核对证据、E4 代码契约与 C4 实显标准证据、E5 后续承接路径与保留项清单证据。
   - 每行严格 7 列：**命令、输出摘要、产物路径内严禁未转义的 `|` 字符**（命令里不要用 shell 管道 `|`，改用 python 单行或分步命令，防止按 `|` split 撑破 7 列被机检跳过或错判）。
   - `mtime`（秒级整数）、`size`（字节整数）均须 `>0` 且当场 `stat` 实算；`MD5` 为 32 位小写 hex 实算；三列禁 `—`、括号、TBD、「见下」；命令/摘要/路径禁 `TBD`/`待填`/`占位`/`见下`/`xx:xx`。产物路径写**仓库相对真实存在文件**（如你引用的源码文件或证据文件；引源码作产物时确保 mtime/size/MD5 是该文件实值）。
   - `解释器` 行（七列，DS-DEV-729 硬规格）命令与摘要**逐字照用**下行，仅把 `<产物路径>` `<mtime>` `<size>` `<md5>` 替换为你 outbox 主交付件或 E1 证据文件的真实四值（摘要列只写 `3.14.10`，不要附加 pandas 等其它 x.y.z 版本号）：
     `| 解释器 | .venv/bin/python -c 'import sys;print(sys.version.split()[0])' | 3.14.10 | <产物路径> | <mtime> | <size> | <md5> |`
4. **封章铁律（严禁手写 DONE）**：
   - 先正常认领本人 `ar` 票（`queue_ticket.py claim --role ar` 或由值班员派给本人会话；认领后票在 `claimed/ar/`）。
   - 交付件写好并自检上述格式后，**必须执行**：`.venv/bin/python scripts/queue_ticket.py seal --tid SL-AR-043 --stage check`
   - `seal` 若 FAIL：票会留在 `claimed/`（原地修改重试机制），按 stderr 原因**原地改交付件**后重跑 `seal`（上限 3 次）；**绝对不要手写 `DONE_*.md` 放进 outbox**，否则会绕过 seal 体检触发值班员一次失败即销票入 `bad/`（SL-DEV-065.3 教训）。
   - `seal` 通过后 `DONE` 由脚本自动生成，勿再手改 `DONE` 或手动搬票。

## §四 验收判据（守门人粗评逐条核对）

1. **闸 3 二选一主裁定明确**（A 改标准或 B 不可达+改标准，二选一主选，另一项写明不选理由）；对「20 双负 3 异号+window_end 全 NULL+禁翻转/不耗试验格下有无真实正对照来源」给出「有（指名+证据）/无」直答。
2. 五重过滤字段与 G1/方向/层级口径写成精确可执行规则；`factor_validation_results` 时点字段有真实 schema 与非空核查证据，`window_end` NULL 与 `as_of=None` 的 fail-closed 契约明确无前视。
3. `label` vs `level_tag` 键名统一、`pipeline`/`generator.__main__` 门禁行为、`engine.py __main__` 未校准标识、写 `signals` vs `selection_results` 边界与 N5 重入判据全部写死，可直接据此写代码验收断言。
4. C4 界面实显证据标准在不违反「主仓禁 `npm run build`」前提下可执行。
5. 后续承接路径明确二选一，且**严格遵守禁第 3 次补交**：需改代码时明确另立新 `SL-DEV-*` 号承接并列出最小改动清单与可继承保留项；原 `SL-DEV-065` 后续处置建议符合纲领权限（不代签结案、不越权改状态）。
6. 边界零违反：零写库、零改码、未碰系统线/索引他行/他单交付，未消耗试验格；交付件形式符合 §三 全部机检规格并 `seal` 通过（若因非形式项 seal 未过不视为过）。

### 取件指纹（G-4）

以下由 Python `os.stat` + `hashlib.md5` 机出生成（未手抄）；派单前已过 `fingerprint_check.py verify-dispatch --tid SL-AR-043`。

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md` | 22868 | 1798610739 | `baac8d05a0ee86414da7e6ab8d6f1880` |
| `虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md` | 14900 | 1798564411 | `997aa84b54677490851abd41b7442424` |
| `虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md` | 6784 | 1798595783 | `acb356f75406e89dff6b89559a62f6d2` |
| `虚拟团队/流转/裁定-SL-AR-042-检验管线口径裁定-架构.md` | 32186 | 1798438103 | `d010fb78baf12a899945324b3861e0cf` |
| `虚拟团队/流转/结案评审-SL-AR-042-检验管线口径裁定-守门人.md` | 5347 | 1798451178 | `42b9e485f0347731a7d0b87c2835a7cc` |
| `虚拟团队/流转/顾问规格-策略线下一步-SL3止血SL2管线SL4席位轴-MUSE.md` | 6059 | 1798511933 | `619ff63e15720ed54903209d88c9bbfe` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md` | 8764 | 1798609358 | `39864ad9fc03a1f89faf8e24a0c3862b` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch` | 49059 | 1798609250 | `fe449a1a8b5319c8004c99f4402f11d6` |
| `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe_r3_output.txt` | 6195 | 1798610020 | `c937493aad25d48b856fae373f2af9ec` |
| `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe2_r3_output.txt` | 3318 | 1798610119 | `92a55a37a73ebd45cf2a689fce34eae0` |
| `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe4_r3_output.txt` | 3045 | 1798610184 | `9b365116c8d3d28f002dfe351cc9f7aa` |

## §五 冲突与并行

以文首 `conflict:` 块为准（`writes_tables: []`、`workspace_paths: []`、`parallel_ok: true`）。本单只走 `ar` 角色票通道，**不占用共用 dev 通道**，不影响系统线在办 dev 单；但严禁借 `parallel_ok: true` 改任何代码或越界写文件。
