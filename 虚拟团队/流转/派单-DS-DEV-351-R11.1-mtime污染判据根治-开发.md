# 派单：DS-DEV-351 · R11.1 mtime 污染型表观倒挂判据根治（three_read.py 确定性污染识别）

> **单号**：DS-DEV-351
> **索引**：#678
> **台账回合**：PM-1502（立项）/ 结案预取 PM-1503
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（规则变更级：改 R11.1 判据口径，R11 必派）　**立单时间**：2026-12-21
> **优先级**：P1

---

## §零 前置状态核实确认（派单前必填）

- [x] 白名单检查：DS-DEV-351 非白名单，常规检查
- [x] 索引现状已读：#678 本单（派单时转为「已派发」）；#677（DS-DEV-350）已由 PM-1500 撤销→「暂缓」，单号不再复用
- [x] 台账最新回合已读：PM-1501（DS-DEV-349 受理+粗评 PASS / 结案提交 1b52e40）；确认 DS-DEV-350 撤销生效
- [x] 交付件 mtime：新单无历史交付件（正常）
- [x] 三源一致性：索引/台账/纲领口径一致（本单为全新单，三者一致指向红线段）
- [x] hm_map 专项核查：不涉及
- [x] **三源一致性确认**：一致

> **派单人确认**：我已完成上述核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-21

---

## §一 背景与事实（PM 独立核验，不采信自述）

1. **根因属实**（`orchestrator/v1/three_read.py`）：`_entry()` 第 431-432 行取裸 `p.stat().st_mtime`；`read_artifacts()` 第 462-464 行 `order_timing = "ok" if item["epoch"] >= o.stat().st_mtime else "inverted"`；`check()` 第 547-561 行对 `inverted` 两向处置（名单内 warning / 名单外 hold）。复核单的 mtime 一旦被工作区复原（git reset/restore、未跟踪件重写）刷新，就产生**表观倒挂**假 hold。
2. **已核案例 DS-QA-297**：`复核报告-DS-QA-297-*` 的 git 首次入库 `dea6d1d`（12-14 06:46:26，epoch 1797201986）；复核单现 mtime 晚于它（未跟踪，12-20 窗口被刷新）→ 报告「mtime 早于复核单」是**元数据污染**，非真实「未派先核」。
3. **上游**：用户 2026-12-21 点名「读文档内容，评估并派发任务单」，文档 = 本地工作区 `bridge/PM-提示词-R11判据根治-DS-QA-297mtime污染误报.md`（编制方另一会话，**其中的编号/水位/判官号是过期参考，一律以本派单与实时水位为准**）。
4. **前单 DS-DEV-350 已撤销**（PM-1500，用户点名撤销）：不得复用其号、不得恢复其派单文件；本单为重新立项。

## §二 影响面声明（05 §十.1，与验收项一一对应）

| 项 | 内容 |
|---|---|
| 目标文件 | 仅 `orchestrator/v1/three_read.py`（改 R11.1 判据分支 + 新增证据采集辅助函数 + 文件头 docstring 同步） |
| 新增测试 | `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py`（或 `..._351.py`，临时 git 仓库 fixture，不依赖真实 80 工作区状态） |
| 允许改动范围 | 上述两文件；只在 `read_artifacts()`/`check()` 的 R11.1 分支追加「污染识别」，**原两向逻辑对非污染情形逐字保留** |
| 禁止触碰 | `justified_exceptions.json` 及其 `_依据`（名单一字不动、DS-QA-297 不登记）；`load_exceptions()` 两向逻辑；`read_ledger`/`read_index`/`r11_exempt`/`_is_genuine_rollback`；索引/台账/流水/`state_map.py`；`touch`/改 mtime/改复核单内容；不得手工删 hold（由下一轮 advance 的 `resolve_hold` 自动清） |

## §三 验收门槛

### §三-A 正向门槛

- [ ] **A1 污染识别**：`report_git_epoch` 存在 + `report_sha_matches_git == true`（工作区报告 sha256 == 首次入库 blob sha256）+ 复核单/派单未跟踪（`order_tracked == false`）+ 复核单当前 mtime 落在某次 `git reflog`「reset: moving to」时刻的小邻域内（建议 ≤300s）→ 判 `mtime_polluted`：写 `warnings`（含「元数据污染 / 非真实倒挂 / 报 PM 追核」语义），**不进 `reasons`、不 hold**
- [ ] **A2 真倒挂不削弱（P1）**：无 reset 吻合 / 报告未入库 / sha 不匹配 / 复核单已跟踪 → 维持原判据（名单外 hold 停单）
- [ ] **A3 证据缺失从严回退**：git 命令失败、超时、解析异常、reflog 为空 → 回退原判据（hold），不得抛未捕获异常中断 advance
- [ ] **A4 确定性**：全部证据来自 git 客观事实 + 数值比较；**禁语义推理、禁外部网络服务**（延续 R2 / 05 §四）
- [ ] **A5 零回归**：`env -i` 全量 pytest **388 passed / 89 subtests / rc=0**（基线以当前 HEAD 实跑为准；如基线数已因新单变化须说明）
- [ ] **A6 实机收敛**：改码后以真实工作区对象（DS-QA-297 案）跑 `three_read` 返回 `ok=true` 且 warning 含污染说明；活动 hold 由下一轮 advance 自动 resolve；alarm 停刷（观测 ≥2 个 cron tick 或等价的确定性证据+说明）

