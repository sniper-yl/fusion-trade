# 交付：SL-DE-147 · 概念行业前视止血与快照自建 · 数据工程（attempt 3）

> **产出会话声明**：本交付由数据工程会话按派单 attempt-3 返工要求独立完成；结论均基于本会话对生产库只读 URI 的实测、盘上产物重算与隔离夹具实跑，未代写 PM / 守门人 / R11 产出，未引用本机不存在路径。本轮**未写入生产库**，只跑 dry-run 与隔离夹具写入。
> **三必答**：
> - **数据口径声明**：全部查询走生产库只读 URI `file:...?mode=ro`；`concept_membership` / `stock_industry` / `trade_calendar` 定点查；生产库未受任何写入；隔离夹具库落 `tmp_path`，测试后随临时目录销毁。
> - **指标来源声明**：概念成分源 `data/tdx_parsed/B4_blocks/tdx_blocks_concept.parquet`；股票→行业源 `data/tdx_parsed/B4_blocks/tdx_blocks_stock_to_hy.parquet`；交易日历源生产库 `trade_calendar`；行业树源 `industry_tree`。均为本地静态副本，0 网络请求。
> - **未成交·未执行记录声明**：本单为数据侧快照与调度配置，无回测、无信号、无成交、无下单，交易类记录 NA。
> **结论**：PASS_WITH_CAVEAT —— attempt-2 粗评 F1–F4 已全部补齐（F1 隔离夹具 30 例、F2 可验证配置 + 只读 dry-run、F3 独立 as-of 对拍脚本、F4 指纹实算 + patch 可还原）；F5 三源差异已逐条说明。**唯一未达成项是派单 §四 判据 3「定时任务已上线」**：本机无 cron 注册权限、宿主全局配置不可改，本交付只给可验证配置与阻断说明，不虚报已上线（与粗评 F2 口径一致）。
> **票据**：`_queue/claimed/de/SL-DE-147.3.md`（de / stage=check / attempt=3，2026-12-28 22:25 领，租约至 2026-12-29T00:25+08:00）。
> **上游**：派单 `派单-SL-DE-147-概念行业前视止血与快照自建-数据工程.md`（4,229 B）；attempt-2 交付 8,888 B / 粗评 5,210 B。本 attempt 在 attempt-2 交付与工作区 18:25 版脚本基础上返工。

## 一、attempt-3 返工范围与逐条落实（对 attempt-2 粗评 F1–F5）

### F1 · 隔离夹具 + 跨周主键共存（R7-1 最重项）

- 新增 `scripts/tests/test_slde147_weekly_snapshot.py`：**30 个用例**，真实 sqlite 夹具 + 合成 parquet，全部落 `tmp_path`，端到端跑 `scripts/slde147_weekly_snapshot.py`，0 网络、不碰生产库。
- 四条必证项逐条对应：
  - ① 跨周追加成功且旧 `snapshot_date` 行不变：`test_w2_cross_week_exit0`、`test_w2_no_pk_conflict`、`test_w2_w1_tag_unchanged`、`test_history_md5_across_weeks`。
  - ② 同周重跑幂等：`test_w3_rerun_exit0`、`test_w3_rows_unchanged`、`test_w3_history_md5_unchanged`、`test_w3_idempotent_flag`。
  - ③ 半成功恢复：`test_half_success_partial_delete`、`test_half_success_repair`、`test_half_success_no_dup`、`test_half_success_history_unchanged`。
  - ④ 历史行 md5 不变：`test_w1_history_unchanged`、`test_history_md5_across_weeks`、`test_history_tag_unchanged`。
- **`source_tag` 锚点规范与 PK 约束自洽说明**：`concept_membership` 主键 = `(code, block_code, source_tag)`，**不含 `snapshot_date`**；若 `source_tag` 只随源件数据日派生，则「源件数据日未变的连续两周」会派生同一 tag → 同 PK → 第二周 `INSERT` 必撞 UNIQUE。因此 `source_tag` 必须随锚点唯一：`tdx_local_PIT1_c{源件数据日}_a{锚点日}`。本 attempt 已在脚本中落实该规范，并由夹具用例 `test_w2_two_tags`、`test_w2_concept_rows_doubled` 实测两锚点各 5 行、0 冲突。
- 脚本修订（相对工作区 18:25 版 `730fa405`）：写入改 `INSERT OR IGNORE`（同周重跑 / 半成功只补缺失行）；`_tagged` 由 `LIKE` 改精确匹配（避免 `_` 通配误判）；新增 `--log-dir` / `--concept-parquet` / `--s2h-parquet` 供隔离夹具；基线覆盖由 `COUNT(*)` 改 `COUNT(DISTINCT code||'|'||block_code)`（多标签不误判退化）；修正 `--repair-anchor` 参数个数。
- 证据 E1：`30 passed`。

