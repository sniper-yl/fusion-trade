# 复核报告：DS-QA-368 · R11 独立复核 DS-DEV-728 写库备份改表级快照 + 派单模板与粗评核查同步

> **单号** DS-QA-368（#754，系统线）｜**被复核** DS-DEV-728（#745）第 1 次交付
> **复核角色** 测试质量（R11 独立复核，只读）｜**复核日期** 2026-12-30
> **复核基线** HEAD `b853120c`；被复核代码 `e91ac97d`（未推送，`gitea/master` 领先 4）
> **结论**：**打回**（2 项阻断：存量调用点回归 P0、R1 闸门未实现）

独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。

## 一、交付件指纹核验（先核后评）

| 交付件 | 声明 | 实测 | 结论 |
|---|---|---|---|
| `交付-DS-DEV-728-…-开发.md` | 8,633 B / `2202a286…` | 8,633 B / `2202a286b414301f8e39b610d19364e2` | ✅ 一致 |
| `patch-DS-DEV-728-….patch` | 31,338 B / `4bed162b…` | 31,338 B / `4bed162bdeea1bbc3c910cb9b66186cb` | ✅ 一致 |
| `粗评-DS-DEV-728-…-PM自查.md` | 4,412 B / `7794d30e…` | 4,412 B / `7794d30e8a480488de917f23929f089b` | ✅ 一致 |
| `scripts/db_snapshot.py` | 25,290 B | 25,290 B / `f6602442fbce88a6baee20386e8d4cf5` | ✅ 与粗评一致 |
| `scripts/backup_scope_check.py` | 新增 | 6,831 B / `1c61b76b45305317431ec3313240cb28` | 新增 |
| `scripts/dispatch_template.md` | 17,788 B | 17,788 B / `89ef3a67cd15a5c8d2004cd65a15c463` | ✅ |
| patch 对基线 `971ce98e` | `git apply --check` 通过 | 基线三文件 `patch -p1 --dry-run` 全部 `checking OK` | ✅ 通过 |

## 二、功能与测试（独立复跑）

复跑环境：`/home/super/workbuddy/fusion-trade`，`.venv/bin/python`（Python 3.14），HEAD `b853120c`；三文件 worktree clean。

### 2.1 通过项（独立构造探针，未采信开发证据）

| 判据 | 复跑方式 | 实测结果 | 结论 |
|---|---|---|---|
| C1 表级快照等价 | 自建 `src.db`（pos/trade/other + AUTOINCREMENT + 索引 + 触发器），`snapshot_tables(db,["pos","trade"])` | 快照仅含 `pos,trade,sqlite_sequence`；`other` 未写入；索引 `idx_pos_code`、触发器 `trg_pos` 均保留；pos/trade 行级 md5 与源库一致；`quick_check=ok`；manifest `mode=table` | ✅ |
| C2 体积比 | 交付证据 C1 算术复核 | 294,912 / 26,243,072 = 1.12% ≤ 5%；294,912 / 290,816 = 1.014 ≤ 1.5 | ✅ |
| C3 整库无理由拒绝 | `python scripts/db_snapshot.py --db <src> --out-dir <d> --prefix clitest` | `rc=2`，输出「拒绝：整库模式必须提供 --full-db-reason」，目标目录 0 文件 | ✅ |
| C3 带理由整库 | 探针 `snapshot(db,out,"fullx",keep=2,full_db_reason="why 测试理由")` | 成功生成；manifest `mode=full`、`full_db_reason` 正确落盘 | ✅ |
| C4 轮转 keep=2 + manifest 同步 | `python scripts/db_snapshot.py --selftest` | 4 份连跑后同族现存 2 份，旧快照与其 `.manifest.json` 一并删除；`quick_check` ok；缺表拒绝 rc=2 | ✅ |
| C5 粗评四态 | `backup_scope_check.py` 独立四例 | 声明一致 `PASS rc=0`；多未声明表 `FAIL rc=2`；缺声明表 `FAIL rc=2`；无 manifest `FAIL rc=2` | ✅ |
| WARN / R5 | `--threshold-bytes 1000` 触发 WARN；`--strict-warn` 复跑 | WARN `rc=0`；`--strict-warn` 下 WARN `rc=1`；PASS `--strict-warn` `rc=0` | ✅ |
| R2/R3/R4 | 同上探针 | 表级一致 PASS；未声明表未写入；轮转 keep=2 + manifest 同步 | ✅ |
| 零越权 | `git show --name-only e91ac97d` | 无 `data/`、`纲领/` 改动；`data_copy_sweep.py` 无 diff | ✅ |

### 2.2 阻断缺陷

**缺陷 1（P0，回归）：`full_db_reason` 在 API 层强制，存量 ~60 处调用点全部抛 `ValueError`。**

