```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-751.1", "虚拟团队/流转/交付-DS-DEV-751-", "虚拟团队/流转/盘点报告-DS-DEV-751-doccheck-A类游离件分类-开发.md"]
  parallel_ok: true
```

# 派单：DS-DEV-751 · doccheck A 类游离件分类清单（只读盘点） · 开发

> **单号** DS-DEV-751｜**索引** #797｜**派单回合** PM-1834（2027-01-02）｜**优先级** P2｜**R11**：必派（复核单号派复核时按实测最大号取）
> **来源**：准星顾问指令 `orchestrator/v1/state/role_inbox/pm/_done/顾问指令-场景B第二组dev双维护单-准星.md`（2027-01-02；**子代理场景 B 第二组 · 单 C**）
> **线别**：系统线（dev 交付、PM 粗评/结案、qa R11）；**不碰策略线**（SL-* 件只识别归线，不处理、不提交）。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-751 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DEV-751" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线最大 DS-DEV-750（#792 待复核）；无同主题在办单 | PM 2027-01-02 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1833（DS-DE-301/302 派发 + 冲突块修正 + 里程碑快照） | PM 2027-01-02 |
| 现状实测 | `python scripts/doc_maintenance_check.py` | 【4】WARN：A 类审计游离 **300**（原顾问口径约 204，已增长）；A 类=审计证据未纳入 git 的未跟踪件（sessions 下 PENDING/DONE、证据件等）；doccheck 建议动作「逐文件 `git add -- <path>` 点名入库（禁 add . / -A；SL-* 件留守门人归线）」；【1】索引已由 PM 重建（3141 文件） | PM 2027-01-02 01:25 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1833）↔ 实测（doccheck A 300） | 一致 | PM 2027-01-02 |

## 一、背景与目标

`scripts/doc_maintenance_check.py`【4】WARN 长期在册：**A 类审计游离件 300 条**（未跟踪、须逐文件点名入库；含 sessions 下的 PENDING/DONE、`_evidence` 证据件等）。未完清单在册、非阻断，但逐条入库需要「先分桶再点名」——本单产出**分类清单与建议**，供 PM 后续执行点名入库。

**本单只做盘点与建议**：跑 doccheck/盘点游离件，按四类（可入库/应归档/应删/归守门人 SL 件）出清单与建议。**不入库、不删文件、不改台账/索引/policy。**

## 二、任务范围

**做**：
1. 复算 A 类全量清单：以 `orchestrator/v1/config/versioning_policy.md` 的 A 类口径解析 + `git status --porcelain` 未跟踪项取交，复现 doccheck 的 A 类计数（300±当日新增，须解释差量）；输出逐文件清单（路径、大小、mtime、所属单号线索、初次判定桶）。
2. 四桶分类（每条给判定理由）：
   - **可入库**：系统线审计/证据/交付类，建议 `git add -- <path>` 点名入库（禁 add .）；
   - **应归档**：历史轮次产物，建议移归档目录；
   - **应删**：临时/重复/空壳（须给重复性证据，如与已跟踪件同内容）；
   - **归守门人**：SL-* 策略线件（只标记，不处理）。
3. 统计：四桶数量与体积、预计入库文件数、重复可删释放量（如可估）。

**不做**：
- 不执行 `git add`/`git rm`/移动/删除任何文件；不改 `versioning_policy.md`、台账、索引、流水；不碰 SL-* 提交与文件；不跑写库/写配置脚本。

## 三、验收判据

> **阻塞判据 6 条**（A1–A3 + R1–R3）；§三-B 反例 3 条对应 R1–R3。非阻塞判据不设。

### §三-A 正向判据

