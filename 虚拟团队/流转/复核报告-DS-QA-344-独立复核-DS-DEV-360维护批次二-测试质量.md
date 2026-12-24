# 复核报告：DS-QA-344 · R11 独立复核 DS-DEV-360 自流转维护批次二

> **单号**：DS-QA-344｜**索引**：#705｜**承接角色**：测试/质量（R11 独立复核）
> **被复核单**：DS-DEV-360（#704）｜**性质**：纯文档/只读复核（不写库、不改码、不 commit）
> **交付件**：`交付-DS-DEV-360-自流转维护批次二-开发.md`（MD5 `5da6672afb90…`）+ `patch-DS-DEV-360-自流转维护批次二-开发.patch`（MD5 `48a9574d61d8…`，7 文件）
> **基线**：`e135dd5`｜**复核范围**：DS-DEV-360 的 M2–M6 + C-11/C-13/C-14/C-15（7 文件）
> **开工**：2026-12-24｜**产出**：独立会话探针，不采信开发/PM 自述

## §〇 结论

**R11 独立复核结论：PASS_WITH_CAVEAT（接受 DS-DEV-360 M2–M6 + C-11/C-12/C-13/C-14/C-15）**

- 11 项判据 **C1–C11 全部通过功能验证**（定向套件 30/30 绿；各 C 独立探针均自造沙箱/临时对象，未采信开发/PM 自述）。
- 无功能性缺陷、无零越界、无本单引入的回归。全量 485/491 绿，6 红全为宿主/pytest 环境类（见 C11）。
- **4 项 CAVEAT（均不阻断合入，属文档/显示层失真或判据口误，建议 PM 转修复/更正）**：
  1. **C2**：`data_copy_sweep.print_plan()` 把「未超期 N 天」标签硬编码 `KEEP_DAYS_DEFAULT`（=7），`--keep-days 3` 时控制台仍显示 7（删除逻辑正确，仅标签失真；`scripts/data_copy_sweep.py:208`）。
  2. **C4**：交付 §六「`qt._forbidden_domain_refs` **已在位**→只补测不重写」不实——该函数及 `cmd_seal` 内调用**均本补丁新增**（基线 `e135dd5` 无此函数）；根因是 DEV-360/QA-344 派单的 M4 前提已过期，原始 M4（DEV-359）要求本就是「seal **增一项**」。另「4 类 grep」实为 3 模式。
  3. **C6**：C6 判据称 `timed_out` 写 `state/poll_events.jsonl`，实落 `<queue_root>/_log/<date>.jsonl`（`poll_events.jsonl` 全仓不存在）；行为正确、判据路径口误。
  4. **C11**：全量 6 红（5 zcode_adapters 宿主不可用 + 1 缺 pytest）属环境态，非本单引入。
- 标签：「功能通过，文档/显示层有 4 处 CAVEAT，不构成阻断；建议随 #704 结案批修正 C2 标签与 C4 交付描述」。放行条件：PM 采信本结论后按流程推进 DS-DEV-360 结案；CAVEAT 1/2 可在后续维护单处理。

---

## §一 被复核件与工作区状态

