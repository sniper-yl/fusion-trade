# 派单：DS-DEV-352 · 自动流转闭环前置：DONE 阶段盲判据根治 + `zcode_oneshot` 推 dev/de/pm（含 M6 观测）

> **单号**：DS-DEV-352（裁定-DS-QA-331 §四 预留号）　**索引**：#680　**台账回合**：PM-1510（派单）/ PM-1511（结案预取）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：缺陷根治 + 适配器链配置推广（代码 + 配置 + 回归）　**立单时间**：2026-12-22
> **优先级**：P0（自动流转闭环硬前置）　**R11**：适用（代码 + 配置改动），预取 **DS-QA-333**

---

## §零 前置状态核实确认（PM 已核）

- [x] 白名单检查：非白名单（`pre_dispatch_check.sh` §0 通过）
- [x] 索引实行已读：系统线任务表 1–4999 段**非结案仅 4 行**——#641 DS-DEV-314（已派发）、#642 DS-DEV-315（暂缓）、#643 DS-DE-295（暂缓）、#677 DS-DEV-350（暂缓）；**无同主题在办单**，无文件交集（314 为 `web/src/*`）
- [x] 台账最新回合已读：PM 回合水位 max = **PM-1509**（DS-DEV-314 结案预取）→ 本回合 **PM-1510**
- [x] 交付件/报告 mtime：新单无历史交付件（正常）
- [x] 三源一致性：一致（`pre_dispatch_check.sh DS-DEV-352` **rc=0**，人工判定 y）
- [x] 编号水位实查：DS-DEV 目录 max = 351（352 未落卡）；DS-QA max = 332（314 的 R11 预取已占）→ 本单 R11 取 **DS-QA-333**
- [x] 基线：HEAD `a4bb169`（= gitea `refs/heads/master`），staged 0
- [x] 代码事实复核（PM 亲验，见 §二）
- [x] **可行性确认**：两处 `stage` 均在调用点作用域内（`wakeup.py:455` 用 `stg`、`:691` 用 `stage`；`zcode_oneshot.py:259` 在 `deliver(role, task_id, pointer_path, stage)` 内）→ 改造**不需要跨层传参**

> **派单人确认**：核查全过，同意派单。　**派单人/时间**：PM · 2026-12-22

---

## §一 任务目标（同一单交付两件，理由见 §一-丙）

### 甲、D1 根治：DONE 判定由「单号键」改为「(单号, 阶段) 复合键」

现状（缺陷）：`wakeup.py::_done_landed(task_id, role)` 与 `adapters/zcode_oneshot.py::_done_exists(task_id, role)` **均不看阶段**，任一 `DONE_*<单号>*` 落盘即判「已完成」。dev 阶段回执会让同单的 test / pm-review 阶段被判 completed → **静默假成功**（DS-DEV-351 实测：2026-12-21 23:05–23:25 五次 `skipped_duplicate=True`，`sessions/qa/` 无 DONE，QA 从未被真正唤起）。

要求：
1. 两处判定**口径必须一致**（抽同一函数或同一实现，禁各写一套）；
2. 判据键 = `(task_id, stage)`；阶段证据可用回执 frontmatter `stage:`（存量样本 `state/receipts/DONE_DS-DEV-351.md` 含 `stage: dev`），**也可用等效可信来源**（卡片所在 `tasks/` 目录、`escalations.jsonl` 的 episode stage 等）——由开发选型，但须在交付件写明「为何该来源不可被伪造/错认」；
3. **fail-safe 方向定死**：证据不足以证明「本阶段已完成」时一律判**未完成**（宁可重复投递，由既有进程存活守卫 + 墙钟护栏 + backoff/max_wakes 兜住），**严禁静默跳过**；
4. 反向也要守住：真已完成（本阶段回执在案）必须判 completed，不得因过度 fail-safe 造成无限重投。

### 乙、`zcode_oneshot` 推 dev / de / pm

`orchestrator/v1/config/agents.yaml` 中把 `zcode_oneshot` 前置到 **dev / de / pm** 三角色适配器链首位；`qa` 保持现状；`ar / guardian / supervisor` **不动**；各角色 `zcode_app → orca_cli → fs_queue` 兜底顺序不变。

### 丙、为何两件同单（不拆）