- **A1（阻塞）**：A 类全量清单完整——逐文件路径/大小/mtime/线索，条数与 doccheck 当次输出的 A 类计数对账一致（差量有解释）；无漏桶、无重复计数。
- **A2（阻塞）**：每条给出四桶判定与理由；「应删」条目附重复性/空壳证据；SL-* 条目全部归入「归守门人」桶并计数（不得混入可入库）。
- **A3（阻塞）**：统计汇总（四桶数量/体积、预计入库数、建议删除释放量）+ 与 `git status --porcelain` 未跟踪总数的关系说明。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：盘点过程产生改动 —— `git status --porcelain` 出现新增 `git add` 已暂存项、文件被删/移动、或 doccheck 前后 A 类计数变化但无新增来源解释 → FAIL（只允许交付类文件新增）。
- **R2（阻塞，反例）**：越界处理 SL-* 或改台账/索引/policy —— 出现对 SL-* 文件的操作建议越出「标记」范围、或对台账/索引/policy 的改动 → FAIL。
- **R3（阻塞，反例）**：证据不可复核 —— doccheck 输出原文缺失、清单与 `git status` 对不上、Evidence Matrix 非 evidence_gen 生成或 E 行缺项 → FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | A 类全量清单（路径/大小/mtime/线索）与 doccheck 计数对账 |
| A2 | 阻塞 | 每条四桶判定+理由；应删附证据；SL-* 单列归守门人 |
| A3 | 阻塞 | 四桶统计与预计入库/释放量，与 git status 关系说明 |
| R1 | 阻塞 | 零改动（无 add/rm/移动；A 计数前后一致或差量可解释） |
| R2 | 阻塞 | 不越界处理 SL-* / 台账 / 索引 / policy |
| R3 | 阻塞 | 证据可复核、矩阵 evidence_gen 生成 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DEV-751.<attempt>/_evidence/DS-DEV-751/`）

```bash
# 1) doccheck 原文（A 类计数与清单）
.venv/bin/python scripts/doc_maintenance_check.py > _evidence/DS-DEV-751/doccheck.txt 2>&1
# 2) A 类口径解析来源
grep -n "A 类" orchestrator/v1/config/versioning_policy.md > _evidence/DS-DEV-751/policy_A.txt
# 3) 未跟踪全量（与清单对账）
git status --porcelain > _evidence/DS-DEV-751/git_status.txt
# 4) 清单产物（CSV/MD，含四桶列）与统计
#    输出：_evidence/DS-DEV-751/free_files.csv、summary.txt
# 5) 零改动自证
git status --porcelain > _evidence/DS-DEV-751/git_status_after.txt
```

## 五、交付要求

- 交付件 `交付-DS-DEV-751-doccheck-A类游离件分类清单-开发.md` 放 `虚拟团队/流转/_queue/outbox/DS-DEV-751.<attempt>/`，首行 `# 交付：DS-DEV-751 · …`，正文含：A 类清单（四桶）、统计、`## 发现`、三答（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；E1–E5 七列齐全），`evidence_precheck` rc=0 后 seal。
- **patch**：本单零代码改动，patch 为「新增 1 个盘点报告文档」的纯文档 diff：`patch-DS-DEV-751-doccheck-A类游离件分类清单.patch`，新增文件 `虚拟团队/流转/盘点报告-DS-DEV-751-doccheck-A类游离件分类-开发.md`（内容=交付件正文，首行 `# 盘点报告：DS-DEV-751 · …`）；不得含任何代码/policy/台账改动；`git apply --check` 必须通过。
- 不写 DONE 文件（seal 自动写）。

## 六、场景 B 执行指令（派单正文写明，2027-01-02）

- 本单与 DS-DEV-752 为**子代理场景 B 第二组双票**：dev 主进程须**同时 claim 两票**，**一票一子代理并行执行**（原生 Agent 或 `python3 scripts/subagent_dispatch.py --role dev --ticket DS-DEV-751 --ticket DS-DEV-752`）；子代理只执行不 claim/seal/改台账/提交；主进程回收核验后**逐票代 seal 提交派单人**。
- 交付留痕：并行时间窗（起止）、子代理方式（原生 Agent / subagent_dispatch）、每票 seal 记录（attempt/manifest MD5）。
- conflict 块 `workspace_paths` 已按不相交具体路径声明（各自 outbox/交付件/报告文档）；出票前 PM 已跑 `conflict_check.py pair` 确认 OK。

## 七、边界

- 只读盘点：不执行任何 `git add`/删除/移动；不改 policy/台账/索引/流水；不碰策略线文件；不动其他在办单 outbox/worktree。

## 八、Git 结案提交锁定四字段

- 单号 `DS-DEV-751`｜索引 `#797`｜派单回合 `PM-1834`｜结案回合以实际为准。
- dev 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1834 · DS-DEV-751*
