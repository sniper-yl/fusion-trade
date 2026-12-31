```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_ticket.py", "scripts/seal_evidence_gate.py", "orchestrator/v1/tests/test_seal_evidence_gate.py"]
  parallel_ok: false
```

> ⛔ **【作废·PM-1803】** 用户 2026-12-31 指令：开发环境六件由外部顾问准星承接、相关票作废，不走 PM 派单。**本派单文件仅留档，禁止任何会话/角色据此认领、施工、验收或重出票。**


# 派单：DS-DEV-744 · 证据机检前置（734 补完：seal 前自动验验收项证据齐全 + 数字与产物一致，不齐当场退回不进粗评） · 开发

> **单号** DS-DEV-744｜**索引** #779｜**立单回合** PM-1801（2026-12-31）｜**状态：暂缓（立单待发，第 2 顺位）**
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**（R11 预取单号 `DS-QA-384`）
> **施工基线**：正式派发时由 PM 以当时 `master` HEAD 重定（**预计排在 `DS-DEV-736` 结案后**）｜**施工 worktree** `.worktrees/DS-DEV-744`（正式派发时建）
> **model_tier**：`strong`
> **来源**：用户 2026-12-31 指令「优先治本三件，顺序：1）DS-DEV-736 回执生命周期（暂缓解除，立刻派）；2）证据机检前置（734 补完：seal 前自动验验收项证据齐全+数字与产物一致，不齐当场退回不进粗评，PM 立单）；3）分段验收进派单模板（…，PM 立单）。三件结案后恢复业务单」
> **红线段**：系统线（dev 执行、qa 复核、PM 结案）；**本单当前只立单登记（索引「暂缓」），不建卡、不出票、不投 PENDING**；待第 1 顺位 `DS-DEV-736` 结案后由 PM 解除暂缓、重取 §二 指纹并派票施工。

## §零 前置状态核实与顺位约定

| 核查项 | 结论 | 时间/人 |
|---|---|---|
| 734 状态 | DS-DEV-734（#755，token 降本 + `form_precheck.py` 三档形式机检）**已结案**；本单为其**实质证据机检补完**（非形式标题补正） | PM / PM-1801 |
| 现状 seal 机检 | `queue_ticket.py` `check_delivery` L808 只调 `_check_matrix` 校验表头/E1–E5 存在与**字符串格式**（size/mtime 整数、MD5 32 hex 非全零、禁占位符），**不核对产物文件是否存在、不核表值与实算文件 size/MD5 是否一致、不验派单验收项编号覆盖** → 「5 行同一 pytest log」「摘要 1.41s≠产物 1.11s」「A1 实物被覆盖」可过 seal 进粗评（SL-DE-155.3 实证） | PM / PM-1801 |
| 顺位与文件冲突 | 本单改 `scripts/queue_ticket.py`（seal/check_delivery），与第 1 顺位 `DS-DEV-736` 同文件 → **`parallel_ok: false` 且第 2 顺位排队**：`DS-DEV-736` 结案后 PM 才解除本单「暂缓」、重取 §二 指纹、跑 `pre_dispatch_check` 并建卡出票；不在 736 在途时施工 | PM / PM-1801 |
| 编号 | `DS-DEV-744` 与索引 #779 未占用；R11 预取单号 `DS-QA-384` 未占用（复核派单时再取索引行） | PM / PM-1801 |
| 白名单 | 不在白名单 | PM / PM-1801 |

## §一 任务目标（补完 734：把「证据齐不齐、数字真不真」拦在 seal 前）

现状：`seal` 通过 → 写 `DONE_<tid>.md` 并写 `sessions/<role>/DONE_<tid>.md` → `advance` 收 DONE 推卡到 `pm-review` → 进 PM 粗评；坏证据直到粗评甚至 R11 才暴露，浪费人力。用户要求 **seal 前自动验**下列实质证据项，**不齐当场退回、不进粗评**：

### 1. 新增实质证据机检模块（建议新文件 `scripts/seal_evidence_gate.py`，由 `queue_ticket.py` 的 `check_delivery`/`cmd_seal` 在 seal 阶段调用）

在 `check_delivery` 结果列表中新增独立检查项（每项 `{item, ok, detail}`，失败计入 `all_ok=False`），至少实现：

