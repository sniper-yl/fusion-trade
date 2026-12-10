# 派单 · DS-DE-288 返工 · 生产调度落地与新鲜度实测

> **单号**：DS-DE-288（沿用原编号，返工不换新号）｜**索引**：#603｜**核收回合**：PM-1188｜**返工回合**：PM-1188
> **R11**：适用（生产调度变更 + 写库），预取 **DS-QA-252**（DS-QA-249 已被 QA-249 占用、DS-QA-250 已被 QA-250 占用、**DS-QA-251 已被 DS-DEV-087（PM-1191 立单）预取**，按只增不复用顺延）
> **结案预取**：**PM-1193**（PM-1186/1187/1189/1190/1191 已被占用，PM-1188 为本核收+返工回合，**PM-1192 已被 DS-DEV-087 预取**，故 PM-1193 为下一可用结案号，再之后从 PM-1194 顺延）
> **派发角色**：项目经理（PM）　**承接角色**：数据工程　**任务性质**：P0 返工（生产侧落地 + 新鲜度实测）
> **性质**：上一轮交付 PM 核收 = **PARTIAL 未通过入库**（E3 未全过、E4 未过、R2/R3 未拒），本单只补这两块，不重做已过的部分
> **依据**：用户 2026-12-09 视觉核对反馈第 2 类问题「数据定时任务和新鲜度有问题的要修补」；`粗评-DS-DE-288-数据源补充与定时任务新鲜度修补-PM.md`（PM-1188）

## §零 前置状态核实确认

| 核查项 | 核查结果 |
|---|---|
| 白名单检查 | `虚拟团队/白名单.md` 无 DS-DE-288 → 非白名单单，三读一核非强制；PM 仍按索引/台账/交付件三源核过 |
| 读索引实行 | 系统线任务表 **#603 DS-DE-288 状态=已派发**；DS-DEV-086 #602=复核通过（返工已收 R11 QA-250 PASS） |
| 读台账最新回合 | PM-1187（DS-DEV-086 返工受理+粗评）→ QA-250（DS-QA-248 返工 R11 PASS）→ PM-1189（DS-DEV-086 结案评审）；PM-1188 为本次核收回合 |
| 读交付件 mtime | `交付-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md` 已落盘（PM-1188 已核收）；取证 `data/dsde288/` **49 件、0 空件** |
| 三源一致性 | ✅ 索引=台账=交付件（数据侧交付事实一致；差异项已在粗评件如实登记，不倒账） |
| PM 独立实测 | 生产库 md5 `faa0997371be679d04a043febb7b5a98` 未变；`pytest test_dsde288_sources.py test_dsde288_scheduled.py` = **11 passed**；4 个新接口线上实测 200 且字段齐全；`stock_limit_up/lianban/market_snapshot` 实测仍 2026-12-04、`position_snapshot` 仍 2026-11-03(prod)/2026-10-30(sim) |
| **派单人确认** | 已完成上述核查，三源一致，同意派单。PM · 2026-12-09 · PM-1188 |

## §一 任务目标（只补两块，其余不重做）

上一轮 **E1/E2/E5/E6 已通过**（5 实例接口真实数据、取证齐全、红线未动），**本返工不重做、不得改动已接好的口径与字段**。本单只解决：

1. **生产调度落地**（上轮 E3 缺口）：把 repo 侧的 systemd/调度补丁**装到运行环境**并验证，再跑一遍真实链路。
2. **新鲜度实测恢复**（上轮 E4 缺口）：让滞后表在库内**真的推进**到应到的交易日，并逐项说明仍未推进项的客观原因与归属。

## §二 上一轮漏洞 → 本返工针对性硬化

1. **漏洞（E3）**：repo 里改了 `fusiontrader-daily-chain.service` / `fusiontrader-postclose.service`，但**已安装 `/etc/systemd/system/*.service` 仍是旧内容**（PM 亲测：无 `After/Wants=fusiontrader-dsde242-adjfactor`，`StartLimitIntervalSec/Burst` 仍在 `[Service]`），未 `daemon-reload`、未跑生产全链 → **本返工 F1/F2 强制装+reload+跑链**，并给「装前备份/回滚点」取证。
2. **漏洞（E4）**：交付件把滞后项归为「数据层状态/非本单范围/等下轮调度」登记，未处置完成 → **本返工 F3 要求库内日期真的推进**；客观无法推进的，逐条给命令 + 实测输出 + 归属单号，不得只写「等调度」。
3. **口径不清**：monitor 通过项 **4/25**（交付件）vs **5/27**（派单）口径差异未解释；`position_snapshot` prod=2026-11-03 / sim=2026-10-30 两库不一致，而 `/api/attr/piebox` asof 取 2026-10-30 → 本返工 F3-④/F3-⑤ 要求给可复跑命令与统一口径声明。