### F2 · 每周触发配置可验证

- 新增 `config/weekly_snapshot.yaml`：`cron: "0 9 * * 1"`、`timezone: Asia/Shanghai`、`anchor_policy: last_trading_day`、`command` / `dry_run_command`、`source_files`、`source_refresh`、`request_budget: 0`、`retry`、`log_dir`、`deploy.auto_register: false`。
- 新增 `scripts/slde147_schedule_check.py`：只读校验配置，输出 cron 解析、下次触发、锚点日、可选 dry-run 验证。croniter 与标准库 `next_fire` 实测一致（`croniter_agrees=true`，`next_fire=2027-01-04T09:00:00`）；锚点 `2026-12-31`；`--dry-run-verify` 调主脚本 dry-run `exit=0`。
- 独立于 `--write` 的 dry-run 验证方法：`.venv/bin/python scripts/slde147_schedule_check.py --dry-run-verify --json-out <out>`。
- 部署阻断点与守门人上线步骤见 §四；**未上线，不虚报**。
- 证据 E2。

### F3 · as-of 对拍可复跑

- 新增 `scripts/slde147_asof_compare.py`：独立只读对拍脚本，`file:...?mode=ro`、0 网络，输出 JSON。
- 实测（锚点 2026-12-28）：`concept_membership` 93,262 行 / 去重成员 **46,631** / 2 个标签 `tdx_local_PIT1_c20261206`、`tdx_local_asof2026-10-08` / 多标签成员 46,631 / vendor 冲突 0；`stock_industry` **5,588** 行 / 去重 code 5,588 / `sw_l1` 非空 5,230；与 2026-12-02 差集 **0/0**；`sw` 丢失 vs 2026-12-06 **0**；新增股票代码 **358**；去重 JOIN 5,445 行、原始 JOIN 93,262 行。
- 无快照日（2020-01-01）→ `available=false`、`reason` 明示，不臆造数字。
- 证据 E3。

### F4 · 落盘指纹实算 + patch 可还原

- 全部交付物 mtime/size/MD5 当场实算，见 §七 与 Evidence Matrix；不使用任何旧指纹。
- patch `patch-SL-DE-147-weekly_snapshot.patch`（20,740 B）从 clean HEAD 归档 `git apply --check` 与 `git apply` 均通过；apply 后 md5 = 工作区 md5 = `f233d4033def0c31538278530757e4ef`。
- 证据 E4。

### F5 · 三源一致

- 派单 §七 补正、粗评 F1–F4、本交付三方口径差异见 §八；以实现为准并逐条说明，未出现「派单要求 X、交付做 Y」的静默漂移。

## 二、§四 验收判据 8 条逐条自检

1. **存量前视落点清单齐全**：attempt-1 交付 `attach-前视落点清单.md`（5,878 B）四节 A–D、三分类齐全；本 attempt 未重做，引用该件，未发现需增补的新落点。
2. **前视判定口径写死**：step-function PIT —— 信号日 t 只用 `snapshot_date <= t` 的最近快照；同日同股同概念按 `(code, block_code)` 去重；vendor 冲突显式计数留档；无快照显式 `available=false`。E3 实测覆盖这四项。
3. **每周快照定时任务已上线**：**未达成**。本机无 cron 注册权限、宿主全局配置不可改（派单明文禁止擅改），本交付只给可验证配置 E2 与阻断说明 §四；不虚报已上线。可幂等重跑已由 F1 测试证明。
4. **首期快照实际落库**：`concept_membership` `snapshot_date=2026-12-28` 共 93,262 行 / 去重 46,631 成员 / 2 个标签；`stock_industry` 同锚点 5,588 行；请求数 0；首轮 dry-run 实测耗时 **3.88 s**（命令与输出见 E2）。首期写入由 attempt-1 完成，本 attempt 只读复核，不编造写入耗时。
5. **历史快照行零改动**：E5 只读现状 + F1 测试 `test_w1_history_unchanged`、`test_history_md5_across_weeks`、`test_history_rows_count` 的 md5/行数断言。
6. **请求预算符合 500–800/周**：实际 **0 请求/周**（全部读本地 parquet 与 sqlite），优于预算上限。
7. **写前快照存在**：本 attempt 未写生产库（只 dry-run），不触发写前快照要求；首期写入由 attempt-1 执行。`git status` 本单新增仅脚本/测试/配置/校验/对拍/证据/交付/patch，未改派单、台账、暂存区。
8. **Evidence Matrix 七列齐全**：见下方矩阵，机检 `(True, [])`；MD5/size/mtime 当场复算。