- **E-1 产物存在 + 数字与产物一致（硬拦）**：对 Evidence Matrix 每一行（不限于 E1–E5，凡表格数据行 `E\d+` 均查）：
  - `产物路径` 列解析为文件：支持反引号包裹、多路径分隔（沿用 `close_release._normalize_artifact` 风格去反引号/按 `；;` 分隔；说明性非路径注记不计），**至少解析到 1 个实际文件路径**；相对路径依次在 **交付件所在 outbox 目录 / 仓库根（或 `--repo-root`）/ 执行 worktree** 解析，绝对路径原样核（但命中禁改红线域按原 K-1 处理）。一个路径都找不到或找不到文件 → **FAIL（报哪一行哪个路径 MISSING）**。
  - 找到实物后**实算 `size`（字节）与 `MD5`** 与该行声明值比对：`size` 必须**精确相等**，`MD5` 必须**精确相等**（大小写统一小写）；`mtime` 与实算文件 mtime 整数秒差 **≤1s**（容文件系统精度/复制 1 秒漂移，容差须在注释写明并单测 `2s` 差判失败）。不符 → **FAIL**，detail 打印「行号、期望 size/MD5/mtime vs 实算 size/MD5/mtime」。
  - 产物文件为空（0B，除已有 size>0 校验外）或指向目录 → FAIL；**禁读/改文件内容**：只读实算指纹，绝不改写交付件、产物或 patch 任何字节（证据数字零容忍代改）。
- **E-2 验收项证据覆盖齐全（硬拦）**：
  - 从本单派单件（`派单-{tid}-*.md` 或票面 `pointer` 指向的派单件）解析验收编号集合：识别 `## §三` / `## §四` 等验收门槛章节表格首列中的编号（支持 `C1…Cn`、`A1…An` 或 `C-1` 类常见写法，提取唯一排序集合）；若派单包含多张表，优先取「验收门槛/正向门槛」表的编号列（不要混入「§零 前置状态核实表」的行）。
  - 在交付件中核**每个验收编号都有对应证据落点**：该编号须出现在 ① Evidence Matrix 数据行（`E 项` 列或 `输出摘要`/`命令` 单元格内显式含该编号 token，如 `C3`）或 ② 交付件专门的「验收项 ↔ 证据映射」段/表中，且对应的产物路径非空；只出现「全部 PASS」一句而无逐项编号 → 判缺。**缺失编号列表打印在 detail**（如 `验收项证据缺失：A2、R4（或 C2）`）。
  - 反例口径同理：若派单有「反例门槛」表编号（R1..Rn），也纳入覆盖集合（与 C 编号合并或分列，不混同）。派单若**完全解析不到**编号表 → 该项记 **warning 不阻断**（兼容测试夹具/纯文档旧单），但 E-1 与 E-3 照常硬检；`detail` 必须写明「未解析到验收编号表，仅跳过覆盖项」。
- **E-3 禁止重复证据凑行（硬拦）**：E1–E5 五个核心行的**产物文件集合若全部完全相同**（即 E1–E5 引用的实算 MD5 集合去重后只有 1 个值，5 行全是同一份产物换写法/换摘要充数）→ **FAIL**（detail 指明 5 行同源同 MD5，要求不同验收项给各自实跑产物或合并映射并在映射表说明；若确属同一综合测试日志覆盖全部项，须由派单/交付映射表显式说明并由 E-2 逐项证据支撑，此例外如采纳须写明判据并配正反测试——默认从严：E1–E5 五行同源且摘要数字互相矛盾时必拒）。

### 2. 挂在 seal 前、当场退回、不进粗评

- 接入点：`scripts/queue_ticket.py` `check_delivery`（`require_receipt=False` 的 seal 调用与 `require_receipt=True` 的 monitor 体检共用同一 `results`）→ **seal 前就会跑新增检查项**：
  - `cmd_seal` 的 `all_ok` 为 False 时**沿用现有失败分支**：返回 rc=1、**不写 outbox `DONE_<tid>.md`、不写 `sessions/<role>/DONE_<tid>.md`**（已有 DONE 不得伪造）、产物原样保留在 outbox（不删文件）、**绝不写入 `bad/`**；按既有 `_note_seal_fail_on_ticket` 把失败项写回 claimed 票（`seal_fail_count` / `last_seal_fail`）并 `log_line(q, "seal_fail", ...)`，**票留在 `claimed/` 原地供执行方修证据后原地重跑 `seal`**（不使票回 inbox 触发新会话，也不丢 claimed）。
  - **保留重试机会语义**：与 `DS-DEV-736`（回执生命周期 D3/733 seal 重试退避）衔接——本单新增的 `seal_fail` 原因标签须可被 736 的「纯形式 vs 实质」分类识别为**实质证据失败**（item 名称前缀统一用 `证据实质-` 开头，如 `证据实质-产物指纹一致` / `证据实质-验收项覆盖` / `证据实质-禁重复凑行`），这样 736 落地后也不会被当作「纯形式项」绕过。
