```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-756.1", "虚拟团队/流转/交付-DS-DEV-756-", "虚拟团队/流转/patch-DS-DEV-756-", "scripts/backup_guard.py", "orchestrator/v1/tests/test_dev756_backup_tiers.py"]
  parallel_ok: true
```

# 派单：DS-DEV-756 · 备份防爆盘实施单 1/4：定时备份日/周/月分档选择器 · 开发

> **单号** DS-DEV-756｜**索引** #809｜**派单回合** PM-1852（2027-01-02）｜**优先级** P2｜**R11**：必派（复核单号派复核时按实测最大号取）
> **来源**：`config/approved_next_steps.json` ID `DS-NEXT-BACKUP-IMPL`（用户 2027-01-02 微信交办：备份方案优化别让磁盘再爆、角色不闲置）
> **规格唯一源**：`虚拟团队/流转/方案-DS-DEV-755-备份方案优化防爆盘-开发.md`（DS-DEV-755 已结案，PM-1851；本单对应 §四「实施单 1」+ §2.1/2.2/2.5/2.6）
> **线别**：系统线（dev 交付、PM 粗评/结案、qa R11）；**不碰策略线**。
> **任务性质**：实施单 1/4（单功能串行小单；只改 `scripts/backup_guard.py` 分档选择器 + 新增沙箱测试；**不实现停机/预测/清最旧，不删任何文件、不改 crontab**）。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-756 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DEV-756" 虚拟团队/流转/00-任务闭环索引.md` | 新立单（#809）；系统线无同主题在办单；前置 DS-DEV-755（#807）已结案 | PM 2027-01-02 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1851（DS-QA-400/DS-DEV-755 双单结案） | PM 2027-01-02 |
| 设计单基线 | `虚拟团队/流转/方案-DS-DEV-755-备份方案优化防爆盘-开发.md`（MD5 `723d0648780075f327bf505ee53d5807`） | R11 DS-QA-400 PASS（阻塞 0）；§2.1 解析/归档规则、§2.2 日 7/周 4/月 3 数值、§2.5 改动面、§2.6 dry-run 语义、§四实施单 1 验收要点均冻结 | PM 2027-01-02 |
| 现状实测（只读） | `python scripts/backup_guard.py cleanup`（dry-run） | 保留 19 项 / 候选 0 项（约 0.0G）/ 未分类跳过 4 项；末行 `dry-run：未删除任何文件` | PM 2027-01-02 |
| HEAD 源码基线 | `git show HEAD:scripts/backup_guard.py` | `_TS_TAIL = re.compile(r"_\d{8}(_\d{6})?(_\d{2})?$")`；`plan_cleanup(root, keep_days=7, keep_per_category=1, now=None, cap_gb=None)`；`scan_timed_backups` 每类只留最新 1 份、超 7 天进候选；`_validate_victim` 红线三库拒删 | PM 2027-01-02 |
| 工作区注意 | `git status --short -- scripts/backup_guard.py` | 工作区存在他单未提交 hunk（`force_table` 等，早于本单派发）；**patch 须以干净 HEAD 为基线生成**，PM 结案走 `git apply --cached` 只入本单 hunk | PM 2027-01-02 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1851 已结案设计单）↔ 登记表（DS-NEXT-BACKUP-IMPL pending，前置 DS-DEV-755 已结案） | 一致 | PM 2027-01-02 |

## 一、任务范围（严格按方案 §2.1/2.2/2.5/2.6）

