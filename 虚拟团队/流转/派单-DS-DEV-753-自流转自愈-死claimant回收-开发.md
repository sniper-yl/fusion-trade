```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_monitor.py", "orchestrator/v1/tests/", "虚拟团队/流转/_queue/outbox/DS-DEV-753.1/", "虚拟团队/流转/_evidence/DS-DEV-753/", "虚拟团队/流转/交付-DS-DEV-753-", "虚拟团队/流转/patch-DS-DEV-753-", "虚拟团队/流转/粗评-DS-DEV-753-"]
  parallel_ok: true
```

# 派单：DS-DEV-753 · 自流转自愈修复 1/2：死 claimant 回收（queue_monitor 判活识别） · 开发

> **单号** DS-DEV-753｜**索引** #803｜**派单回合** PM-1843（2027-01-02）｜**优先级** P1｜**R11**：必派（有代码改动；复核单号派复核时按实测最大号取）
> **来源**：`config/approved_next_steps.json` ID `DS-NEXT-SELFHEAL`（用户 2027-01-02 微信交办：完善自流转、角色不闲置、优先烧快过期免费额度）
> **线别**：系统线（dev 交付、PM 粗评/结案、qa R11）；**不碰策略线**（SL-* 件只识别归线，不处理、不提交）。
> **任务性质**：代码修复单（scripts/queue_monitor.py + 回归测试），单功能串行小单；本单为两项自愈修复的第 1 单，第 2 单（advance 读台账 UnicodeDecodeError 容错）已在登记表 pending，前置本单结案。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-753 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DEV-753" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线最大单号 DS-DEV-752（#798 已结案）＋索引最大行 #802；无同主题在办单 | PM 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | PM-1842（DS-QA-397/DS-DEV-752 双单结案；场景 B 第二组四单闭环） | PM 2027-01-02 |
| 现状实测 | `grep -n "SESSION_CLAIMANT_RE\|def probe_claimant" scripts/queue_monitor.py` | L1696 `SESSION_CLAIMANT_RE = re.compile(r"^(?:sid\|codebuddy)-(.+)$")`；`probe_claimant` 三态：`hand@*`→None、`sid-*/codebuddy-*`→心跳+租约、`pid-*`→cmdline、其它→同名心跳文件否则 None（不可判→保留租约） | PM 2027-01-02 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1842）↔ 代码实测 | 一致 | PM 2027-01-02 |

## 一、背景与目标

用户 2027-01-02 交办完善自流转（角色不闲置）。现状缺陷：常驻会话（resident）claim 票据后的 claimant 命名**不被 `queue_monitor.probe_claimant()` 识别**——其只认 `sid-*` / `codebuddy-*` / `pid-*` / `hand@*`；`dev-resident-*` 形态落入「其它 → 无可判心跳 → None（不可判→保留）」分支。后果：**会话死亡后 claimant 不被判死、票据不回收，只能等 2h 租约到期**，角色闲置窗被拉长。

补充线索（PM 派单前实测）：
- `scripts/queue_monitor.py` L1775 `_session_id_of()` 走 `SESSION_CLAIMANT_RE`；L~1778 `probe_claimant()` 三态契约见其 docstring。
- 心跳文件路径 `_heartbeat_path(sid)` = `orchestrator/v1/state/codebuddy_oneshot/<sid>.heartbeat`（`FT_CODEBUDDY_STATE_DIR` 可注入供测试/沙箱）。
- 常驻会话登记 sid 形如 `ft-dev-resident-20270101204844`（`_queue/_log/2027-01-02.jsonl` poll_sent detail），spawn 时注入 `FT_SESSION_ID=sid-<sid>`；但 `_queue/claimed/*` 中曾出现 `dev-resident-*` 形态 claimant（用户交办口径），`probe_claimant` 对其返回 None。**实际写入形态与来源路径以你实测为准**（可能同时存在 `sid-ft-dev-resident-…` 与 `dev-resident-…` 两种，须先取证再改）。

**目标**：修复「死 claimant 不被回收」——修判活识别**或**规范 claimant 命名（二选一或并用，须说明取舍与兼容性），使常驻会话死亡后票据能被 `queue_monitor` 及时判死回收，不再干等租约；并加回归测试（含模拟死会话被回收）。

## 二、任务范围

**做**：
1. **取证**：查清 resident claimant 的真实写法与来源（`queue_ticket.py claim` 的 claimant 取值路径 / `queue_monitor.py` spawn 注入 / `_queue/_log` 与 `_queue/claimed` 实样），定位 `probe_claimant` 对 `dev-resident-*`（或其他 resident 形态）返回 None 的具体分支（行号+复现命令）。
2. **修复**（最小改动）：二选一并说明理由——
   - (a) **识别侧**：让 `probe_claimant` 能识别 resident claimant 形态并按「心跳 + 租约」判定（与 `sid-*/codebuddy-*` 同语义：`lease_until` 过期→False；心跳新鲜≤HEARTBEAT_TTL_S→True；心跳缺失/过期→False）；或
   - (b) **命名侧**：claimant 写入即规范为可识别形态（如 `sid-ft-<role>-resident-…`），并保证与心跳文件名一致；
   - 不得回退既有三态契约：`hand@*` 仍 None（不可判保留）、`sid-*/codebuddy-*` 语义不变、`pid-*` 语义不变、空 claimant None。
3. **回归测试**：新增 `orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py`（或同名合理命名）：
   - 模拟**死会话**（resident claimant + 无心跳/心跳过期 + 租约未到期）→ `probe_claimant` 返回 False，且 `queue_monitor` 回收路径能将其退回/回收（沙箱目录注入，不碰生产队列）；
   - 活会话（心跳新鲜）→ True，不误回收；
   - `hand@*` → None 保留；既有 `test_codebuddy_wakeup_hardening.py` 不回归。
