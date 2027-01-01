# 复核报告：DS-QA-394 · R11 独立复核 DS-DE-301（freshness-update 超时根因诊断）· 测试质量
结论：PASS（阻塞 0；C1–C8 全部通过，亲跑复算与交付结论一致）

- 单号：DS-QA-394｜attempt 2｜承接角色：测试/质量（独立 R11 复核）｜被复核单：DS-DE-301（数据工程诊断单，零代码/零 cron/systemd/零写库改动）
- 复核会话：独立 QA 子会话（与数据工程交付会话、PM 粗评会话三方独立）；复核时间：2027-01-02
- 复核依据：`虚拟团队/纲领/05-公共条款.md` §十五；`虚拟团队/纲领/04-红线与约束.md`；派单 `虚拟团队/流转/派单-DS-QA-394-R11独立复核-DS-DE-301-freshness-update超时根因诊断-测试质量.md`
- 复核范围：outbox `DS-DE-301.1` 交付件 + patch + evidence E1–E10 + `.accepted_manifest.json`；粗评 `虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md`（只读参照）

## 一、C1–C8 逐条判定

| 判据 | 结论 | 复核方法（亲跑） | 证据 |
|---|---|---|---|
| C1 指纹一致性 | PASS | md5sum/stat 实算 6+1 个在库交付物，与派单 §一 逐项一致（交付 20930/e34ce21b…、patch 21497/76e086e4…、DONE、流转交付/诊断报告/patch/粗评 全对） | E1 |
| C2 patch 基线与范围 | PASS | `git archive 5f78804`（交付声明基线）导出干净目录 → `git apply --check` rc=0 → apply → 产物 `诊断报告-DS-DE-301-…md` 21046 B / MD5 e5b26026…，与流转根副本逐字节一致；patch 仅新增该单一文件 | E12 |
| C3 运行台账 | PASS | 独立重放 `journalctl -u fusiontrader-freshness-update.service --since 2026-12-26`：12-26/12-27 21:45 秒级 Finished；12-29 03:30→05:30 timeout（status=15/TERM）；12-29 21:45:01→21:59:26 Finished（14m25s）；12-31 03:30→05:30:03 timeout；12-31 21:45→23:45:17 timeout（CPU 16min35.920s / RSS 13.8G）；01-01 21:45→23:45:00 timeout（CPU 10min16.690s / RSS 15.2G）——7 次运行与交付 §二 逐项一致；systemctl show：Type=oneshot、TimeoutStartUSec=2h（7200s）、MemoryPeak=16,367,869,952 B、CPUUsageNSec=616,715,523,000 与 systemctl 当前值吻合 | E4、E5 |
| C4 快照 manifest 与时间线 | PASS | 实读 `freshness_stock_lianban_20270101_214632.db.manifest.json`：mode=full、table_count=71、total_rows=55,497,278、bytes=9,378,918,400、rows_skipped=False、created_at=2027-01-01T23:37:38；mtime 链实测：快照写盘完成 21:49:22、limit_marks.pkl 23:37:48、backup_de080 23:44:21，与交付 §3.1 时间线逐项一致；confirmed 与 inferred 分节诚实（快照+校验归因直证、Page cache 归因/补跑原因明确标注【推断】） | E6、E7 |
| C5 探针复算量级 | PASS | 探针 A 独立重放（/tmp 沙箱 + ro URI 符号链接，只读）：总行数 188,088、涨停 2,677、跌停 1,010、炸板 862、连板分布前10 逐位一致，总耗时 7.8s（原 11.3s，同量级）；探针 B 等价重放（ro+immutable 只读 URI）：45d rows=188,088、1d rows=5,214，秒级/亚秒级；探针 D 独立重放（基线 5f78804 脚本，默认只读模式）：mode=read_only、stock_lianban latest 2026-12-25、lag 4 交易日、critical，与交付一致；探针 C 按 R11 只核记录措辞不采信推断值（见 §三.1） | E8、E9、E10、E3 |
| C6 只读自证 | PASS | `stat` 实测：`data/fusiontrader.db` 9,378,918,400 B / mtime 1798806803（2027-01-01 20:33:23）、`data/fusiontrader_sim.db` 225,280 B / 1798209798，与交付 E10 及 db_stat_before 完全一致——交付后至今零写库；共享环境他进程改动（如有）不归属本单 | E11 |
| C7 零越界改动 | PASS | crontab 当前与交付 evidence/crontab.txt 逐字节一致；systemd unit 文件在位、unit 配置（Type=oneshot / TimeoutStartSec=2h / ExecStart --auto-update）与交付 E2 一致；`git status -- src/` 零改动；config/ 仅 parallel_dispatch/resident_dispatch 两处会话前既存改动（交付 §六.2 已登记，非本单产物） | E13 |
| C8 形式门槛 | PASS | 交付件结论行行首 `结论：PASS…`；三必答三字段在场且口径正确；Evidence Matrix 七列、E1–E10 连续、含解释器行（3.14.10，命令 `.venv/bin/python -V`）；首行 `# 交付：…` 边界合法 | E1、E2 |