| 项 | 值 |
|---|---|
| 被复核单 | DS-DEV-360（索引 #704，台账回合 DEV-113） |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-360-自流转维护批次二-开发.md`，10859B，MD5 `5da6672afb90dcbe…` |
| 补丁 | `虚拟团队/流转/patch-DS-DEV-360-自流转维护批次二-开发.patch`，56496B，MD5 `48a9574d61d87418…`，7 文件 |
| 7 文件 | `orchestrator/v1/orchestrator.py`、`orchestrator/v1/v1bridge.py`、`scripts/close_release.py`、`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`scripts/data_copy_sweep.py`、`orchestrator/v1/tests/test_dev360_fixes.py` |
| 基线 | `e135dd5`（HEAD） |
| 工作区 | 7 文件与 HEAD 一致、零漂移；补丁不含 `wakeup.py`（#701 M1 白名单）与任何 `data/` 文件 |
| 复核范围 | M2–M6 + C-11/C-12/C-13/C-14/C-15（M1 属 #701/DS-QA-343，不在本单） |
| 开工校验 | 单号归属 QA ✓；纲领 VERSION 指纹 9/9 一致（v2026-12-24.1）；取件自检 ①②③ 通过；判据 C1–C11 一致；报告落点名一致；无并行会话抢占（报告/DONE 落盘前均不存在） |

---

## §二 判据明细（C1–C11）

### C1 三件齐 + MD5 + 工作区一致性

**PASS**
- 交付件/patch 均存在；MD5 与派单头前缀一致：交付件 `5da6672afb90dcbe…`（≈`5da6672afb90`）、patch `48a9574d61d87418…`（≈`48a9574d61d8`）。
- 7 个 patch 文件全部 `git cat-file -e HEAD:<p>` 通过（orchestrator.py / v1bridge.py / close_release.py / queue_monitor.py / queue_ticket.py / data_copy_sweep.py / test_dev360_fixes.py）。
- 7 文件工作区 `git status --porcelain` 零输出（= HEAD 一致，无未提交改动）。
- `git apply -R --check` rc=0（补丁可从当前树干净反向，即补丁已完整落地且未漂移）。

### C2 M2 data_copy_sweep

**PASS_WITH_CAVEAT**（四特征全过；一处显示层 cosmetic 缺陷，见下）
独立沙箱（`/tmp/qa344_c2_*`，6 份同前缀副本 alpha_2026010{1..6}.db，mtime 40/30/20/5/2/1 天前 + 顶层主库 + 引用语料）验证：
- **保留 N=2**：仅最新 2 份（1 天前、2 天前）无条件保留，不进候选；候选集恰为最旧 4 份。
- **只删超期**：`cutoff = now − timedelta(days=keep_days)`，`keep_cut = cutoff − 1天`（宽限 1 天）；keep_days=7 时仅 mtime 早于 8 天前的候选才删；keep_days=3 时 5 天前副本转入删除集（运行时值正确驱动删除逻辑）。
- **dry-run 默认**：无 `--apply` 时 `main()` CLI 零删除（before=6 after=6），头标 `=== data_copy_sweep（DRY-RUN）===`。
- **顶层主库排除**：`data/fusiontrader.db`、`data/store_str_minute_history.db` 绝不进候选；`--apply` 真删后顶层库字节未变。
- **未被引用才删**：引用语料命中件（alpha_20260103.db）跳过不删。
**CAVEAT（显示层）**：`print_plan()`（`scripts/data_copy_sweep.py:208`）把「跳过（未超期 N 天）」标签硬编码为 `KEEP_DAYS_DEFAULT`（=7），未透传运行时 `keep_days`；`--keep-days 3` 时控制台仍显示「未超期 7 天」（`log_run()` line 218 的日志正确用运行时值）。删除行为不受影响（无错删），仅汇总标签失真，建议改为 `keep_days` 实参。

### C3 M3 + C-11 stage_carryover

**PASS**（8/8）
独立探针（`/tmp/qa344_c3_probe.py`，自造卡/自造 DONE，pending_at 用真实 epoch）：
- **①卡曾处阶段→放行**：卡 `state=dev`、`pending_at={check:now-100s, dev:now-50s}`、回执 `stage=check`（DONE now-10s 晚于 check 入局）→ `(True, …)`。
- **②回执 test 从未处过→拒**：`test ∉ pending_at` → `(False, '')`。
- **③未来阶段→拒（条件 b）**：`test ∈ pending_at` 但 index(test)=4 > index(dev)=2 → `(False, '')`。
- **④跨角色→拒（条件 c）**：卡 `state=test`（role=DEV）、回执 `stage=dev`；`expected_role(test)=qa ≠ expected_role(dev)=dev` → `(False, '')`。
- **⑤DONE 早于入局→拒（条件 d）**：DONE now-5s < check 入局 now-2s（打回重入沿用旧回执）→ `(False, '')`。
- **⑥一致阶段→不介入**：`stage 相同` → `(False, "")`（主路径照常收取）。
- **⑦锚点**：`expected_role(_, test)='qa'`、`expected_role(_, dev)='dev'`（M3 判据 c 依赖的常量）。
语义与 `SKELETON_STATES=[inbox,check,dev,pm-review,test,test-review,done]` 顺序、`collect()` 收口（strip `stage_mismatch:` 且仅 `naming_drift:` 残留才放行，v1bridge.py:302–309）一致。

### C4 M4 K-1 禁改路径

**PASS_WITH_CAVEAT**（功能全对；交付 §六 文档表述失实，见下）
- `safeio.FORBIDDEN_PATHS` 三件权威路径**基线即在**（`00-任务闭环索引.md` / `05-台账.md` / `01-任务变更流水.md`，`orchestrator/v1/safeio.py:24`），本补丁 7 文件**不含 safeio.py**（`grep -c safeio patch = 0`）→ 未动。
- `qt._forbidden_domain_refs` 三模式功能正确（独立探针）：`data/fusiontrader.db` → `data/ 路径引用` 命中；`SL-DEV-061` → `SL-* 策略线单号` 命中；`虚拟团队/纲领/03-开发规范.md` → `纲领正文路径` 命中；干净件 → `[]` 零命中。
- M4 补测段在位且 4 用例全过（`M4ForbiddenDomainTest`：data/ 路径、SL-*、纲领、干净件）。
- **CAVEAT（文档失实，非功能缺陷）**：交付 §六称「M4 seal **已有**禁改路径守卫（`safeio.FORBIDDEN_PATHS` + `qt._forbidden_domain_refs` 4 类 grep **全部在位**）→ 本单**只补测，不重写」不实：基线 `e135dd5` 的 `queue_ticket.py` **无** `_forbidden_domain_refs`（`git grep _forbidden_domain_refs e135dd5` 全仓零命中），该函数与本补丁中 `cmd_seal` 内 `forbid_hits = _forbidden_domain_refs(...)` 调用**均为本补丁新增**（patch line 1078/1124）。根因是 DEV-360/DS-QA-344 派单的 M4 前提「seal 已有实现 → 核验+补测试，不重写」已过期——原始 M4 出处（`派单-DS-DEV-359` M4）要求的是「`seal` **增一项**：对交付件正文 + patch 文件列表做 grep」，即**新增**该守卫；开发者按原 M4 正确实现了它。另交付称「4 类 grep」实为 3 模式（`data/`、`SL-*`、`纲领/`），计数失实（次要）。

### C5 M5 lease 校验

**PASS**（14/14）
独立探针（`/tmp/qa344_c5_probe.py`，自造 queue_root + 临时 claimed 票）：
- **未到期无 --force** → exit 1、票不动（仍留 `claimed/`）、未进 `inbox/`。
- **到期** → exit 0、回盘 `inbox/`、attempt 不变、`claimant`/`lease_until` 弹出、`lease_expired` 留痕。
- **lease_until 缺失** → 回盘 + `lease_unknown` 留痕（`_log/<date>.jsonl`，不静默）。
- **lease_until 坏值**（`NOT-A-DATE-XX`）→ 回盘 + `lease_unknown` 留痕。
- **--force + 未到期** → 回盘 + `force_expire` 留痕（`_log/<date>.jsonl`）。
`_check_lease` 状态判定正确（active/expired/unknown 三分；缺失/坏值归 unknown）。

### C6 M6 K-3 timed_out 流水行

**PASS**（13/13；判据所述路径失实，见下）
独立探针（`/tmp/qa344_c6_probe.py`，自造 queue_root + claimed 票）：
- **apply 到期票** → `timed_out` 留痕 + 回盘 inbox + `lease_expired`/`expire_move` 留痕 + 返回 rec 含 `to`。
- **dry-run 到期票** → `timed_out` **同落**（`scripts/queue_monitor.py:165` 在 dry_run 检查 line 172 **之前**，判定事实与是否移动无关）；票不动（仍留 claimed）、未进 inbox、rec 含 `dry_run: True`。
- **claimant+lease 双缺失** → `lease_invalid`（防误杀新 claim 单），**不落 timed_out**、票不动。
- **判据路径失实（非功能缺陷）**：C6 判据称「写 `state/poll_events.jsonl`」，但 `poll_events.jsonl` 全仓**不存在**（`find -name poll_events.jsonl` 零命中）；`timed_out` 实经 `qt.log_line` 落 `<queue_root>/_log/<date>.jsonl`（生产 queue_root = `orchestrator/v1/state` → 实落 `orchestrator/v1/state/_log/2026-12-24.jsonl`）。行为（超时判定即留痕、dry-run 同落）完全符合 M6 K-3 要求，仅判据所述文件名有误，建议 PM 更正判据。

### C7 C-12 证据矩阵表头同义集合

**PASS**（7/7）
独立探针（`/tmp/qa344_c7_probe.py`，自造交付件）：
- **P1 七列规范**（`E 项/命令/输出摘要/产物路径/mtime/size/MD5`）→ `(True, [])`。
- **P2 缺任一语义列**（去掉 MD5）→ `(False, ['证据矩阵表头缺列：MD5'])`。
- **P3 旧 5 列结构**（`E 项/命令/输出摘要/MD5/备注`，QA-342 类）→ `(False, ['证据矩阵表头缺列：产物路径、mtime、size'])`。
- **P4 同义词变体**（`证据/cmd/摘要/路径/修改时间/大小/哈希`）→ `(True, [])`——C-12 同义集合核心生效（`_EVIDENCE_COLUMN_SYNONYMS`，orchestrator.py:597）。
- **P5 缺 E5 项** → `(False, ['证据矩阵缺 E 项：E5'])`。
- **P6 无表头** → `(False, ['证据矩阵无表头行', '证据矩阵缺 E 项：E1…E5'])`。
- **P7 占位符单元格**（`（占位）`）→ 校验器**不拒**：`(True, [])`——「单元格非占位符」属报告撰写前瞻规则（派单 §七③），**非** `validate_evidence_matrix` 职责，由复核报告撰写者（本单）承担；本报告 Evidence Matrix 将填真实值、不用占位符。

### C8 C-13 _find_deliverable accept_prefixes

**PASS**（7/7 该段）
独立探针（`/tmp/qa344_c89_probe.py`）：
- `accept_prefixes('QA')=('复核报告-','交付-')`、`('DEV')=('交付-',)`、`('AR')=('裁定-','架构判定-','交付-')`（orchestrator.py:517–532）。
- `close_release._accept_prefixes` 与 `orchestrator.accept_prefixes` **同源**（QA/DEV 两段逐值相等，`scripts/close_release.py:143` 调用 `orchestrator.accept_prefixes`）。
- `find_deliverable`：QA 卡两前缀并存 → 返回 `复核报告-` 优先件（不回退到 `交付-…指针`，避 #695/#689 事故）；DEV 卡 → 只认 `交付-`；DEV 卡仅 `复核报告-` 在位 → `None`。

### C9 C-14 首行按角色分流

**PASS**（6/6 该段）
`validate_deliverable_head`（orchestrator.py:568）：
- `复核报告-` + 首行 `# 复核报告：<tid>` → True；`复核报告-` + `# 交付：<tid>` → False。
- `交付-` + `# 交付：<tid>` → True；`交付-` + `# 复核报告：<tid>` → False；`交付-` + 任意不符标题 → False。
- `裁定-` + `# 裁定：<tid>` → True（AR 段分流，经 `sign_gate.RULING_FIRST_LINES`）。