- 实现位置：`scripts/db_snapshot.py:211` 在 `snapshot()` 入口无条件 `raise ValueError`；`snapshot_tables()` 未受影响。
- 影响面（静态扫描 `scripts/`+`src/`，未传 `full_db_reason` 的 `db_snapshot.snapshot(` 调用点）：**65 处命中，剔除文档/注释行后约 60 处真实调用**，含：
  - `scripts/dsde155/daily_update.py:201` —— 20:00 `fusiontrader-dsde155.timer` → `dsde155_main.py --once` → R-1 日线增量备份；`dsde155_main.py:79` 无 try/except，异常直接冒泡，**R-1 失败且 R-2 分钟线 / R-3 维度刷新均不执行**；
  - `scripts/freshness_update.py:524` —— 21:45 `fusiontrader-freshness-update.timer` 备份步（try 内，被捕获后写库回滚）；
  - `scripts/slde147_cron_run.py:62` —— 每周一 09:00 全量快照 cron；
  - 另有 `de043_load.py`、`de059_ingest_c/d.py`、`dsde284_fill_adjfactor_null.py`、`slde108_st_history_incr.py` 等 50+ 一次性/回补脚本。
- A/B 实证（同一测试、同一命令，仅替换 `db_snapshot.py`）：
  - 基线 `971ce98e` 版本：`tests/test_dsde289a_freshness_update.py` → **9 passed**；
  - 当前版本：`PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q` → **1 failed, 8 passed**，失败用例 `test_run_controlled_command_success_idempotent_and_rollback`（`snap()` 调 `db_snapshot.snapshot(...)` 未传理由 → `rolled_back`）。
- 与条文口径不一致：建议条文 `建议条文-03-开发规范§六-写库备份改表级快照.md` 只要求「整库模式缺省 `--full-db-reason` 即 `rc≠0` 且不产快照」，即 **CLI 闸门**；当前实现把约束上移到 API，超出条文要求，导致存量调用点断裂。交付件与粗评均未提及调用点兼容性/回归。

**缺陷 2（阻断，判据未实现）：R1「写库单整库快照必须 FAIL 拦截」未落地。**

- 派单 R1 原文：「写库单整库快照（declared-tables 为空且 mode=full）必须 FAIL 拦截」。
- 实测：`backup_scope_check.py --snapshot <full 快照> --declared pos,trade` → **VERDICT: PASS rc=0**；`--snapshot <full 快照>`（不传 declared）→ **VERDICT: PASS rc=0**。
- 根因：`check()` 的 `full` 分支完全忽略 `declared`，只要存在 `full_db_reason` 且体积 ≤ 阈值即 PASS；无「写库单」标记位，也没有「declared 为空 + mode=full → FAIL」规则。
- 开发证据 R1 用的是 CLI `--tables ""` 拒绝，与派单 R1 的粗评闸门判据不是同一判据。

## 三、红线与约束（独立复核）

红线逐条：
- R1 数据不得造数 — **不适用**（工具/模板单，未写生产库；测试库为合成数据，未入库）
- R2 滑点显式建模 — **不适用**
- R3 策略线跳步/样本外复用 — **不适用**（系统线）
- R4 指标双管线 — **不适用**
- R5 口径对齐校验 — **不适用**（未改指标/复权口径）
- R6 预注册 — **不适用**
- R7 未提交=未交付、无实测证据不采信自述 — **通过**（交付/patch/证据齐、指纹一致；但证据仅覆盖新路径，未覆盖存量调用点，见缺陷 1）
- R8 计划字段开仓前写入 — **不适用**
- R9 IS 分解 — **不适用**
- R10 模拟盘 — **不适用**
- R11 角色不得越权代写复核报告 — **通过**（本报告独立产出）
- R11.1 批量更新索引 — **不适用**（本单不改索引）
- R12 策略线编号 — **不适用**（DS- 系统线）

约束逐条：
- C1 技术栈固定 — **通过**（纯标准库 `sqlite3`，无新依赖）
- C2 存储口径统一 — **通过**（SQLite）
- C3 指标层独立 — **不适用**
- C4 可见性分层 — **不适用**
- C5 IS 三态字段 — **不适用**
- C6 策略迭代上限 — **不适用**
- C7 批次与口径标签 — **通过**（未改数据/指标）
- C8 不引入规范外依赖 — **通过**

数据抽查 / 指标抽查 / 口径校验抽查 — **不适用**（本单无数据写入、无指标改动、无落库数据）。

## 四、流程偏差（附带报告，供 PM 裁定）

- `e91ac97d`（2026-12-30 00:05）已把 `db_snapshot.py` / `backup_scope_check.py` 等代码提交入库，而索引 #745 状态仍为「待复核」、派单自述「待 R11 通过后结案入库」；该提交未推送（`gitea/master` 领先 4）。**R11 未通过前代码已进 HEAD**，20:00 timer 读取的正是该工作区。