1. D1 是推广的**硬前置**：不修 D1 就推 dev/de/pm，等于把「静默假成功」从 1 个角色扩散到 4 个角色，收益为负；
2. 二者同属 orchestrator 适配层、同一文件族（`wakeup.py` / `zcode_oneshot.py` / `agents.yaml`），拆单会产生「352 未结案则 353 不能动」的假依赖，且 R11 要跑两轮；
3. 真实链路证据天然由本单自身生命周期产生（dev → test → pm-review 三段后续均走 oneshot 投递），拆单反而拿不到。

---

## §二 代码事实（派单时 PM 已复核）

| # | 位置 | 事实 |
|---|---|---|
| 1 | `orchestrator/v1/wakeup.py:394` | `_done_landed(task_id, role)` 双路径匹配（精确名 `DONE_<tid>.md` / `DONE_<role>_<tid>.md` + 含单号），**无 stage** |
| 2 | `orchestrator/v1/wakeup.py:455` | 调用点：episode 解除判定，`stg = r.get("stage")` **在作用域** |
| 3 | `orchestrator/v1/wakeup.py:691` | 调用点：等待投递结果判定，`stage` **在作用域** |
| 4 | `orchestrator/v1/adapters/zcode_oneshot.py:86-107` | `_done_exists(task_id, role)`：`candidates = [state/receipts, sessions/<role>]`，命中 `p.name in exact or (p.name.startswith("DONE_") and task_id in p.name)` → **阶段盲** |
| 5 | `orchestrator/v1/adapters/zcode_oneshot.py:257-295` | `deliver(role, task_id, pointer_path, stage)` 内 `if _done_exists(task_id, role): ... skip` → stage 可得 |
| 6 | `orchestrator/v1/state/receipts/DONE_DS-DEV-351.md` | frontmatter 含 `task_id / stage: dev / role / created_at / done_at` |
| 7 | `orchestrator/v1/sessions/qa/DONE_DS-QA-331.md` | frontmatter **仅** `task_id / role`（无 stage） |
| 8 | `orchestrator/v1/state/receipts/` | 存量回执 **88 份**，格式不齐（须向后兼容） |
| 9 | `orchestrator/v1/safeio.py:18` | `V1_ROOT` 由文件位置推导，**不可用环境变量覆盖** → 沙箱须 `monkeypatch safeio.V1_ROOT`（既有 `tests/test_zcode_oneshot.py` 的 `WakeupSandbox` 已是此法） |
| 10 | `orchestrator/v1/config/agents.yaml:12-48` | 现链：qa = oneshot→app→orca→fs；dev/de/pm/ar/guardian/supervisor 首位均为 `zcode_app` |

---

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **A1** `_done_landed` 与 `_done_exists` 改为 `(task_id, stage)` 判定且**共用同一实现/同一口径**（交付件给出函数位置对照）
- [ ] **A2** DS-DEV-351 场景复现用例必过：同单 dev 回执已在案 → test 阶段首次投递**必须 spawn**（不得 `skipped_duplicate`）
- [ ] **A3** 存量 88 份回执向后兼容：无 `stage` 字段的回执不得产生假「已完成」；无法归属阶段时判未完成并留一条可观测日志
- [ ] **A4** `agents.yaml`：dev / de / pm 链首 = `zcode_oneshot`；qa 不变；ar / guardian / supervisor 不变；兜底顺序不变（给出 diff）
- [ ] **A5** 沙箱 e2e：同一单号连续三阶段（dev → test → pm-review）在沙箱内各段**独立 spawn + 独立 DONE**，`wakeup.jsonl` 三段均有 `delivered`，无假跳过
- [ ] **A6** M6 观测交付：给出 24h 观测方案（判据命令 + 采集字段 + 判读口径），并附 A5 沙箱 e2e 证据；**真实 24h 判定不在本单**（挂 PM 结案后观察期，见 §八）

### §三-B 反例门槛（不得少于 4 条）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | 旧 dev 阶段 `DONE_<tid>.md` 在案 + 同单 test 阶段首次投递 | 必须 spawn；`wakeup.jsonl` 不得出现 `skipped_duplicate=True` |
| R2 | legacy 回执（无 `stage` 字段）+ 当前阶段未完成 | 不得判 completed；重投由既有守卫兜住 |
| R3 | 同 `(task_id, stage)` 已有存活进程 | 仍不重复 spawn（进程存活守卫不得被新判据绕过） |
| R4 | 墙钟超时（`FT_ZCODE_ONESHOT_MAX_RUNTIME_S=7200`）且无本阶段 DONE | killpg + 重 spawn（计 n），既有护栏不得漏触发 |
| R5 | 本阶段回执确在案 | 必须判 completed，不得无限重投（防过度 fail-safe） |

