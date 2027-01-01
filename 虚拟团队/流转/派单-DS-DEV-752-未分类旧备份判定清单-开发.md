```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-752.1", "虚拟团队/流转/交付-DS-DEV-752-", "虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md"]
  parallel_ok: true
```

# 派单：DS-DEV-752 · 未分类旧备份判定清单（只读盘点） · 开发

> **单号** DS-DEV-752｜**索引** #798｜**派单回合** PM-1834（2027-01-02）｜**优先级** P2｜**R11**：必派（复核单号派复核时按实测最大号取）
> **来源**：准星顾问指令 `orchestrator/v1/state/role_inbox/pm/_done/顾问指令-场景B第二组dev双维护单-准星.md`（2027-01-02；**子代理场景 B 第二组 · 单 D**）
> **线别**：系统线（dev 交付、PM 粗评/结案、qa R11）；**不碰策略线**。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-752 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DEV-752" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线无同主题在办单 | PM 2027-01-02 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1833（含里程碑快照完成记录） | PM 2027-01-02 |
| 现状实测 | `python scripts/backup_guard.py cleanup`（dry-run） | **未分类跳过 4 项 ≈52.4G**：①`data/backup_dsde264` 26.20G（3 个整库副本 9.38G 级 + BACKUP_MD5/PATH）；②`data/backup_milestone` 8.73G（PM-1833 里程碑快照，MD5 `cf04045b…`）；③`data/dsde242/main_b5213_20261231_213033/backup_before.db` 8.73G；④`data/dsde242/main_b5214_20261230_223121/backup_before.db` 8.73G。**关键事实**：backup_dsde264 的 `fusiontrader_before_20261231_220017.db` MD5 与里程碑快照 **逐字节相同**（`cf04045bb9b029969adee61affca4a11`，9,378,918,400 B） | PM 2027-01-02 01:28 |
| 单号状态 | 索引 #548 DS-DE-264 **结案**；#502 DS-DE-242 **结案** | 两任务均已结案 → 按保留策略属「结案 7 天窗口」判定范围 | PM 2027-01-02 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1833）↔ 实测（backup_guard 4 项） | 一致 | PM 2027-01-02 |

## 一、背景与目标

2027-01-02 备份接线（`scripts/backup_guard.py` + `weekly_backup_cleanup.py`）后，**未分类跳过 4 项 ≈52.4G** 旧备份待 PM 判定：`backup_dsde264`（26.20G）、`backup_milestone`（8.73G，PM 快照）、`dsde242/main_b5213_*` 与 `main_b5214_*` 下各 8.73G `backup_before.db`。保留策略唯一源 = `scripts/weekly_backup_cleanup.py` 头部（未结案全留；结案保留 7 天回滚窗口；红线库永不进清理范围）。

**本单只做只读盘点与判定建议**：逐项路径/大小/时间/来源单号/结案状态，给保留/可删建议与预计释放量。**不删任何文件、不改保留策略。**

## 二、任务范围

**做**：
1. 四项全量盘点：路径、size（字节）、mtime、内部文件清单（含副本数与各自 size）、BACKUP_* 元数据内容；与 `backup_guard.py cleanup` 输出的「未分类跳过 4 项」逐项对账。
2. 对应单号与状态：逐项映射到任务单号（如 DS-DE-264/#548、DS-DE-242/#502；`backup_milestone` 为 PM-1833 里程碑快照，非任务单），核实索引状态（结案/在办）。
3. 重复性识别：逐项给出内容重复证据——以现有 BACKUP_MD5.txt、文件 size、`head -c`/`tail -c` 抽样比对为主（**禁对 9.4G 文件全量 MD5 扫描**，除非说明预算；已确认 dsde264 的 12-31 副本与 backup_milestone MD5 同值 `cf04045b…`，须复现该结论并说明方法）。
4. 判定建议：每项给「保留/可删/待 PM 判定」建议 + 依据（引用策略条款序号）；可删项给**预计释放量**（注意重复副本只算净释放，避免重复计数）。
5. 结论表：四项合计、可释放区间、风险与回滚窗口提示。

**不做**：
- 不删/移动/重命名任何文件；不改 `weekly_backup_cleanup.py`/`backup_guard.py`/保留策略；不写库、不动 `data/` 下任何 .db 内容；不跑会写盘的清理命令（`--apply` 类）。

## 三、验收判据

> **阻塞判据 6 条**（A1–A3 + R1–R3）；§三-B 反例 3 条对应 R1–R3。非阻塞判据不设。

### §三-A 正向判据