## 五、结论

**打回。**

原因：
1. **缺陷 1（P0）**：`snapshot()` API 强制 `full_db_reason`，约 60 处存量调用点断裂，含 20:00 日线入库、21:45 新鲜度、每周一 09:00 快照；仓内单测 A/B 由 9 passed 退化为 1 failed/8 passed。
2. **缺陷 2**：派单 R1「写库单整库快照必须 FAIL」未实现，`backup_scope_check.py` 对 `mode=full` 忽略 `declared`，实测写库单 + 整库快照返回 PASS。

补正建议（供开发参考，非本报告结论的一部分）：
- 方案 A（推荐，改动最小）：`snapshot()` 保留 API 向后兼容（`full_db_reason=None` 时不再抛错，仅在 CLI 缺省 `--full-db-reason` 时 `rc=2`），把「写库单只准表级」的强制放在 CLI + `backup_scope_check.py` 闸门；或
- 方案 B：保留 API 强制，但同批迁移全部 60+ 调用点，并在交付件给出逐调用点清单与回归结果。
- 缺陷 2：`check()` 增加「写库单」入参（如 `--write-task`）或按「`declared` 为空 + `mode=full` → FAIL」落地，并补正例（写库单 + 整库快照 → FAIL rc=2）。
- 注意：`e91ac97d` 已入库未推送，补正须用**新提交**修复，不得 amend 已推送历史。

## 六、三必答声明

- **数据口径声明**：本单无数据口径变更；未读取或写入生产库；表级快照探针使用合成测试库，非真实行情，未入库。
- **指标来源声明**：本单无指标计算、无外部指标引用；报告内所有数字均来自复核方本机实跑命令输出，见 Evidence Matrix。
- **未成交·未执行记录声明**：本单为工具/模板复核，无交易、无下单、无实盘动作；未修改生产库、未删除任何数据文件、未执行 `git add .` / `git add -A`。

## 七、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | md5sum 交付件 patch 粗评 | 交付 2202a286 patch 4bed162b 粗评 7794d30e 三指纹与声明一致 | 虚拟团队/流转/_queue/outbox/DS-QA-368.1/evidence-E1-fingerprint.txt | 1798560807 | 356 | 773f47e970f194f6de36cd0f8ce6ab81 |
| E2 | python db_snapshot 表级探针 pos trade | 仅 pos trade sqlite_sequence 写入 other 未写入 索引触发器保留 行 md5 一致 quick_check ok | 虚拟团队/流转/_queue/outbox/DS-QA-368.1/evidence-E2-table-snapshot.txt | 1798560807 | 408 | 4c3d26c38b7047605262e6aef6192efb |
| E3 | python db_snapshot CLI 无理由 加 backup_scope_check 整库 declared | CLI rc 2 零文件 粗评对写库单加整库快照返回 PASS rc 0 | 虚拟团队/流转/_queue/outbox/DS-QA-368.1/evidence-E3-cli-and-R1.txt | 1798560807 | 335 | 28197df1da8b88c0b28f06245e022019 |
| E4 | python db_snapshot --selftest | 轮转 keep 2 manifest 同步 缺表拒绝 红线未命中 全部通过 | 虚拟团队/流转/_queue/outbox/DS-QA-368.1/evidence-E4-selftest.txt | 1798560807 | 2359 | 7e9048c3e3e193464a29fc9e9da65e8e |
| E5 | PYTHONPATH scripts pytest test_dsde289a_freshness_update | 基线 971ce98e 9 passed 当前 HEAD 1 failed 8 passed | 虚拟团队/流转/_queue/outbox/DS-QA-368.1/evidence-E5-regression-ab.txt | 1798560807 | 277 | 0d49166b64684a1824f4588f3ee45155 |

## 八、可复跑证据索引

```bash
# 指纹
md5sum 虚拟团队/流转/交付-DS-DEV-728-*.md 虚拟团队/流转/patch-DS-DEV-728-*.patch 虚拟团队/流转/粗评-DS-DEV-728-*.md

# C3 CLI 拒绝
.venv/bin/python scripts/db_snapshot.py --db <src.db> --out-dir <d> --prefix clitest; echo rc=$?

# C4 自检
.venv/bin/python scripts/db_snapshot.py --selftest

# C5 四态
.venv/bin/python scripts/backup_scope_check.py --snapshot <table.db> --declared pos,trade
.venv/bin/python scripts/backup_scope_check.py --snapshot <full.db> --declared pos,trade   # 缺陷 2：应 FAIL，实测 PASS

# 缺陷 1 A/B
PYTHONPATH=/tmp/base:scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q   # 基线 9 passed
PYTHONPATH=scripts              .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q   # 当前 1 failed, 8 passed
```
