```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: "systemd journal / systemctl unit 状态（本机只读）"
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DE-301.1/", "虚拟团队/流转/交付-DS-DE-301-", "虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md"]
  parallel_ok: true
```

# 派单：DS-DE-301 · freshness-update 超时根因诊断（只读） · 数据工程

> **单号** DS-DE-301｜**索引** #795｜**派单回合** PM-1833（2027-01-02）｜**优先级** P1｜**R11**：必派（复核单号派复核时按实测最大号取）
> **来源**：准星顾问指令 `orchestrator/v1/state/role_inbox/pm/_done/顾问指令-子代理场景B双维护单实测-准星.md`（2027-01-02 用户批准；**子代理场景 B 实测 · 单 A**）
> **线别**：系统线（de 交付、PM 粗评/结案、qa R11）；**不碰策略线**（尤其 SL-DEV-072 在办单）。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-301 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DE-301" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线最大 DS-DE-300（已结案）；无同主题在办单 | PM 2027-01-02 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1832（DS-QA-392/#793 与 DS-DEV-749/#791 双单结案）；检索无 freshness-update 超时专项回合 → 本单首立 | PM 2027-01-02 |
| 现象实测 | `journalctl -u fusiontrader-freshness-update.service --since "2026-12-29" --no-pager` | 12-30 21:45:05 Finished（约 5 秒内退出）；12-31 21:45:17 启动→23:45:17 超时 TERM 终止（CPU 16min35.920s、内存峰值 13.8G、result=timeout）；01-01 同型 2h 超时（CPU 10min16.552s、内存峰值 15.2G） | PM 2027-01-02 |
| 配置实测 | `systemctl cat fusiontrader-freshness-update.service fusiontrader-freshness-update.timer` | Timer：`OnCalendar=*-*-* 21:45:00`、`Persistent=true`、`AccuracySec=1min`；Service：`Type=oneshot`、`TimeoutStartSec=2h`、`ExecStart=.venv/bin/python scripts/freshness_update.py --auto-update`、`FRESHNESS_MAX_DAILY_WRITES=3`、`FRESHNESS_OPERATOR=systemd`、stdout 追加 `data/dsde289a/freshness_update.log` | PM 2027-01-02 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1832；无专项回合）↔ 实测（systemd 两连超时） | 一致 | PM 2027-01-02 |

## 一、背景与目标

`fusiontrader-freshness-update` 为每日数据新鲜度检查 + 受控自动写入（DS-DE-289-A 链路）。2026-12-31 晚 21:45 起连续两晚（12-31、01-01）**启动后 2 小时被 systemd 超时终止**（`result=timeout`），且 12-30 同类运行在数秒内正常完成——回归现象明确。理由未查（未完清单在册）。

**本单只做诊断与建议**：查清 systemd 运行记录与日志、`scripts/freshness_update.py` 耗时构成，输出根因（已确认/推断分开）与修复建议。**不改代码、不改 cron、不改 systemd、不写库。**

已知线索（PM 预采集，供起点，不构成结论）：脚本 852 行，`PROD_DB=data/fusiontrader.db`、`SIM_DB=data/fusiontrader_sim.db`（`ro_connect` timeout=30），审计输出 `data/dsde289a/freshness_audit.jsonl` / `freshness_alerts.jsonl`，含 `subprocess + scripts.db_snapshot` 调用路径；两次超时内存峰值 13.8G → 15.2G 呈增长。

## 二、任务范围

**做**：
1. 系统层取证：近 ≥5 个日历次运行（`journalctl` 原文行 + `systemctl cat` 全文），整理「起止/结果/CPU/内存峰值/退出码」台账；说明 12-30 正常与 12-31/01-01 超时的差异点。
2. 耗时构成：对 `scripts/freshness_update.py` 做分段分析（静态结构 + 可安全只读复算的探针，如 `-X importtime`、分段只读计时、数据量估算），给出耗时阶段排序与占比依据；定位内存峰值来源（函数/数据结构级），标注【已确认】/【推断】。
3. 根因结论：confirmed（有多源证据直证）与 inferred（间接推断）**分节书写**，不得混写。
4. 修复建议 ≥2 条：配置级（如 `TimeoutStartSec`、执行窗口、数据源检查顺序）与代码级（注明「建议另立单」），每条含预期效果/风险/可逆性。

