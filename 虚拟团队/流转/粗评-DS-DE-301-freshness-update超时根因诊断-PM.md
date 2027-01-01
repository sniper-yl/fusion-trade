# 粗评：DS-DE-301 · freshness-update 超时根因诊断（PM 亲跑）

- 单号：DS-DE-301｜索引 #795｜派单回合 PM-1833｜粗评回合 PM-1835（2027-01-02）｜承接角色：数据工程｜粗评人：PM
- 交付：outbox `DS-DE-301.1`（attempt 1，de 主进程代 seal，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论「超时夜 2h 预算耗于整库快照+quick_check+71 表 COUNT(*) 校验阶段，更新子进程几乎未展开」经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 交付 20,930 B / `e34ce21b6cf86e25239d3d9aa7e50645`；patch 21,497 B / `76e086e41c903d1b8320c6fb5b02f00c`，与 `.accepted_manifest.json` 逐项一致 | ✅ |
| evidence_gen --check | 标记/指纹/摘要格式一致（rows=10，fp=`65dd5521c5a19a1c44c8999cf00ee29b`） | ✅ rc=0 |
| evidence_precheck | 产物 size/MD5/rc 全对；6 条「提示」均为配置片段/审计标题引用（非代码原文），不阻断 | ✅ 放行 |
| 交付件首行 | `# 交付：DS-DE-301 · …`（边界合法） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场且口径正确 | ✅ |
| 证据矩阵 | 七列 E1–E10 + 解释器行（3.14.10），E 编号连续 | ✅ |

## 二、PM 亲跑抽查（独立复现）

| 抽查项 | PM 命令/方法 | 结果 |
|---|---|---|
| systemd 配置 | `systemctl show fusiontrader-freshness-update.service -p TimeoutStartUSec,Type,ExecStart,Environment` | `Type=oneshot`；`TimeoutStartUSec=7.2M`（2h）；`ExecStart=.venv/bin/python scripts/freshness_update.py --auto-update`；env `FRESHNESS_MAX_DAILY_WRITES=3`/`FRESHNESS_OPERATOR=systemd` ✅ |
| journal 运行史 | `journalctl -u fusiontrader-freshness-update.service --since "2026-12-26"` | 7 次运行与交付 §三 一致：12-26/27 秒级成功；12-29 03:30 超时；12-29 21:45 成功 14m25s；12-31 03:30 超时；12-31 21:45 超时（CPU 16min35.920s/13.8G）；01-01 21:45 超时（CPU 10min16.690s/15.2G） ✅ |
| 快照 manifest | 读 `data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db.manifest.json` + 汇总 rows | `mode=full`、`table_count=71`、`bytes=9,378,918,400`、`sum(rows)=55,497,278`、`rows_skipped=false`，与交付 §3.1 逐字一致 ✅ |
| 时间线 mtime | `stat` 快照 db / manifest / limit_marks / backup_de080 | 快照 db 21:49:22.26（9,378,918,400 B）；manifest 23:37:38.30；`limit_marks.pkl` 23:37:48.21；`backup_de080_20270101_233749.db` 23:44:21.42（9,378,918,400 B）✅ |
| 审计行 | `grep rolled_back data/dsde289a/freshness_audit.jsonl` | 12-29 3 条（full_db_reason 缺失快速失败，已由 02043d50 修复）；12-31 05:07:30 与 22:56:19 两条（`dsde227_derived_refresh.py --once` `timeout=3600` 子进程超时）；01-01 无审计行（SIGTERM 前未落盘）——与交付 §3.1 对照一致 ✅ |
| 探针 A/B/C/D | 读 `probe*_*.txt` 原值 | A 12.41s / 254,176 KB；B 2.98s（45d rows=188,088）/0.02s（1d rows=5,214）；C 两段 `rc=124`（150s 上限）；D 1.82s / 28,160 KB ✅ |
| 脚本行号 | `sed -n` 逐行核对 | `freshness_update.py` 74=ro_connect、501=timeout 3600、537=subprocess check、800=main、809=retry-backoff 300；`db_snapshot.py` 109=_quick_check、124=10GiB 阈值、159=_full_row_stats、162=skip 文案 ✅ |
| 零写库 | `stat data/fusiontrader.db data/fusiontrader_sim.db` vs E10 后值 | 9,378,918,400 B / mtime 1798806803；225,280 B / mtime 1798209798 —— 与 E10 after 完全一致 ✅ |

## 三、形式代改登记（PM 执行，2027-01-02）

1. **patch 目标路径修正**：outbox 封存 `patch-DS-DE-301-doc.md.patch` 新增的是 `_queue/outbox/DS-DE-301.1/交付-…md`（gitignored 运行态路径），与派单 §五「新增 1 个诊断报告文档（`虚拟团队/流转/诊断报告-DS-DE-301-…md`）」不符。处置：outbox 封存原件**不动**；在流转侧生成报告文档 `诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md`（21,046 B，正文=交付件正文、首行改 `# 诊断报告：…`）+ 重生成 `patch-DS-DE-301-freshness-update超时根因诊断.patch`（22,028 B / MD5 `4890a57785e9506593672b39304e1ff4`），干净 HEAD `git apply --check` 通过。
2. **交付件头部补 patch 声明**：流转副本在「单号」行后插入 `> **patch**：…（22,028 B / MD5 4890a577…）`，供 `close_release.py` 解析（同 DS-DEV-748/749 先例）。
3. 报告文档与交付件正文一致（仅首行不同），无实质内容改动。

## 四、caveats（非阻断）

- ① **基线差异**：de 会话基线 `5f78804`；当前 HEAD 已前移，且并行会话 2027-01-02 00:13 已改 `scripts/freshness_update.py` 等（未提交）。de 在交付 §一 明确声明未触碰，实测 de 证据 `git_status` 与当前工作区一致，无归因错误。
- ② **12-31 与 01-01 路径不同**：01-01 主线=校验阶段耗尽 2h（mtime 直证）；12-31 另有 `dsde227` 子进程 3600s 超时+回滚路径（E8）。交付已按【已确认/推断】分开，不矛盾。
- ③ **转录微差**：交付正文引用 01-01 CPU `10min16.552s`，journal 原文为 `10min16.690s`（E1 原件为准），不影响结论。
- ④ **probe C 推断性**：冷库 60–100min 为 150s 分段超时下的推断（交付已标注【推断】），quick_check 与行统计的精确拆分需下次运行观察。
- ⑤ 建议与另立单：表级快照（`force_table=True`）+ 行统计限界（A-1）；`TimeoutStartSec` 调整（A-2）；重试起步退避（A-3）——均需独立开发单，本单仅建议。

## 五、受理链

- 受理签字：`sign --who pm --step accept --round PM-1835` → 通过（manifest/首行/必答/结论行 L3 识别）。
- 本粗评：PASS（阻塞 0）→ 下一步派 R11 独立复核（DS-QA-394）。

*PM 粗评 · 2027-01-02 · PM-1835*