**做**：
1. 新增纯函数（在 `scripts/backup_guard.py`）：
   - `parse_backup_ts(name)`：从主文件名捕获 `(\d{4})(\d{2})(\d{2})(?:_(\d{2})(\d{2})(\d{2}))?`，无时分秒取当日 `00:00:00`；非法日期（如 2 月 30 日）或无法解析 → 回退条目 `mtime` 并标 `ts_source="mtime"`、记 WARN，不静默丢弃。
   - `archive_bucket(ts)`：归日档（自然日）、周档（ISO 周 `date.isocalendar()[:2]`，周一为周起点、跨年周归属 ISO 周所属年）、月档（`YYYY-MM`）。
   - `classify_tiers(entries, daily_keep=7, weekly_keep=4, monthly_keep=3, now=None)`：按「月代表 → 周代表 → 日代表 → 其余」优先级选代表；同 `category` 同日多份仅留最新 1 份（同日冗余进候选）；各档数量/窗口上限按方案 §2.2（日 7 份/7 天、周 4 份/28 天、月 3 份/约 90 天，合计 ≤14 份）。
2. `plan_cleanup` 升级：增参 `daily_keep=7, weekly_keep=4, monthly_keep=3, protected=frozenset()`；内部调用分档选择器；保留既有返回结构（`keep`/`candidates`/`skipped`/`candidate_bytes`/`candidate_gb`）与 `keep_per_category`、`cap_gb`（应急总封顶，默认 150 GiB）；结果增 `tier` 字段与 `protected` 列表；**候选按 mtime 最老在前**（与既有 `cand.sort(key=mtime)` 一致）。
3. 保护名单（任何情况下不进候选）：红线三库（`REDLINE_NAMES` 精确匹配 + 同伴）、符号链接、`skipped` 未分类 4 项（含 `backup_dsde264`/`backup_milestone`/dsde242 两处 `backup_before.db`）、`protected` 参数传入的未结案/在办引用副本。
4. `_print_plan` / `main("cleanup")` 增 `--daily-keep/--weekly-keep/--monthly-keep`；**默认 dry-run 零删**，不新增 `--apply` 行为改动。
5. 新增沙箱回归测试 `orchestrator/v1/tests/test_dev756_backup_tiers.py`：临时目录夹具（禁碰生产 `data/`），覆盖时间戳解析/ISO 跨年周/非法回退 WARN/日周月档位数值与代表优先级/保护名单/同日冗余/候选 mtime 顺序/既有 dry-run 兼容。

**不做**：
- 不实现 80% 停机、爆盘日期预测、`cleanup_once` 统一入口、`--apply` 二次判定（分别属实施单 2/3/4）；不改 `scripts/disk_watch.py`、`scripts/weekly_backup_cleanup.py`、crontab。
- 不删/移动任何文件；不跑 `--apply`；不写库；不改台账/索引/流水/`config/approved_next_steps.json`；不碰策略线。

## 二、验收判据

> **阻塞判据 6 条**（A1–A3 + R1–R3，对应 §二-C 分级表）；非阻塞判据不设。

### §二-A 正向判据

- **A1（阻塞）**：`parse_backup_ts` / `archive_bucket` / `classify_tiers` 正确——时间戳解析与非法回退 mtime+WARN、ISO 周（含跨年周）与月档归属、同 `category` 同日多份仅留最新 1 份、代表优先级「月→周→日」、候选按 mtime 最老在前。
- **A2（阻塞）**：各档数值与兼容——日 7 份/7 天、周 4 份/28 天、月 3 份/约 90 天（上限 14 份），`cap_gb` 应急封顶保留；`plan_cleanup` 返回结构兼容；`--daily-keep/--weekly-keep/--monthly-keep` 生效；生产的 `backup_guard.py cleanup` dry-run 输出仍为「保留 19 项 / 候选 0 项（约 0.0G）/ 未分类跳过 4 项」且末行含 `dry-run：未删除任何文件`。
- **A3（阻塞）**：保护名单与沙箱测试——红线三库、符号链接、未分类 4 项、`protected` 传入项均不进候选；新增测试全沙箱全绿（≥8 用例）；既有 `orchestrator/v1/tests` 中与 backup_guard 相关用例无回退。