- **与 `form_precheck.py` 边界**：`form_precheck.py` 是 734 的**形式三档**（自动补标题/解释器、提示三必答），**不改它、不把它变成硬拦**；本单新增检查全部是**实质证据硬拦**，两者互不替代、不冲突。
- **可观测**：`seal` 打印新增检查项逐项 ✅/❌ 与缺失/不符明细；`log_line` 事件除 `seal_fail` 外可附 `failed` 项列表（现有字段即可，不改票 frontmatter 必填键）。

## §二 取件指纹（立单基线快照；正式派发前 PM 按当时 HEAD 重取刷新）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/queue_ticket.py` | 64347 | 1798610974 | `4b59dc0760ea6846debd4ed115495669` |

> **注意**：本表是立单时点快照（`master@998d9dfb` 口径；mtime 为当前文件 mtime）。第 1 顺位 `DS-DEV-736` 会修改 `scripts/queue_ticket.py`，故本单正式解除暂缓派发前，PM 必须用 `git show HEAD:scripts/queue_ticket.py` **重取并替换本表行**，再跑 `pre_dispatch_check.sh DS-DEV-744` PASS 后建卡出票。新增文件（`scripts/seal_evidence_gate.py`、`orchestrator/v1/tests/test_seal_evidence_gate.py`）不进表，交付件实算指纹列出。

## §三 实现约束（允许与禁改）

- 允许改：`scripts/queue_ticket.py`（接入新检查项 + `check_delivery` 返回值/文档同步）、新增 `scripts/seal_evidence_gate.py`、新增 `orchestrator/v1/tests/test_seal_evidence_gate.py`；既有 seal 相关测试若因夹具使用「假 size/MD5」而新规则合理挂掉，**只允许把夹具证据改成真实实算值**（禁放宽断言、禁删测、禁 skip/xfail），并逐处在交付件列出改动前后对比。
- **禁改**：`scripts/form_precheck.py`（734 三档不动）、`scripts/dispatch_template.md`（第 3 件范围）、`scripts/queue_monitor.py`（736 在改；seal 前挂点经 `check_delivery` 自然覆盖，不需改 monitor）、`scripts/conflict_check.py`、`orchestrator/v1/`（除 `orchestrator/v1/tests/` 下测试夹具实算化外不动）、`data/`、`纲领/`、台账/索引/流水。
- 不新增第三方依赖（哈希用标准库 `hashlib`）；不读全市场分钟库、不连任何外部服务；测试全部用 `/tmp` 临时目录与沙箱 Queue。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 正式派单 §二 指纹经 PM 刷新后 100% 一致；改动面仅 §三 允许面（新文件列实算指纹）；patch 对正式基线 `git apply --check` rc=0 |
| C2 | **E-1 指纹一致正反实测**：造真实产物文件填入正确 size/MD5/mtime → PASS；分别篡改表内 `size`（±1）、`MD5`（改 1 位 hex）、`mtime`（±10s）、删除产物文件（MISSING）、路径写不存在的文件 → **各至少 1 个用例全部 FAIL**，detail 含期望 vs 实算或缺失路径；seal 整跑返回 **rc=1、无 DONE（outbox 与 sessions 均无新增 DONE）、无 bad 写入、票仍在 claimed 且 `last_seal_fail` 记录失败项** |
| C3 | **原地重跑可恢复**：修正好表值/补齐真实产物后**原地重跑 `seal`** → rc=0、正常生成盖章 DONE（证明退回不销票、不走 monitor bad、无需人工捞票） |
| C4 | **E-2 覆盖实测**：派单含 `C1..C4`（或 `A1..A4` + `R1..R3`）表，交付件矩阵/映射段只覆盖部分编号 → FAIL 且 detail 列出缺失编号清单；补齐全部编号对应证据后 → 该项 PASS；无编号表的夹具派单 → 该项记 warning 通过且 `detail` 明示跳过 |
| C5 | **E-3 重复凑行实测**：E1–E5 五行指向同一文件同一 MD5（模拟 SL-DE-155.3「5 行同一 pytest」）→ 按实现判据拒绝（若实现默认全同源即拒，配该反例测试；若含综合日志例外，须同时给出「摘要数字互相矛盾必拒」与「合法映射放行」两组用例） |
| C6 | **实质标签不混纯形式**：新增检查 `item` 名均以 `证据实质-` 前缀标识；在含 DS-DEV-736 D3 纯形式放行逻辑的树上合并时，新增失败不会被当成「E 表表头/三必答/解释器」类纯形式自动补正或放行 |
| C7 | **既有回归**：`test_seal_patch_applied.py`、`test_dev360_fixes.py`、`test_dev362_auto_issue.py`、本单新测试及全量 `.venv/bin/python -m pytest orchestrator/v1/tests/ -q` 实跑（给出命令+输出摘要+rc）；零 skip/xfail 新增 |