### §三-C 回归

- [ ] **全量** `pytest orchestrator/v1/tests/` 亲跑（不只本单新增用例），记录总数/通过/失败，失败须与基线逐一对照说明
- [ ] `tests/test_zcode_oneshot.py`、`tests/test_wakeup.py`、`tests/test_wakeup_completion_contract.py`、`tests/test_wakeup_pointer_stage.py` 全绿
- [ ] `python scripts/doc_maintenance_check.py` rc=0（若本单动过流转件）

---

## §四 结论分档

- **PASS**：§三-A/B/C 全过；改动文件仅限 §十-④ 清单。
- **FAIL**：出现任一——(a) 两处判定口径不一致；(b) 仍存在阶段盲命中；(c) 新判据破坏进程存活/墙钟护栏；(d) 真实 v1 目录被写入伪造 DONE；(e) 改动越界（含顺手修 D2/D3/D4 或推 ar/guardian/supervisor）。

---

## §五 执行约束

- 📏 改动聚焦：`orchestrator/v1/wakeup.py`、`orchestrator/v1/adapters/zcode_oneshot.py`、`orchestrator/v1/config/agents.yaml` + 测试文件
- 🚫 **禁在真实 `orchestrator/v1/state/` 与 `sessions/` 下伪造 DONE 做验证**（会污染审计链与 `wakeup.jsonl`）；沙箱一律 `monkeypatch safeio.V1_ROOT` 或 `/tmp` 副本（结案同批删除）
- 🚫 禁 `git add .` / `git add -A`；禁动 `data/`、禁碰分钟线库
- 🔙 **必须给回滚步骤**：`agents.yaml` 三角色删去 `zcode_oneshot` 行即回落 `zcode_app`（写进交付件，PM 结案后 24h 观察期内可用）
- 🧊 保留既有语义不动：`DEFAULT_MODE=guarded`、`FT_ZCODE_ONESHOT_MAX_RUNTIME_S=7200`、`DONE` 为唯一完成判据（DS-DEV-343 契约）
- 📤 **非 PM worktree 交接硬规则**：patch + 交付件 + 测试输出摘要须同批导出到 PM 主仓 `虚拟团队/流转/`，否则视为未交付（纲领 05 §一）

---

## §六 交付物与取证

1. 交付件：`虚拟团队/流转/交付-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md`
   - 必含：A1–A6 逐条映射证据、R1–R5 反例实测、全量 pytest 结果、`agents.yaml` diff、回滚步骤、M6 观测方案