### §二-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：只读零执行 —— 跑 `--apply`、删/移 `data/` 下任何文件、改 crontab、写库、或生产 `data/guard_alerts.log` 与 `data/backup_*` stat 前后变化 → FAIL（仅允许交付类文件新增与 `scripts/backup_guard.py` 代码改动）。
- **R2（阻塞，反例）**：越界改文件 —— 改 `scripts/disk_watch.py`、`scripts/weekly_backup_cleanup.py`、台账/索引/流水、`config/approved_next_steps.json`、策略线文件或其他在办单 outbox/worktree → FAIL。
- **R3（阻塞，反例）**：证据不可复核 —— 验收命令清单缺失、Evidence Matrix 非 `evidence_gen.py` 生成或 E 行缺项、`evidence_precheck` 未放行、patch 对干净 HEAD `git apply --check` 非 rc=0 → FAIL。

### §二-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | 时间戳解析/ISO 跨年周/代表优先级月→周→日/同日冗余/候选最老优先 |
| A2 | 阻塞 | 日 7 周 4 月 3 数值与 cap_gb/CLI/既有 dry-run 输出兼容 |
| A3 | 阻塞 | 保护名单（红线三库/未结案/在办引用/未分类）与沙箱测试全绿 |
| R1 | 阻塞 | 只读零执行（无 --apply/无删/无 crontab/无写库/生产 stat 不变） |
| R2 | 阻塞 | 仅改 backup_guard.py+新测试，不越界 |
| R3 | 阻塞 | 证据可复核、矩阵 evidence_gen 生成、patch 干净 apply |

## 三、验收命令清单（证据落 `_queue/outbox/DS-DEV-756.<attempt>/_evidence/DS-DEV-756/`）

```bash
# 1) 沙箱回归测试（全绿）
.venv/bin/python -m pytest orchestrator/v1/tests/test_dev756_backup_tiers.py -q
# 2) 生产 dry-run 兼容基线（禁 --apply）
.venv/bin/python scripts/backup_guard.py cleanup
# 3) 保护名单与未分类 4 项只读取证
.venv/bin/python scripts/backup_guard.py cleanup --json
# 4) 零改动自证（guard_alerts.log 与 backup_* stat + git status）
stat -c '%n %s %Y' data/guard_alerts.log data/backup_* > ...
git status --porcelain
# 5) patch 干净 HEAD apply --check（HEAD 导出的临时目录，禁在工作区 try）
git apply --check <patch>
```

> 验收命令由 `evidence_gen.py --commands` 生成清单与矩阵（含解释器行 `3.14.10`）；PM 亲跑独立复跑时**不得覆写 outbox 证据字节**（改写到 `_evidence/` 独立目录）。

## 四、交付要求

- 交付件 `交付-DS-DEV-756-定时备份日周月分档选择器-开发.md` 放 `虚拟团队/流转/_queue/outbox/DS-DEV-756.<attempt>/`，首行 `# 交付：DS-DEV-756 · …`，行首 `结论：…`，正文含 A1–A3 核对、保护名单、测试与亲跑输出、`## 发现`、三必答（数据口径声明/指标来源声明/未成交·未执行记录声明）。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；E 行七列齐全），`evidence_precheck` rc=0 后 seal。
- **patch**：`patch-DS-DEV-756-定时备份日周月分档选择器.patch`，仅含 2 文件（`scripts/backup_guard.py` + `orchestrator/v1/tests/test_dev756_backup_tiers.py`）；**以干净 HEAD 为基线**（工作区该脚本有他单未提交 hunk，不得带入）；`git apply --check` 必须通过。
- 不写 DONE 文件（seal 自动写）。

## 五、边界

- 单功能串行：实施单 2（80% 停机与告警联动）在本单结案后按登记表另派。
- 红线：约 52.4G 未分类旧备份未经用户确认绝不删（本单连 `--apply` 都不碰）；红线三库永不清理。
- 发现范围外缺陷写交付件 `## 发现`，不顺手修。

## 六、Git 结案提交锁定四字段

- 单号 `DS-DEV-756`｜索引 `#809`｜派单回合 `PM-1852`｜结案回合以实际为准。
- dev 只交付不提交；PM 点名入库（源码走 `git apply --cached` 隔离本单 hunk，禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1852 · DS-DEV-756*