### C10 C-15 queue_monitor 缺 repo-root fail-fast

**PASS**（6/6）
独立探针（`/tmp/qa344_c10_probe.py`，自造 queue_root + outbox）：
- **dev（PATCH_ROLE）outbox 有 DONE + `repo_root=None`** → rec `skipped=True`、note 含「未提供 repo-root，patch 未校验（C-15：不误判死）」；票**未移 pm_inbox**（不误判死）、DONE 仍留 outbox（`scripts/queue_monitor.py:288–304`）。
- **qa（非 PATCH_ROLE）+ `repo_root=None`** → 不因 C-15 被 skipped（照常走交付校验）。
- **dev + repo_root 给齐但缺 patch** → 非 C-15 skipped（进入 patch 校验分支，判失败）——证明 C-15 只在 `repo_root is None and role in PATCH_ROLES` 时触发。

### C11 零越界 + 全量零回归

**PASS_WITH_CAVEAT**（零越界成立；全量 485/491 绿，6 红全为环境类）
- **零越界**：补丁 7 文件全在 `orchestrator/` + `scripts/`，**无 `wakeup.py`、无 `data/` 文件**；7 文件工作区与 HEAD 零漂移；`data/` 无变更（本复核只读、不写库）。
- **data/ 写入核查**：`data_copy_sweep.log_run` 在 main 无条件 append 一行审计到 `data/_cleanup_log_<date>.md`（`open("a")`，只写日志、**不碰任何 `.db`**、不删库内容）；`--data-root` 缺省时默认 `REPO_ROOT/data`，生产运行会在 `data/` 落审计日志——属既定行为（脚本 docstring 明示），非库污染。
- **全量测试**：`python3 -m unittest discover -s tests` → `Ran 491 tests`，**485 绿 / 5 FAIL / 1 ERROR**：
  - 5 FAIL 全在 `test_zcode_adapters.py`，原因均为 `AssertionError: 常驻宿主不可用（FT_ZCODE_MODE=host）`——本机无常驻 zcode 宿主的环境类失败，**非代码缺陷**；该文件不在本补丁 7 文件内（未触碰），且台账 97774b8 已记同类「C-1 pytest5红未复现（运行器差）」。
  - 1 ERROR = `test_ds_dev_354_stage` loader 失败，根因 `No module named 'pytest'`（本机未装 pytest），环境类；该文件不在本补丁内。
  - 本单定向套件 `tests/test_dev360_fixes.py` **30/30 全绿**。