### §三-B 反例门槛（必须写单测覆盖，不得只跑正例）

| # | 反例输入（怎么造） | 期望行为（必须保持原判/从严） |
|---|---|---|
| E1 | 报告已入库终稿 + 复核单未跟踪 + 复核单 mtime≈reset 时刻 | `ok=true`，warning 含污染说明，无 hold |
| E2 | 报告 mtime 早于复核单，但**无** reset 吻合 / 报告未入库 | 仍 `inverted` → 名单外 hold（P1 不削弱） |
| E3 | 真倒挂且 QA 在 `justified_exceptions` 名单内 | 仍 warning 不 hold（既判通道不变，名单不改） |
| E4 | git 命令失败 / reflog 空 / sha 不匹配 | 回退原判据 → hold（不得静默放行） |
| E5 | 报告 mtime 晚于复核单（正常序） | `ok=true`，无新增 warning |
| E6 | 全量 pytest | 388 passed 基线 0 失败 |

## §四 执行约束

- 不得改 `justified_exceptions.json`（含 `_依据`）；不得改权威三件（索引/台账既有回合/流水/`state_map.py`）；只追加自己的台账回合
- 新增字段仅为 `snapshot.artifacts` 的附加键（`epoch`/`mtime` 语义不动），不得破坏 board/wakeup/supervise 既有消费者
- `git add` 只能逐个点名本单文件（禁 `add .` / `add -A`）；入库由 PM 在结案提交时统一执行，dev 交付前不 commit 也可（若 commit 仅限本单两文件）
- 取证目录 `data/dsdev351/`（`data/` 永不进 git，结案同批清理）；交付前逐文件 `wc -c` 非零
- 交付件首行 `# 交付：DS-DEV-351 · …`，含三必答（数据口径/指标来源/未成交未执行记录）、E1–E6 实测命令与实际输出、影响面声明、MD5
- 遇 §三-B E2 在新判据下被误放行（判据削弱）立即停手报 PM

## §五 产出物清单

- [ ] `虚拟团队/流转/派单-DS-DEV-351-R11.1-mtime污染判据根治-开发.md`（本文件）
- [ ] `orchestrator/v1/three_read.py`（改码：证据采集 + 污染识别分支 + docstring）
- [ ] `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py`（E1–E6）
- [ ] `虚拟团队/流转/交付-DS-DEV-351-R11.1-mtime污染判据根治-开发.md`
- [ ] `虚拟团队/流转/patch-DS-DEV-351-R11.1-mtime污染判据根治-开发.patch`
- [ ] `orchestrator/v1/sessions/dev/DONE_DS-DEV-351.md`
- [ ] 台账回合（DEV-###）＋证据 `data/dsdev351/`（非零字节）

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线

| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 单号 `DS-DEV-*` 属系统线；改动在 `orchestrator/v1/three_read.py` + 新建 `orchestrator/v1/tests/test_r11_mtime_pollution*.py`；不触策略线 gate |

### ② 预取编号

| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM=1501、DS-DEV=350、DS-QA=330、系统线索引=677（派单时实查） |
| 预取本单 | DS-DEV-351（索引 #678） |
| 预取结案编号 | PM-1503（漂移则重算并说明） |
| R11 预取 | **DS-QA-331**（DS-QA-330 已用于 349 独立复评，不复用） |
| 锁定时点 | 2026-12-21 |

### ③ 结案判据（逐项可勾）

- [ ] 判据 1（对应 A1/E1）：污染识别通过
- [ ] 判据 2（对应 A2/E2/E3）：真倒挂不削弱，名单外仍 hold
- [ ] 判据 3（对应 A3/E4）：证据缺失从严回退
- [ ] 判据 4（对应 A4）：确定性（无网络/无语义推理）
- [ ] 判据 5（对应 A5/E6）：全量 pytest 388 passed 基线 0 失败
- [ ] 判据 6（对应 A6）：实机收敛（真实对象 ok=true + warning；活动 hold 自动 resolve）
- [ ] 独立复核：DS-QA-331 R11 PASS（R11 必派）　状态：☐ 通过 / ☐ 不通过
- **结案判定**：全部通过 → 结案放行提交；未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些，禁 `add .` / `add -A`）

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `orchestrator/v1/three_read.py` | 修改 | ☑ 属本单 |
| 2 | `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py` | 新增 | ☑ 属本单 |
| 3 | `虚拟团队/流转/派单-DS-DEV-351-*.md` | 新增 | ☑ 属本单 |
| 4 | `虚拟团队/流转/交付-DS-DEV-351-*.md` | 新增 | ☑ 属本单 |
| 5 | `虚拟团队/流转/patch-DS-DEV-351-*.patch` | 新增 | ☑ 属本单 |
| 6 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-351.md` | 新增 | ☑ 属本单 |
| 7 | `虚拟团队/流转/复核报告-DS-QA-331-*.md` + 复核单 | 新增 | ☑ 属本单 |
| 8 | 台账回合 + 索引 #678 状态/备注 | 追加/更新 | ☑ 属本单 |

> **边界声明**：结案提交仅覆盖上表；其余未结案改动（A 类游离审计件、cron churn 等）一律不纳入本次 commit。

---

*PM（本会话） · 2026-12-21 · PM-1502 · DS-DEV-351 派单（R11.1 mtime 污染判据根治）*