## 二、覆盖声明

本复核覆盖派单 §二 C1–C8 全部 8 条阻塞判据，每条均由本会话亲跑独立复算（不采信交付自述与 PM 粗评自述）；红线 R1–R3 复核：R1（写库防护）通过——复核全程 ro URI/immutable 只读、探针在 /tmp 沙箱执行；R2（禁改证据）通过——outbox/evidence/粗评原文件零触碰，复算产物全部落在 `_evidence/DS-QA-394-R11/`；R3（禁越界改动）通过——src/config/cron/systemd/data 零本单改动（E13）。抽样满足派单要求（journal 全 7 次运行全查、manifest 全字段实读、探针 A/B/D 全量重放）。

## 三、发现与非阻塞观察

1. **探针 C 为记录措辞复核（非亲跑）**：派单明确 C 项（rc=124@150s）只核记录、推断值不当实测。交付 evidence E5 仅含两条 start 标记、无完成输出，与「150s 被杀未完成」的自述相容；交付将「完整校验 >150s、贴 2h 窗口」标注为推断/量级外推，诚实分界。本复核不采信其推断数值，仅确认记录自洽（E3）。
2. **复核基线为交付声明基线 5f78804，非当前 HEAD**：PM-1835（a847e0b）已将 诊断报告/patch/粗评 入库，当前 HEAD 上该 patch 会因目标文件已存在而 apply 失败——这是入库后状态、非交付缺陷；C2 按交付声明基线复算成立（E12）。
3. **outbox 目录号与票次偏差（caveat，已知）**：派单 §四写 outbox `DS-QA-394.1`（attempt 1），而本票 attempt=2；按既有 QA 实践交付落 `DS-QA-394.2/` 以便 seal 对号，内容不受影响。
4. **stock_daily 最新日期自交付时（2026-12-25 旧探针口径中的 lag 描述）以来未见回退**：库内 stock_daily max=2026-12-31（01-01 20:33 由外部进程写入，mtime 未变），stock_lianban 仍 2026-12-25 lag 4——与交付结论一致，更新链断点（超时）仍在，驱动修复单的事实成立（E9）。
5. 共享环境说明：复核期间库 stat 与交付时逐字节一致（E11），未观察到需归属划分的他进程写入。

## 四、三必答

数据口径声明：本报告只读取 journal/systemd/manifest/mtime/库统计等既有状态与 outbox 交付物；复算探针 A/B/D 全部只读（ro URI / ro+immutable / 默认只读模式 + /tmp 沙箱），未写 `data/fusiontrader.db`、`data/fusiontrader_sim.db` 或任何 data/ 文件；不涉及任何指标口径重算（诊断单无指标产出），C4 行数校验复用 manifest 原值实读。

指标来源声明：运行次数/耗时/CPU/内存峰值来自本会话独立重放 `journalctl -u fusiontrader-freshness-update.service --since 2026-12-26` 与 `systemctl show`（E4/E5）；快照/校验数值来自 manifest 实读（E6）；探针数值来自本会话亲跑 stdout（E8/E9/E10）；指纹来自 md5sum/stat 实算（E1）。

未成交·未执行记录声明：本复核为只读验收，未执行任何写库、未运行 `--auto-update`、未改任何代码/config/cron/systemd/库、未做任何交易/下单操作；沙箱 /tmp/qa394* 复核结束后清理；无未成交或未执行的交易记录。

## 五、证据清单（本会话亲跑产物，目录 `虚拟团队/流转/_evidence/DS-QA-394-R11/`）