- **CAVEAT**：无任何本单引入的回归；6 红为宿主/pytest 环境态，建议在装齐 pytest + 常驻宿主的环境复跑确认（PM 侧既有口径）。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum 交付-DS-DEV-360-…-开发.md patch-DS-DEV-360-…-开发.patch`；`for f in <7files>; git cat-file -e HEAD:$f`；`git apply -R --check patch` | 交付件 MD5 `5da6672afb90dcbe…`、patch MD5 `48a9574d61d87418…` 与派单头一致；7 文件全部在 HEAD；反向 apply rc=0 | `虚拟团队/流转/交付-DS-DEV-360-自流转维护批次二-开发.md`（10859B）/ `虚拟团队/流转/patch-DS-DEV-360-自流转维护批次二-开发.patch`（56496B） | 交付 2026-12-24 17:05:05 / patch 2026-12-24 17:01:05 | 10859 / 56496 | `5da6672afb90dcbef1612c62164745a0` / `48a9574d61d874185f2f1adc160293c4` |
| E2 | `python3 /tmp/qa344_c2_probe.py`（M2 四特征+顶层主库沙箱） | 6 份副本：保留最新 2、删超期未引用 {1,2}、引用件跳过、顶层主库/分钟库存活且字节未变；keep-days 运行时值驱动删除；发现 print_plan 标签硬编码（CAVEAT） | `scripts/data_copy_sweep.py`（M2 实现） | 2026-12-24（工作区=HEAD） | — | 见 E1 工作区一致性 |
| E3 | `python3 /tmp/qa344_c3_probe.py`；`/tmp/qa344_c89_probe.py`；`/tmp/qa344_c7_probe.py` | M3 stage_carryover 8/8；C-13 accept_prefixes+find_deliverable 7/7；C-14 首行分流 6/6；C-12 同义词 7/7 | `orchestrator/v1/v1bridge.py`、`orchestrator/v1/orchestrator.py`、`scripts/close_release.py` | 2026-12-24（工作区=HEAD） | — | 见 E1 |
| E4 | `python3 /tmp/qa344_c5_probe.py`；`/tmp/qa344_c6_probe.py`；`/tmp/qa344_c10_probe.py` | M5 租约 14/14；M6 timed_out 13/13（含 dry-run 同落）；C-15 缺 repo-root skipped 6/6；K-1 三模式 grep 全命中 | `scripts/queue_ticket.py`、`scripts/queue_monitor.py` | 2026-12-24（工作区=HEAD） | — | 见 E1 |
| E5 | `cd orchestrator/v1 && python3 -m unittest tests.test_dev360_fixes`；`python3 -m unittest discover -s tests`；`git status --porcelain -- <7files> data/` | 定向套件 30/30 OK；全量 Ran 491 → 485 OK / 5 FAIL（FT_ZCODE_MODE=host 宿主不可用）/ 1 ERROR（缺 pytest）；7 文件与 data/ 零变更 | 本报告文件 | 2026-12-24 | — | 本报告自身 |