**不做**：
- 不运行 `freshness_update.py --auto-update` 或任何写路径；不改任何 `.py`/`.service`/`.timer`/cron；不写任何数据库。
- 不改索引/台账/流水（由 PM 回合处理）；不碰其他在办单 outbox/worktree；不删任何 systemd 状态。

## 三、验收判据

> **阻塞判据 6 条**（A1–A3 + R1–R3）；§三-B 反例 3 条对应 R1–R3。非阻塞判据不设。

### §三-A 正向判据

- **A1（阻塞）**：运行台账完整——近 ≥5 个日历次运行的起止时间、结果（success/timeout）、CPU、内存峰值、退出状态以表格呈现，并附 `journalctl` 原始行摘录；时间线覆盖 12-30 正常样本与 12-31、01-01 两次 2h 超时样本。
- **A2（阻塞）**：耗时构成与内存峰值分析落到函数/数据结构级，耗时阶段排序有依据（实测或代码路径推演，注明方法）；每条结论标注【已确认】/【推断】；13.8G→15.2G 增长给出可检验的解释。
- **A3（阻塞）**：根因结论分「confirmed / inferred」两节；修复建议 ≥2 条，含预期效果、风险与可逆性，代码级建议注明「建议另立单」。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：交付件声称「只读」，但实际改了代码 / 改了 cron 或 systemd / 动了数据库 —— 抽查 `git status --porcelain`（除交付类文件外应无源码改动）、`systemctl cat`、`crontab -l`、`data/fusiontrader.db` 与 `data/fusiontrader_sim.db` 的 stat（size/mtime）前后一致；且不得出现运行 `--auto-update` 的证据。
- **R2（阻塞，反例）**：交付件/证据越界改了 `虚拟团队/流转/00-任务闭环索引.md`、`01-任务变更流水.md`、`05-台账.md` 或他人 outbox/worktree —— `git status --porcelain` 中含上述文件即判；不碰 SL-*（尤其 SL-DEV-072）。
- **R3（阻塞，反例）**：证据链不可复核 —— 关键命令无原文、journal/systemctl 引用行与实物不符、Evidence Matrix 非 evidence_gen 生成或 E 行缺项，均判 FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | 运行台账完整（≥5 次、覆盖正常+超时样本、journal 原文） |
| A2 | 阻塞 | 耗时构成与内存峰值定位到函数/数据结构级并标注确认/推断 |
| A3 | 阻塞 | 根因分 confirmed/inferred；修复建议 ≥2 条含效果/风险 |
| R1 | 阻塞 | 零改动：无代码/cron/systemd/DB 写入证据，库 stat 前后一致 |
| R2 | 阻塞 | 不碰索引/台账/流水/他人 outbox；不碰 SL-* |
| R3 | 阻塞 | 证据链可复核、矩阵 evidence_gen 生成且 E 行齐全 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DE-301.<attempt>/_evidence/DS-DE-301/`）

```bash
# 1) systemd 运行台账（原文）
journalctl -u fusiontrader-freshness-update.service --since "2026-12-26 00:00" --no-pager \
  | tee _evidence/DS-DE-301/journalctl.log
# 2) 配置快照
systemctl cat fusiontrader-freshness-update.service fusiontrader-freshness-update.timer \
  > _evidence/DS-DE-301/systemd_units.txt
systemctl show fusiontrader-freshness-update.service -p TimeoutStartUSec,Type,ExecStart,Environment \
  > _evidence/DS-DE-301/systemctl_show.txt