2. patch：`虚拟团队/流转/patch-DS-DEV-352-*.patch`（含 MD5）
3. 沙箱 e2e 日志：`wakeup.jsonl` 三段取证（路径 + 行号 + 时间戳）
4. 开发回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`（**须带 `stage: dev`**，与本次修复后的契约自洽）

---

## §七 零越权边界

- ❌ 不修 **D2 / D3 / D4**（`three_read.subject_level` 他人署名误判 / 读③交付件口径 + QA 状态词语义 / `dispatch --id --stage` 人工唤起入口）——按裁定-DS-QA-331 §四**保持待派**，本单不夹带
- ❌ 不推 ar / guardian / supervisor 到 oneshot
- ❌ 不改 `DONE` 命名契约主体；如需扩展 frontmatter 字段，必须向后兼容 88 份存量回执
- ❌ 不判 gate、不写 `复核报告-*.md`（R11 由 DS-QA-333 独立承担）、不写索引/台账
- ❌ 不并入 DS-DEV-345 阶段 2（用户已定为后续）

---

## §八 后续流程

开发交付 → PM 受理 + 粗评（亲跑 R1–R5 与全量 pytest）→ 派 R11 **DS-QA-333** → 结案评审 → PM 结案提交（**PM-1511**）。
**M6 判定**：本单只交付「判据 + 观测方案 + 沙箱 e2e」；真实链路「连续 24h 零人工介入全链 ≥1 单」由 PM 在结案后观察期判定，观察期内一旦出现假跳过/静默失败，按 §五 回滚并另立单。
**后续单**：DS-DEV-345 阶段 2、Gap-3、D2/D3/D4 —— 均待用户点名，不在本单范围。

---

## §九 依据与业界参考

**依据**：① 用户 2026-12-22 点名「做 Gap-1——把 zcode_oneshot 从 qa 灰度推到 dev/de/pm」；② 裁定-DS-QA-331 §四 D1（P0，登记于 2026-12-21 PM-1507，明确「→ DS-DEV-352 范围，尚未派单」）；③ `agents.yaml:25-28` 自身注释「灰度验收（3–5 真实派单零异常）通过后再推 dev/de/pm」——**该条件实际从未满足**（PM 取证：oneshot 真实 `delivered` 历史仅 1 次，2026-12-18T11:41 DS-DE-297；54 条 `completed` 系 DONE 误判循环），故 D1 必须先修。

**业界参考**：

| 做法 | 出处 | 本项目处置 |
|---|---|---|
| 幂等/完成键用**复合键**而非单键（Airflow TaskInstance 状态按 `(dag_id, task_id, run_id)`；Temporal 用 workflow id + run id 区分每次执行） | Airflow 官方概念文档 / Temporal 文档 | 【照搬】键改为 `(task_id, stage)` |
| **at-least-once + 幂等消费**，不确定时重试而非跳过 | 分布式任务队列通行原则（SQS/Celery 可见性超时重投） | 【照搬】fail-safe 方向定为「判未完成」 |
| 一次性 spawn + 「落盘回执 = 完成令牌」 | 本项目 DS-DEV-343 契约 | 【适配】保留契约，仅补阶段维度 |
| 推广前先在单角色灰度 | 业界灰度发布常规 | 【适配】qa 灰度已跑但**未达验收条**（见依据③），本单以「D1 修复 + 三角色同批 + 沙箱 e2e + 24h 观察期」替代 |

---

## §十 Git 结案提交锁定（派单时预填）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 系统线 DS-DEV-352；交付物为 `orchestrator/v1` 代码 + 配置 + 流转审计件，归属 PM（AGENTS §八 / versioning_policy §4） |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1509（DS-DEV-314 结案预取）→ 本回合 PM-1510 |
| 预取结案编号 | ~~**PM-1511**~~ → **PM-1514**（**R7 更正注记 2026-12-22**：PM-1511 已被「粗评 + 派 R11 DS-QA-333」回合占用，结案回合按实际水位取 **PM-1514**；正文其余出现 PM-1511 处按此读） |
| 锁定时点 | 2026-12-22 |

### ③ 结案判据
- [ ] 判据 1：`(task_id, stage)` 复合键在两处判定一致落地（§三-A1/A2）
- [ ] 判据 2：R1–R5 反例全过（§三-B）
- [ ] 判据 3：`agents.yaml` 三角色推广正确且回滚步骤在案（§三-A4 / §五）
- [ ] 判据 4：全量 pytest 与基线对照无新增失败（§三-C）
- [ ] 独立复核：DS-QA-333　☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全过 → 放行　☐ 未过 → 不结案

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属 |
|---|---|---|---|
| 1 | `orchestrator/v1/wakeup.py` | 修改 | ☑ 属本单 |
| 2 | `orchestrator/v1/adapters/zcode_oneshot.py` | 修改 | ☑ 属本单 |
| 3 | `orchestrator/v1/config/agents.yaml` | 修改 | ☑ 属本单 |
| 4 | `orchestrator/v1/tests/test_*352*.py`（新增用例；如并入既有测试文件须在交付件声明） | 新增/修改 | ☑ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-352-*.md` | 新增 | ☑ 属本单 |
| 6 | `虚拟团队/流转/patch-DS-DEV-352-*.patch` | 新增 | ☑ 属本单 |
| 7 | `虚拟团队/流转/复核单-DS-QA-333-*.md` + `复核报告-DS-QA-333-*.md` | 新增（R11） | ☑ 属本单 |
| 8 | `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md` | 新增（回执） | ☑ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动（含 `orchestrator/v1/tasks/done/*.json`、`state/*.jsonl` 的 cron churn）按 versioning_policy C 类随批，不属本单验收范围。

---

*PM 派单 · 2026-12-22 · DS-DEV-352 · 基线 HEAD `a4bb169` · R11 预取 DS-QA-333 · 结案预取 PM-1511*