## §三 验收门槛

### §三-A 正向门槛

- [ ] **F1 systemd 落地**：repo 补丁装入 `/etc/systemd/system/`（**装前备份原文件并留回滚点**）→ `systemctl daemon-reload` → `systemctl cat fusiontrader-daily-chain.service fusiontrader-postclose.service` 实测含新 `After/Wants` 且 `StartLimit*` 位于 `[Unit]` → `systemd-analyze verify` 无新增告警。
- [ ] **F2 生产全链实跑**：跑完整 `run_daily_chain.py`（S0b→S1→S2→S2b→S7→S_fetch_*→S4→S5），取证 `data/daily_chain/run_*.json` + 退出码 + S4/S5 实测输出；**失败项如实给错误与归属，不得谎报全绿**。
- [ ] **F3 新鲜度库内实测推进**（逐项给 `select max(...)` 实测）：
  - ① `stock_limit_up` / `stock_lianban` / `stock_zhaaban` / `market_snapshot` 推进到 `stock_daily` 最新交易日（当前均为 2026-12-04，`stock_daily`=2026-12-08）；
  - ② `position_snapshot` 经 `S_refresh_position_snapshot` **实跑**：可推进则给出新 `snapshot_date`；**外部持仓变更无法验证时必须 fail-closed 不落快照**（取证「未推进 + 原因」也算如实结论，但须说明）；
  - ③ `S_sync_account_snapshot` 实跑并给实测输出；
  - ④ monitor 通过项**实测提升**（给复跑命令与总数），并逐项列仍未通过项及其归属（本单修/他单/外部源）；
  - ⑤ 解释 **4/25 vs 5/27** 口径差异（阈值定义 + 表数分母）与 **prod/sim 两库 `position_snapshot` 不一致**、以及 `/api/attr/piebox` 取数应读哪库的**口径声明**。
- [ ] **F4 已接接口不回归**：`/api/sector/quad`、`/api/attr/piebox`、`/api/backtest/equity?run_id=s3_threshold`、`/api/backtest/parameter-grid` 复测仍 200 且字段/口径**与上轮一致**（`value=annual_return_pct`、`value_unit=percent`、x=5 日涨幅百分数、y=资金流亿元、`verification_status` 保留）。
- [ ] **F5 取证**：新证据落 `data/dsde288r/`（**不得删/覆盖 `data/dsde288/` 既有件**），逐文件非零；生产库 `data/fusiontrader.db` + `data/fusiontrader_sim.db` **写前/写后 md5 对照**；`git diff --check` 无输出；相关单测实跑。
- [ ] **F6 不动红线**：写库前 `scripts/db_snapshot.py` 留回滚点；不造数、不填 0、不 mock；`ADJ_READY_MIN=5000` 不得降；既有清洗/指标口径不得改（`sector_quad` 的 equal_weight_by_stock、`attr` 的 snapshot_date 当日 close 口径**保持不动**）。

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 只改 repo 的 unit 文件，不装/不 reload 就自称「已修复」 | 拒绝——必须给 `systemctl cat` 实测含新 `After/Wants` + daemon-reload 日志 |
| R2 | 跑 `S_refresh_position_snapshot` 时外部持仓变更无法验证 | fail-closed：不落快照、不造持仓，如实报「未推进 + 原因」，不得插值/沿用旧价填新日期 |
| R3 | 把 monitor `4/25` 与派单 `5/27` 混算成一个数字交差 | 拒绝——必须给同口径可复跑命令 + 分母差异说明 |
| R4 | 装 unit / 跑生产链前不留备份与回滚点 | 拒绝——写前快照 + 备份文件路径留证，缺一即不通过 |
| R5 | 为了让曲线好看，把 `bt:perf:curve` 换成正收益样本或改口径 | 拒绝——禁止造数/改口径，`verification_status` 标注必须保留 |

**判定**：五条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 结论分档

- 全部通过 → PASS，进 R11（DS-QA-252）
- 部分通过 → 如实列出未过项，不谎报
- 任一反例未拒 → FAIL，再返工

## §五 执行约束