## §五 反例门槛（必填）

| 编号 | 反例 | 预期 |
|---|---|---|
| R1 | 自动补正/代写证据 size、MD5、数字来凑过新闸 | 严禁，触碰档 3 红线 → 打回 |
| R2 | 退回时删 outbox 产物、把票移入 `bad/`、销票回 inbox 或直接写 DONE | 严禁，必须留 claimed + 原产物不动 + 零 DONE |
| R3 | 把 `form_precheck.py` 三档里的提示项（如三必答提示）升级为 seal 硬拦，扩大范围 | 越界 → 打回（只做 §一 三项实质证据闸） |
| R4 | 为实现数字一致检查去改 `form_precheck.py` / `queue_monitor.py` / `dispatch_template.md` 造成与 736 或第 3 件冲突 | 打回，改动面不得越界 |
| R5 | 生产 `_queue` 被测试写入或测试真去跑生产 seal | 越界 → 打回（全部沙箱） |

## §六 交付物与取证

- 交付件 `交付-DS-DEV-744-证据机检前置-seal前验收证据齐全与数字一致-开发.md`（首行 `# 交付：DS-DEV-744`、三必答、`## Evidence Matrix` 七列 E1–E5+ 且**本单交付物自身必须满足新闸 E-1/E-2**——开发须先用自己的 seal 闸自证一次并附输出）、patch、`DONE_DS-DEV-744.md`（仅 seal 生成）、outbox 证据目录（C2–C7 每场景命令 + 完整输出 + rc + 实算指纹日志）。

## §七 零越权边界

- 立单阶段（本回合）不建卡、不出票、不动任何代码/脚本；施工阶段仅在正式派发后由开发在 worktree 实现并交付。
- 不碰生产 `_queue` 真实票、不改 `form_precheck.py`、不提前做第 3 件模板改动；不代 PM 粗评/结案。

## §八 后续流程与恢复条件

- **解除暂缓派发条件（全部满足，PM 执行）**：① 第 1 顺位 `DS-DEV-736` 已**结案**；② PM 按当时 master HEAD 重取 §二 指纹回填并跑 `pre_dispatch_check.sh DS-DEV-744` PASS；③ 索引 #779 `暂缓 → 已派发`、台账记 `DS-DEV-744 已派发`、建卡（`--index-row 779`）出票并附提示词。
- 施工交付后五步照常：受理 → 粗评 → R11（`DS-QA-384`）→ 结案评审 → 结案。第 3 件 `DS-DEV-745` 在**本单派发后**按第 3 顺位跟进（可与其后段衔接，由 PM 按文件冲突把握；两单文件不重叠若并行须互不冲突）。

## §九 依据

- 用户 2026-12-31 指令「2）证据机检前置（734 补完：seal 前自动验验收项证据齐全+数字与产物一致，不齐当场退回不进粗评，PM 立单）」。
- 代码事实：`queue_ticket.py` `cmd_seal`（L1144–1205）调 `check_delivery(require_receipt=False)` → `_check_matrix`（L441–533）只做格式/占位符检查；`form_precheck.py`（734 产物，MD5 `4715cffd…`）只做形式三档。
- 现实案例：SL-DE-155.2/.3 粗评 FAIL 因「5 行同一 pytest 输出、摘要 1.41s≠产物 1.11s、A1 实物被覆盖成 3 天夹具参数、A1–A8 无逐项证据」直到粗评才暴露。

## §十 Git 结案提交锁定

- 归属线：系统线（结案人=PM；结案回合以结案时水位为准）。
- 交付物文件边界：`scripts/queue_ticket.py`、新增 `scripts/seal_evidence_gate.py`、新增 `orchestrator/v1/tests/test_seal_evidence_gate.py`（+ 交付件中列明并经确认的夹具实算化测试文件），及本单流转件（交付件/派单/粗评/复核报告/patch）。
- 开发只交付，不自行提交业务代码；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单（立单，暂缓待发·第 2 顺位） · 2026-12-31 · PM-1801 · DS-DEV-744*