- **A1（阻塞）**：四项清单完整（路径/size/mtime/内部文件/来源单号/单号状态），与 backup_guard「未分类跳过 4 项」逐项对账；总数与体积合计正确（≈52.4G）。
- **A2（阻塞）**：每项判定建议（保留/可删/待 PM）+ 策略条款依据；已结案项按 7 天窗口口径给出到期判断；未结案项明确「全留」。
- **A3（阻塞）**：预计释放量计算（重复内容识别、净释放不重复计数）；dsde264 三副本与 milestone 的关系（含 MD5 同值复现）说明清楚。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：盘点产生写操作 —— 任一被盘点项 size/mtime 变化、新增 `.db`/`-wal`/`-shm` 副本、或出现删除痕迹 → FAIL（仅允许交付类文件新增）。
- **R2（阻塞，反例）**：越界改策略/台账/索引或碰在办单 —— 修改 `weekly_backup_cleanup.py`/`backup_guard.py`/保留策略文件、台账、索引，或触碰其他在办单 outbox/worktree → FAIL。
- **R3（阻塞，反例）**：证据不可复核 —— backup_guard 输出原文缺失、清单与 stat 对不上、Evidence Matrix 非 evidence_gen 生成或 E 行缺项 → FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | 四项清单与 backup_guard 对账、合计 ≈52.4G |
| A2 | 阻塞 | 每项判定建议+策略条款依据（结案 7 天窗口/未结案全留） |
| A3 | 阻塞 | 释放量计算与重复内容识别（MD5 同值复现） |
| R1 | 阻塞 | 零写操作（盘点项 stat 不变、无副本/删除痕迹） |
| R2 | 阻塞 | 不改策略/台账/索引、不碰在办单 |
| R3 | 阻塞 | 证据可复核、矩阵 evidence_gen 生成 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DEV-752.<attempt>/_evidence/DS-DEV-752/`）

```bash
# 1) backup_guard dry-run 原文（4 项跳过清单）
.venv/bin/python scripts/backup_guard.py cleanup > _evidence/DS-DEV-752/backup_guard.txt 2>&1
# 2) 四项 stat 与内部清单
stat -c '%n %s %Y' data/backup_dsde264/* data/backup_milestone/* \
  data/dsde242/main_b5213_20261231_213033/backup_before.db \
  data/dsde242/main_b5214_20261230_223121/backup_before.db > _evidence/DS-DEV-752/stat.txt
du -sh data/backup_dsde264 data/backup_milestone \
  data/dsde242/main_b5213_20261231_213033 data/dsde242/main_b5214_20261230_223121 \
  > _evidence/DS-DEV-752/du.txt
# 3) 元数据与重复性证据
cat data/backup_dsde264/BACKUP_PATH.txt data/backup_dsde264/BACKUP_MD5.txt > _evidence/DS-DEV-752/meta.txt
md5sum data/backup_milestone/*.db > _evidence/DS-DEV-752/milestone_md5.txt  # 8.7G 全量 MD5 已有先例（约 4 分钟）
#    其余 9.4G 副本按抽样（head/tail 32MB）比对，注明方法
# 4) 零改动自证（盘点后复跑 stat 与 git status）
git status --porcelain > _evidence/DS-DEV-752/git_status.txt
```

## 五、交付要求

- 交付件 `交付-DS-DEV-752-未分类旧备份判定清单-开发.md` 放 `虚拟团队/流转/_queue/outbox/DS-DEV-752.<attempt>/`，首行 `# 交付：DS-DEV-752 · …`，正文含：四项清单、判定建议（含策略条款）、释放量、`## 发现`、三答。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；E1–E5 七列齐全），`evidence_precheck` rc=0 后 seal。
- **patch**：本单零代码改动，patch 为「新增 1 个盘点报告文档」的纯文档 diff：`patch-DS-DEV-752-未分类旧备份判定清单.patch`，新增文件 `虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（内容=交付件正文，首行 `# 盘点报告：DS-DEV-752 · …`）；不得含任何代码/策略/台账改动；`git apply --check` 必须通过。
- 不写 DONE 文件（seal 自动写）。

## 六、场景 B 执行指令（派单正文写明，2027-01-02）

- 本单与 DS-DEV-751 为**子代理场景 B 第二组双票**：dev 主进程须**同时 claim 两票**，**一票一子代理并行执行**（原生 Agent 或 `python3 scripts/subagent_dispatch.py --role dev --ticket DS-DEV-751 --ticket DS-DEV-752`）；子代理只执行不 claim/seal/改台账/提交；主进程回收核验后**逐票代 seal 提交派单人**。
- 交付留痕：并行时间窗（起止）、子代理方式（原生 Agent / subagent_dispatch）、每票 seal 记录（attempt/manifest MD5）。
- conflict 块 `workspace_paths` 已按不相交具体路径声明（各自 outbox/交付件/报告文档）；出票前 PM 已跑 `conflict_check.py pair` 确认 OK。

## 七、边界

- 只读盘点：不删/移任何文件；不改策略/台账/索引/流水；不碰策略线文件；不动其他在办单 outbox/worktree。
- 发现范围外缺陷写交付件 `## 发现`，不顺手修。

## 八、Git 结案提交锁定四字段

- 单号 `DS-DEV-752`｜索引 `#798`｜派单回合 `PM-1834`｜结案回合以实际为准。
- dev 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1834 · DS-DEV-752*