1. **不碰前端代码**（渲染/着色归 DS-DEV-086 返工单）；不改原型 `ui-prototype/`。
2. **不改** `虚拟团队/`（台账/索引/角色文件/派单文件/其他任务单/已结案交付件）；**不 commit/push**（PM 结案时统一显式点名提交，推送只走 `git push gitea HEAD:master`）。
3. **禁 `git add .` / `git add -A`**；未跟踪文件逐个点名 add；`data/` 永不进 git。
4. **红线**：**禁在仓库内跑 `orchestrator/v1/test_done_guard.py` 或整套 v1 单测**（会删 `state/`、`sessions/`、`done_inbox/`、`tasks/rejected/`）；禁全表扫/`integrity_check`/`count(*)` 分钟线库，分钟线库只准只读 URI 按日期范围查。
5. **`data/fusiontrader.db` 约 128G、活跃生产库**：写库前必走 `scripts/db_snapshot.py`（禁 `shutil.copy2`/`cp` 复制活跃库）。
6. **DONE 回执只能由你的会话自落** `orchestrator/v1/sessions/de/DONE_DS-DE-288.md`（front-matter `task_id: DS-DE-288` / `stage: dev` / `role: de`；**目录按角色 = de**，PM 已于 2026-12-09 12:32 投 PENDING `sessions/de/PENDING_DS-DE-288.md`，mtime 12:32:15）；PM 不代写；**PENDING 投递前不要先落 DONE**（mtime 须晚于 PENDING）。
7. 会话卫生：回合内禁在聊天粘大图/长产物，取证落文件；回合精简（避免长上下文 400）。
8. 模型余额不足/会话故障 → 如实报 PM，不硬撑、不谎报。

## §六 交付物与取证

1. 交付件 `虚拟团队/流转/交付-DS-DE-288-返工-生产调度落地与新鲜度实测-数据工程.md` 落 `虚拟团队/流转/`，三必答齐全（真实命令 + 实际输出；取证非零；md5 对照）。
2. 取证 `data/dsde288r/`：systemd 装前备份与 `systemctl cat`/`daemon-reload`/`systemd-analyze` 输出、`run_*.json` 全链结果、各滞后表 `max()` 实测前后对照、monitor 复跑输出、position_snapshot 实跑/fail-closed 证据、md5 前后对照、pytest 输出。
3. DONE：PM 推卡投 PENDING 后由你的会话自落（见 §五.6；**PM 已于 2026-12-09 12:32:15 投 `orchestrator/v1/sessions/de/PENDING_DS-DE-288.md`**，你的 DONE 须落 `orchestrator/v1/sessions/de/DONE_DS-DE-288.md`，front-matter `task_id: DS-DE-288` / `stage: dev` / `role: de`，mtime 晚于 12:32:15）。

## §七 零越权边界

- 不碰前端、不判 gate、不碰策略线、不写 `复核报告-*`（R11 归测试质量）。
- 不改既有交付件正文（只新增本返工交付件）；不删旧取证目录。
- 不把 E1/E2 已过的接口口径「顺手优化」——那是另一张单的判据变更。

## §八 后续流程

数据工程返工交付 → PM 逐项核对（F1~F6，PM 自查非独立复核）→ R11 **DS-QA-252** 独立复核 → 与 DS-DEV-086 返工（已复核通过，索引 #602）并行 → **用户逐页视觉确认 8788 且说「一致」才结案**。
**结案门**：DS-QA-252 PASS + DS-DE-288 返工 PASS + DS-DEV-086（返工已复核通过）+ 用户逐页视觉确认说「一致」。R11 PASS 与 PM 粗评均不替代用户视觉确认。

## §九 依据

- 用户 2026-12-09 轮首 PM 指令（视觉核对不一致 + 4 类问题方向：缺失数据补充 / 定时任务与新鲜度修补 / 二级菜单错行 / 热力图漏斗图着色）
- `粗评-DS-DE-288-数据源补充与定时任务新鲜度修补-PM.md`（PM-1188，核收 PARTIAL 未通过入库，含 PM 独立实测）
- `交付-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md`（上轮交付，E1/E2/E5/E6 已过的部分不重做）
- `派单-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md`（原单，§三 判据 E1~E6 + R1~R4）
- 用户 2026-12-09 验收口径强化（PM-1186）：粗评与测试复核均须对照原型逐页测试

## §十 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| ① 归属线 | 协调线（结案人=PM） |
| ② 预取编号 | 结案预取 **PM-1193** |
| ③ 结案判据 | §三 F1~F6 全过 + 反例 R1~R5 全拒 + R11 **DS-QA-252** PASS |
| ④ 交付物边界 | 本单产出/改动文件清单（结案时显式逐个 add，禁 `add .`/`add -A`） |

*项目经理（PM） · 2026-12-09 · PM-1188 · DS-DE-288 返工派单*