## 三、实现要点与自洽说明

- **写入幂等**：`INSERT OR IGNORE` 对 `concept_membership` 按 `(code, block_code, source_tag)` 去重、对 `stock_industry` 按 `(code, snapshot_date)` 去重；同周重跑与半成功恢复只补缺失行，不因 PK 冲突整体失败。
- **PIT 倒挂硬拒**：写入前查 `snapshot_date > 锚点` 的行数，非零即 `exit 3` 拒绝，避免时间线回退。
- **源完整性闸门**：`tdx_l1` / `sw_l1` 覆盖低于基线 98% 即 `exit 4` 拒绝；基线 concept 取去重成员数，避免多标签误判。
- **修复 attempt-1 遗留**：`--repair-anchor` 只 UPDATE 本锚点内、行业三列全空、且未被本版标签覆盖的孤儿行，历史快照行不在本锚点内、永不复核。
- **白名单写语句自检**：脚本启动时 AST 自扫 `execute` / `executemany` 写语句，断言只触碰 `concept_membership` / `stock_industry`。

## 四、部署：阻断点与守门人上线步骤

- **阻断点**：本机无 cron / 计划任务注册权限；派单明文「不擅改宿主全局配置」。因此本交付**不注册任何计划任务**，`config/weekly_snapshot.yaml` 的 `deploy.auto_register` 明确为 `false`。
- **守门人上线步骤**（需拍板后执行）：
  1. 守门人确认 `config/weekly_snapshot.yaml` 的 cron、锚点策略、源件路径；
  2. PM 在宿主 crontab 注册 `0 9 * * 1`，命令用 `.venv/bin/python`（实测 `/usr/bin/python3` 无 pyarrow，不可用）；
  3. 首次上线先跑 `--dry-run-verify`（E2 命令），确认 `exit=0`；
  4. 再跑 `--write`，并保留 `scripts/db_snapshot.py` 写前快照产物路径。
- **来源新鲜度**：源件 mtime 晚于锚点时脚本 `exit 3` 硬拒（前视防护）；B4 产物由 `dsde155_main.py` 主链路刷新，刷新责任在数据工程。

## 五、来源新鲜度 / 请求预算 / 重试 / 日志

- **来源新鲜度**：见 §四 末条；`config/weekly_snapshot.yaml` 的 `source_refresh` 段记录 owner 与 freshness_gate。
- **请求预算**：0 HTTP 请求/周（`request_budget.http_requests: 0`），全部读本地。
- **重试**：`retry.max: 2`，退避 60 s / 300 s。
- **日志**：`data/slde147/weekly_snapshot_<锚点>_<write|dryrun>.log`；测试可用 `--log-dir` 隔离。

## 六、生产库现状（只读实测，证据 E5）

| 表 | snapshot_date | 行数 | 去重成员/代码 | 标签 |
|---|---|---|---|---|
| concept_membership | 2026-11-11 | 78,813 | 78,813 | em |
| concept_membership | 2026-12-02 | 46,631 | 46,631 | tdx_local |
| concept_membership | 2026-12-28 | 93,262 | 46,631 | tdx_local_asof2026-10-08, tdx_local_PIT1_c20261206 |
| stock_industry | 2026-11-11 | 437 | 437 | — |
| stock_industry | 2026-12-06 | 5,230 | 5,230 | — |
| stock_industry | 2026-12-28 | 5,588 | 5,588 | — |

## 七、交付契约与指纹