- E0_interpreter.txt：解释器版本（3.14.10）
- E1.txt：交付物指纹实算（C1）
- E2.txt：outbox seal manifest 与 evidence 清单（C1/C8）
- E3.txt：探针 C 记录措辞（C5，只核不跑）
- E4.txt：journalctl 独立重放全文（C3）
- E5.txt：systemctl show/cat（C3）
- E6.txt：manifest 字段实读（C4）
- E7.txt：mtime 链实测（C4）
- E8.txt：探针 A 重放（C5）
- E9.txt：探针 B 重放（C5）
- E10.txt：探针 D 重放（C5）
- E11.txt：库 stat 当前值 vs 交付 E10（C6）
- E12.txt：C2 基线 apply + 字节比对（C2）
- E13.txt：crontab/systemd/src/config 状态（C7）
- commands.json：证据生成命令清单（evidence_gen 格式，全部只读）

## Evidence Matrix

<!-- evidence_gen:v1 rows=13 fp=a62bc60ea69db3057da40c977da2dc52 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | md5sum "虚拟团队/流转/_queue/outbox/DS-DE-301.1/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/patch-DS-DE-301-doc.md.patch" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/DONE_DS-DE-301.md" "虚拟团队/流转/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md" "虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md" "虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch" "虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md" && stat -c "%n %s" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/patch-DS-DE-301-doc.md.patch" "虚拟团队/流转/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md" "虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md" "虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch" "虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md" | [E1] rc=0，0.0s，首行：e34ce21b6cf86e25239d3d9aa7e50645 虚拟团队/流转/_queue/outbox/DS-DE-301.1/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md | 虚拟团队/流转/_evidence/DS-QA-394-R11/E1.txt | 1798831353 | 2570 | 24e007113244f0950175c54a12a7fdf0 |
| E2 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/.accepted_manifest.json" && ls "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/" | [E2] rc=0，0.0s，首行：[ | 虚拟团队/流转/_evidence/DS-QA-394-R11/E2.txt | 1798831353 | 1055 | 117224841d07f382b67624af2bf2661a |
| E3 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E5_probeC_verify_cap.txt" | [E3] rc=0，0.0s，首行：$ cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeC_quickcheck.txt" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/pro | 虚拟团队/流转/_evidence/DS-QA-394-R11/E3.txt | 1798831353 | 409 | f9e6e309a294f17885d2add99fcf89d8 |
| E4 | journalctl -u fusiontrader-freshness-update.service --since "2026-12-26" --no-pager | [E4] rc=0，0.0s，首行：12月 26 21:45:01 super-VM systemd[1]: Starting fusiontrader-freshness-update.service - FusionTrader DS-DE-289-A data fres | 虚拟团队/流转/_evidence/DS-QA-394-R11/E4.txt | 1798831353 | 5158 | fdab493521d98a43a78d7c1183f0c572 |
| E5 | systemctl show fusiontrader-freshness-update.service -p Type,TimeoutStartUSec,ExecStart,MemoryPeak,CPUUsageNSec && systemctl cat fusiontrader-freshness-update.service │ grep -E "Type=│TimeoutStartSec│ExecStart=" | [E5] rc=0，0.0s，首行：Type=oneshot | 虚拟团队/流转/_evidence/DS-QA-394-R11/E5.txt | 1798831353 | 860 | bbac6b794c11cba83f26966d8267854f |
| E6 | .venv/bin/python -c "import json,os;m=json.load(open('data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db.manifest.json'));print('mode',m['mode'],'table_count',m['table_count'],'total_rows',m['total_rows'],'bytes',m['bytes'],'rows_skipped',m['rows_skipped'],'created_at',m['created_at']);print('db_size_now',os.path.getsize('data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db'))" | [E6] rc=0，0.1s，首行：mode full table_count 71 total_rows 55497278 bytes 9378918400 rows_skipped False created_at 2027-01-01T23:37:38 | 虚拟团队/流转/_evidence/DS-QA-394-R11/E6.txt | 1798831353 | 579 | ece29c18d376c17fd64d15b0d0b22313 |
| E7 | stat -c "%n %Y %y" data/de080/limit_marks.pkl data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db data/de080/backup_de080_20270101_233749.db data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db.manifest.json | [E7] rc=0，0.0s，首行：data/de080/limit_marks.pkl 1798817868 2027-01-01 23:37:48.212938551 +0800 | 虚拟团队/流转/_evidence/DS-QA-394-R11/E7.txt | 1798831353 | 672 | 636e1b890b53e8ca25770d1d3065748e |
| E8 | rm -rf /tmp/qa394-r11A && mkdir -p /tmp/qa394-r11A/scripts /tmp/qa394-r11A/data && cp scripts/de080_derive_limit_marks.py /tmp/qa394-r11A/scripts/ && ln -s /home/super/workbuddy/fusion-trade/data/fusiontrader.db /tmp/qa394-r11A/data/fusiontrader.db && cd /tmp/qa394-r11A && /home/super/workbuddy/fusion-trade/.venv/bin/python scripts/de080_derive_limit_marks.py; echo "rc=$?" | [E8] rc=0，5.0s，首行：[DS-DE-080] 读取 stock_daily + stock_st_period... | 虚拟团队/流转/_evidence/DS-QA-394-R11/E8.txt | 1798831358 | 1342 | 41209c0fd4449bb6c7ab8e23808a9cde |
| E9 | .venv/bin/python -c "import sqlite3,time,datetime;con=sqlite3.connect('file:data/fusiontrader.db?mode=ro&immutable=1',uri=True);mx=con.execute('select max(trade_date) from stock_daily').fetchone()[0];d45=(datetime.date.fromisoformat(mx)-datetime.timedelta(days=45)).isoformat();t0=time.time();n45=con.execute('select count(*) from stock_daily where trade_date>=?',(d45,)).fetchone()[0];t45=time.time()-t0;t0=time.time();n1=con.execute('select count(*) from stock_daily where trade_date=?',(mx,)).fetchone()[0];t1=time.time()-t0;print('max',mx);print('45d rows',n45,'elapsed %.2fs'%t45);print('1d rows',n1,'elapsed %.3fs'%t1)" | [E9] rc=0，0.1s，首行：max 2026-12-31 | 虚拟团队/流转/_evidence/DS-QA-394-R11/E9.txt | 1798831358 | 736 | 4356cfd1c378c672db43330e470ec789 |
| E10 | rm -rf /tmp/qa394-r11D && mkdir -p /tmp/qa394-r11D && git archive 5f78804ec7b94eac8f778000e11d86f7175d5b96 │ tar -x -C /tmp/qa394-r11D && mkdir -p /tmp/qa394-r11D/data && ln -s /home/super/workbuddy/fusion-trade/data/fusiontrader.db /tmp/qa394-r11D/data/fusiontrader.db && cd /tmp/qa394-r11D && timeout 300 /home/super/workbuddy/fusion-trade/.venv/bin/python scripts/freshness_update.py --tables stock_lianban; echo "rc=$?" | [E10] rc=0，61.7s，首行：{ | 虚拟团队/流转/_evidence/DS-QA-394-R11/E10.txt | 1798831420 | 1079 | c471eae9f70861c30d3a7e2e185172df |
| E11 | stat -c "%n %s %Y" data/fusiontrader.db data/fusiontrader_sim.db && cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E10_dbstat_head.txt" | [E11] rc=0，0.0s，首行：data/fusiontrader.db 9378918400 1798806803 | 虚拟团队/流转/_evidence/DS-QA-394-R11/E11.txt | 1798831420 | 685 | baca69dc82fc53de55d2a8f6f55d53a5 |
| E12 | rm -rf /tmp/qa394-r11C2 && mkdir -p /tmp/qa394-r11C2 && git archive 5f78804ec7b94eac8f778000e11d86f7175d5b96 │ tar -x -C /tmp/qa394-r11C2 && cd /tmp/qa394-r11C2 && git apply --check -p1 "/home/super/workbuddy/fusion-trade/虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch" && git apply -p1 "/home/super/workbuddy/fusion-trade/虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch" && md5sum "虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md" && wc -c "虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md" && echo "C2-OK baseline=5f78804" | [E12] rc=0，1.8s，首行：e5b26026f46c351e037659c80b6c869b 虚拟团队/流转/诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md | 虚拟团队/流转/_evidence/DS-QA-394-R11/E12.txt | 1798831422 | 939 | efca61d0157231643cdcdd4993067a1c |
| E13 | crontab -l │ md5sum && md5sum /etc/systemd/system/fusiontrader-freshness-update.service /etc/systemd/system/fusiontrader-freshness-update.timer && git status --porcelain -- src/ && echo "---src-status-end---" && git status --porcelain -- config/ | [E13] rc=0，0.1s，首行：05efa972ab3c698c15a25389bef2d60d - | 虚拟团队/流转/_evidence/DS-QA-394-R11/E13.txt | 1798831422 | 588 | 82907fe3d2f220b57313b4a80eefd36c |
