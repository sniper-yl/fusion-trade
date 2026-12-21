# 派单：DS-DEV-349 · doc_maintenance_check 第 6 项升级 A/B/C 自动分类

> **单号**：DS-DEV-349
> **索引**：#676
> **台账回合**：PM-1498（立项）/ 本单交付后 PM-1499（结案）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单　**立单时间**：2026-12-21
> **优先级**：P2　**R11**：适用（代码改动），预取 **DS-QA-329**

---

## §零 前置状态核实确认（派单前必填）

- [x] 白名单检查通过（DS-DEV-349 非白名单，常规检查）
- [x] 索引实行已读，状态确认：#676 本单（立项时暂缓，派单转已派发）
- [x] 台账最新回合已读，关键记录：PM-1498（版本控制边界规约落地，145 文件入库 commit `226c5dd`）
- [x] 交付件/报告 mtime 已读：新单无历史交付件（正常，派单前无交付件）
- [x] 三源一致性确认：一致（索引/台账/versioning_policy.md 三者指向同一边界规约）
- [x] hm_map 专项核查（如涉及）：不涉及
- [x] **三源一致性确认**：一致

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-21

---

## §一 任务目标

把 `scripts/doc_maintenance_check.py` 第 6 项（备份与 git 同步检查）从「一律 INFO：有 N 处未提交改动」升级为**按 `orchestrator/v1/config/versioning_policy.md` 自动区分 A/B/C 三类**，使自检能直接告诉运维「哪些是审计缺失（要处理）、哪些是机器噪声（已 ignore）、哪些是 cron 固有 churn（正常）」，避免后续会话反复人工裁决 256 处游离。

## §二 前两次漏洞 → 本单针对性硬化

- **漏洞 1**：第 6 项只报总数（N 处未提交），不区分性质。运维看到「256」无法判断是审计缺失还是机器噪声。
- **漏洞 2**：`versioning_policy.md` 已落地（PM-1498），但自检脚本不消费它，两者脱节——边界规约形同虚设。
- **硬化**：脚本第 6 项读 `versioning_policy.md`（或其分类清单），对 `git status --short` 逐文件归类，输出 A/B/C 三类计数与明细。

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] 脚本第 6 项能读 `versioning_policy.md` 的 A/B/C 分类，对 `git status --short` 逐文件归类
- [ ] A 类（审计件：receipts/DONE_*、sessions/DONE_*、tasks/{done,rejected,check,archive}、state/{todo,hold}、rejected_*、bridge/recon、流转审计件）出现在 status 未跟踪 → **WARN**（审计证据缺失，须处理）
- [ ] B 类（机器态：wakeup.jsonl、zcode_app/、bridge heartbeat/watchdog、chain_probe、agents_runtime、advance_cron.last_rc、state_views、oneshot、*.log.[0-9]、*.mtime_log）**被 ignore 却出现在工作区** → **WARN**（ignore 失效）
- [ ] C 类（已跟踪 cron 态：tasks/done 卡、history.jsonl/alarm.jsonl 写回、hold/_resolved）→ **INFO**（固有 churn，正常）
- [ ] 脚本**不硬编码**分类清单，以 `versioning_policy.md` 为唯一源（改分类只需改 policy 文件，脚本自动跟随）

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 伪造一个 A 类审计件未跟踪（如 `orchestrator/v1/state/receipts/DONE_FAKE.md`） | 脚本第 6 项报 **WARN**（审计证据缺失），不是 INFO |
| R2 | 把一个 B 类文件从 `.gitignore` 移除（如 `orchestrator/v1/state/wakeup.jsonl`）使其出现在 status | 脚本报 **WARN**（ignore 失效，机器态游离） |
| R3 | 仅 C 类改动（只改已跟踪 `tasks/done/*.json` + `history.jsonl`） | 脚本报 **INFO**，不误报 WARN |

**判定**：三条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 结论分档

- PASS：A/B/C 三类自动区分成立，R1/R2/R3 反例全过，脚本以 versioning_policy 为唯一源。
- FAIL：仍一律 INFO，或硬编码分类，或反例未验。

## §五 执行约束

- ❌ 禁止用「N/N 通过」代替范围声明；交付件须写明覆盖了什么、没覆盖什么。
- 📏 改动聚焦 `scripts/doc_maintenance_check.py` 第 6 项；分类清单**不硬编码**，从 `versioning_policy.md` 解析（或读其 §1/§2 表格）。
- 🚫 禁 `git add .` / `git add -A`；禁改动 versioning_policy.md 正文（本单只消费它）。
- 🔒 边界：只改自检脚本，不改 orchestrator 运行逻辑、不改 .gitignore、不改任何在办单。

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.md`（含 R1/R2/R3 反例证据：命令 + 输出）
- patch：`虚拟团队/流转/patch-DS-DEV-349-*.patch`
- 代码：`scripts/doc_maintenance_check.py`（第 6 项改造）
- 取证：R1/R2/R3 三条反例各跑一次，贴命令 + 脚本输出（A→WARN / B→WARN / C→INFO）

## §七 零越权边界

- 不改 versioning_policy.md 正文（它是边界唯一源，本单只读消费）
- 不改 orchestrator 运行逻辑、不改 .gitignore、不改任何在办单状态
- 不判 gate、不写复核报告（R11 由 DS-QA-329 独立承担）

## §八 后续流程

- 开发交付 → PM 粗评 → 派 R11 DS-QA-329 独立复核 → 结案评审 → PM 结案提交（PM-1499）

## §九 依据

- PM-1498 台账回合（版本控制边界规约落地，commit `226c5dd`）
- `orchestrator/v1/config/versioning_policy.md`（A/B/C 边界唯一源）
- `scripts/doc_maintenance_check.py` 第 6 项（现状：一律 INFO）

## §十 Git 结案提交锁定（派单时预填）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 系统线 DS-DEV-349，交付物为 scripts/ 代码 + 流转审计件 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1498（AGENTS.md 守卫条款已提交，HEAD `9685ab8`） |
| 预取结案编号 | **PM-1499** |
| 锁定时点 | 2026-12-21 |

### ③ 结案判据
- [ ] 判据 1：脚本第 6 项按 versioning_policy 自动区分 A/B/C（对应 §三-A）
- [ ] 判据 2：R1/R2/R3 反例全过（A→WARN / B→WARN / C→INFO）
- [ ] 判据 3：分类清单不硬编码，以 versioning_policy.md 为唯一源
- [ ] 独立复核：DS-QA-329　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | scripts/doc_maintenance_check.py | 修改 | ☑ 属本单 |
| 2 | 虚拟团队/流转/交付-DS-DEV-349-*.md | 新增 | ☑ 属本单 |
| 3 | 虚拟团队/流转/patch-DS-DEV-349-*.patch | 新增 | ☑ 属本单 |
| 4 | 虚拟团队/流转/复核报告-DS-QA-329-*.md | 新增（R11） | ☑ 属本单 |
> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动一律不纳入。

---

*PM 派单 · 2026-12-21 · DS-DEV-349*