4. 交付件含根因节（confirmed/inferred 分节）、改动说明（文件/行/前后行为）、测试证据。

**不做**：
- 不改 `orchestrator/v1/orchestrator.py`（advance 容错属第 2 单 DS-NEXT-SELFHEAL·单2，另行派发）；不改台账/索引/流水/policy；不碰 SL-* 文件；不真删/移生产队列文件（测试只用沙箱/临时目录）；不 `git add`/`commit`（PM 结案入库）。

## 三、验收判据

> **阻塞判据 ≤6 条**（A1–A3 + R1–R3）。

### §三-A 正向判据

- **A1（阻塞，判据 1）根因取证**：resident claimant 真实写法与来源路径有实测证据（命令+输出+代码行号），`probe_claimant` 对其返回 None 的分支复现可查（交付件根因节 confirmed/inferred 分节）。
- **A2（阻塞，判据 2）修复正确且契约不变**：按选定方案改 `scripts/queue_monitor.py`（或 claimant 写入侧）后：resident 死 claimant 判定为 False 可被回收；活会话 True 不误回收；`hand@*`→None、`sid-*/codebuddy-*` 心跳+租约、`pid-*` cmdline 既有语义不变（逐条回归断言）。
- **A3（阻塞，判据 3）回归测试与全绿**：新增回归测试含「模拟死会话被回收」用例且通过；`orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py` 及相关测试全绿（交付件给出 pytest 原文与通过计数）。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：测试或验证过程触碰生产队列/状态——修改/删除 `_queue/` 下生产文件、写 `orchestrator/v1/state/` 生产心跳、或对 `data/` 有任何写入 → FAIL（测试须用 `FT_CODEBUDDY_STATE_DIR`/tmp 沙箱）。
- **R2（阻塞，反例）**：改动越界——动了 `orchestrator/v1/orchestrator.py`、台账/索引/policy、SL-* 文件，或改动引入新依赖/大幅重构（超出本单最小修复范围） → FAIL。
- **R3（阻塞，反例）**：证据不可复核——无根因复现命令、测试原文缺失、Evidence Matrix 非 `evidence_gen` 生成、patch 不可对干净基线 `git apply --check`、或 outbox 原件被后改 → FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | resident claimant 形态/来源/probe None 分支取证可复现 |
| A2 | 阻塞 | 修复使死 resident claimant 可判 False 回收，且三态契约不变 |
| A3 | 阻塞 | 新增回归测试（含模拟死会话被回收）+ 既有测试全绿 |
| R1 | 阻塞 | 零触碰生产队列/状态/数据（测试全沙箱） |
| R2 | 阻塞 | 改动不越界（仅 queue_monitor.py(+claim 侧)+测试），不碰第二单范围 |
| R3 | 阻塞 | 证据可复核、矩阵 evidence_gen 生成、patch 干净基线可应用 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DEV-753.<attempt>/_evidence/DS-DEV-753/`）

```bash
# 1) 根因取证：resident claimant 形态与 probe 分支
grep -n "SESSION_CLAIMANT_RE\|def probe_claimant\|def _session_id_of\|def _heartbeat_path" scripts/queue_monitor.py > _evidence/DS-DEV-753/E1_probe_source.txt
grep -h "dev-resident" 虚拟团队/流转/_queue/_log/2027-01-02.jsonl | head -5 >> _evidence/DS-DEV-753/E1_probe_source.txt
# 2) 修复后 diff（改动面）
git diff -- scripts/queue_monitor.py > _evidence/DS-DEV-753/E2_fix.diff
# 3) 回归测试（新增 + 既有）
.venv/bin/python -m pytest orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py -q > _evidence/DS-DEV-753/E3_new_tests.txt 2>&1
.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q > _evidence/DS-DEV-753/E4_existing_tests.txt 2>&1
# 4) 模拟死会话回收复现（沙箱 FT_CODEBUDDY_STATE_DIR=tmp；死 claimant 被 reclaim/退回）
#    输出：_evidence/DS-DEV-753/E5_dead_reclaim_replay.txt
# 5) 零触碰自证
git status --porcelain > _evidence/DS-DEV-753/E6_zero_touch.txt
```

## 五、交付要求

- 交付件 `交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md` 放 `虚拟团队/流转/_queue/outbox/DS-DEV-753.<attempt>/`，首行 `# 交付：DS-DEV-753 · 自流转自愈 1/2：死 claimant 回收 · 开发`，行首另起一行 `结论：…PASS/完成…（如实）`；正文含：根因（confirmed/inferred）、改动说明、测试结果、`## 发现`、三答（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；七列齐全），`evidence_precheck` rc=0 后 seal（**不手写 DONE 文件**）。
- **patch**：`patch-DS-DEV-753-自流转自愈-死claimant回收.patch`，声明改动 = `scripts/queue_monitor.py`（+ claimant 写入侧若选命名方案）+ 新增回归测试文件；`git apply --check` 对干净基线必须通过。
- 验收命令清单逐条可重放（rc 与输出摘要入矩阵；rc≠0 项须说明）。

## 六、边界

- 只改本单声明文件；不碰第 2 单范围（`orchestrator/v1/orchestrator.py` 及其测试待 DS-NEXT-SELFHEAL·单2 派发）；不改台账/索引/policy/其他单 outbox/worktree；不碰策略线。
- 测试/复现全用沙箱环境变量或 tmp 目录；结案前清理隔离副本。

## 七、Git 结案提交锁定四字段

- 单号 `DS-DEV-753`｜索引 `#803`｜派单回合 `PM-1843`｜结案回合以实际为准。
- dev 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1843 · DS-DEV-753*