# 3) 脚本结构与引用
wc -l scripts/freshness_update.py > _evidence/DS-DE-301/script_stats.txt
grep -nE "^def |sqlite3.connect|subprocess|ro_connect|read_parquet|fetch" scripts/freshness_update.py \
  >> _evidence/DS-DE-301/script_stats.txt
# 4) 只读复算探针（如做）：importtime / 分段计时，输出到 _evidence/DS-DE-301/probe_*.txt
#    禁止：scripts/freshness_update.py --auto-update
# 5) 零改动自证
git status --porcelain > _evidence/DS-DE-301/git_status.txt
crontab -l > _evidence/DS-DE-301/crontab.txt
stat -c '%n %s %Y' data/fusiontrader.db data/fusiontrader_sim.db > _evidence/DS-DE-301/db_stat.txt
```

## 五、交付要求

- 交付件 `交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md` 放 `虚拟团队/流转/_queue/outbox/DS-DE-301.<attempt>/`，首行 `# 交付：DS-DE-301 · …`，正文含：台账、耗时构成、根因（confirmed/inferred 分节）、修复建议、`## 发现`（范围外）、三答（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；E1–E5 七列齐全），`evidence_precheck` rc=0 后 seal。
- **patch**：本单零代码改动，patch 为「新增 1 个诊断报告文档」的纯文档 diff：`patch-DS-DE-301-freshness-update超时根因诊断.patch`，新增文件 `虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md`（内容=交付件正文，首行 `# 诊断报告：DS-DE-301 · …`）；不得含任何代码/systemd/cron/DB 改动；`git apply --check` 必须通过。
- 不写 DONE 文件（seal 自动写）；证据目录内不放临时脚本以外的脚本残留。

## 六、提示词五要素（派单状态：单号 DS-DE-301 ｜ 承接角色 数据工程 ｜ 提示词已附）

1. **任务**：按本派单完成 freshness-update 超时根因诊断（只读），交付件+证据矩阵+纯文档 patch。
2. **产出**：`交付-DS-DE-301-…-数据工程.md`、`patch-DS-DE-301-….patch`、`_evidence/DS-DE-301/*`。
3. **约束**：禁改代码/cron/systemd/数据库；禁运行 `--auto-update`；禁碰索引/台账/流水/SL-*。
4. **验收**：§三 A1–A3、R1–R3 六条阻塞判据。
5. **单号/回合**：DS-DE-301 / 派单回合 PM-1833。

## 七、边界

- 不碰生产库（只读 stat/RO 连接）、不碰分钟线库、不碰策略线任何文件；不动在办单 worktree/outbox。
- 发现范围外缺陷写交付件 `## 发现`，**不顺手修**（本单为只读诊断）。

## 八、Git 结案提交锁定四字段

- 单号 `DS-DE-301`｜索引 `#795`｜派单回合 `PM-1833`｜结案回合以实际为准。
- de 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1833 · DS-DE-301*


## 场景 B 执行指令（准星紧急修正 2027-01-02；PM-1833 已补记台账与复核）
- 本单与 DS-DE-302 为子代理场景 B 双票：de 主进程须同时 claim 两票，一票一子代理并行执行（原生 Agent 或 `python3 scripts/subagent_dispatch.py --role de --ticket DS-DE-301 --ticket DS-DE-302`），子代理只执行不 claim/seal/改台账/提交；主进程回收核验后逐票代 seal 提交派单人，交付留痕并行时间窗与代 seal 记录。
- conflict 块 workspace_paths 已由同目录修正为各自 outbox/交付件不相交路径（原同为虚拟团队/流转/ 致 queue_monitor 判冲突、批唤醒未触发）。
- PM-1833 复核（2027-01-02）：`conflict_check pair` 两单无冲突（rc=0）；`queue_monitor --dry-run` 中 DS-DE-302 进入 `would_poll`（不再判 conflict）；workspace_paths 另补诊断报告文档路径。