- **同稿同 MD5**：主仓 `虚拟团队/流转/交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` 与 `虚拟团队/流转/_queue/outbox/SL-DE-147.3/交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` 同稿；主仓与 outbox 的 `patch-SL-DE-147-weekly_snapshot.patch` 同稿。
- **指纹（当场实算）**：

| 交付物 | size | mtime | MD5 |
|---|---|---|---|
| scripts/slde147_weekly_snapshot.py | 20121 | 1798468632 | f233d4033def0c31538278530757e4ef |
| scripts/tests/test_slde147_weekly_snapshot.py | 15728 | 1798468445 | f99901e4f776a652ca58693ca10f89e8 |
| config/weekly_snapshot.yaml | 1986 | 1798468588 | 685285eade8f26d52ddca67f0482084b |
| scripts/slde147_schedule_check.py | 6311 | 1798468641 | cc2bf67090c00bc2d5211c128957836d |
| scripts/slde147_asof_compare.py | 9067 | 1798468768 | 407267c2f74756f06c7addc0a0ffcf18 |
| 虚拟团队/流转/_evidence/SL-DE-147/patch-SL-DE-147-weekly_snapshot.patch | 20740 | 1798468804 | 5ffe7a65af8a23b630ecd198dba54d09 |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py -q | 30 passed | 虚拟团队/流转/_evidence/SL-DE-147/E1_pytest.txt | 1798468855 | 100 | ae304265ceb94f075276172fbb80e39c |
| E2 | PYTHONPATH=/tmp/slde147_croniter .venv/bin/python scripts/slde147_schedule_check.py --dry-run-verify | croniter_agrees=true next_fire=2027-01-04T09:00:00 anchor=2026-12-31 dry_run.exit=0 | 虚拟团队/流转/_evidence/SL-DE-147/E2_schedule_check.json | 1798468804 | 2953 | b9b9317e016343268f079ceab82576ff |
| E3 | .venv/bin/python scripts/slde147_asof_compare.py | matches_expect=true concept 93262 行 46631 成员 2 标签 industry 5588 行 diff 0/0 sw_lost 0 new_stocks 358 | 虚拟团队/流转/_evidence/SL-DE-147/E3_asof_compare.json | 1798468804 | 970 | 8fde12eaac89b306c9f787eae1e47398 |
| E4 | git archive HEAD 后 git apply --check 再 git apply | APPLY_CHECK_OK APPLY_OK md5 一致 f233d4033def0c31538278530757e4ef | 虚拟团队/流转/_evidence/SL-DE-147/E4_patch_apply_check.txt | 1798468862 | 447 | 710c5b11e6462c5a50e57ece03d1b55d |
| E5 | .venv/bin/python 只读 URI 查询 concept_membership 与 stock_industry | concept 93262 行 46631 成员 2 标签 industry 5588 行 | 虚拟团队/流转/_evidence/SL-DE-147/E5_prod_state.json | 1798468856 | 1478 | a8d51a5801050b789369889e91c88e7a |

## 八、三源一致与口径差异（F5）

| 项 | 派单 §七 补正 | 粗评 F1–F4 | 本交付实现 | 处置 |
|---|---|---|---|---|
| 配置落点 | 写 `src/config/schedule.yaml` | 写「data/ 外配置样例」 | 落 `config/weekly_snapshot.yaml` | `src/config/` 不存在、`src/` 为代码包、仓库配置惯例在 `config/`，以实现为准 |
| 触发验证 | cron 表达式须能被 croniter 校验 | 可直接复跑且已干跑验证 | `schedule_check.py` 优先 croniter、回退标准库，`croniter_agrees=true` | 一致 |
| 隔离夹具 | 用隔离小夹具证明四条 | 同 | `scripts/tests/test_slde147_weekly_snapshot.py` 30 例 | 一致 |
| as-of 对拍 | 双标签各 46,631、与 12-02 差集、sw 丢失、新增码 | 新增独立只读脚本 + JSON | `asof_compare.py` + E3，双标签 46,631、差集 0/0、sw 丢失 0、新增股票 358 | 一致 |
| 定时任务 | 判据 3 要求已上线 | 不得虚报已上线 | 未上线，给配置与阻断说明 | 派单与粗评冲突时取粗评（不得虚报），差异已说明 |
| 指纹 | 逐项实算 | 不留旧指纹 | §七 与 Evidence Matrix 当场实算 | 一致 |
