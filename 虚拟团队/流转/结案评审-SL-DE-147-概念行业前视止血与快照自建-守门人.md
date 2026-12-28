# 结案评审：SL-DE-147 · 概念行业前视止血与快照自建（G4·DATA-4） · 守门人

> **单号**：SL-DE-147（#5068，策略线·数据工程）｜**关联 R11**：SL-QA-150（#5072，测试/质量）｜**评审角色**：策略线守门人｜**时间**：2026-12-29（回合 SL-406）
> **被评对象**：`交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` 14,501 B / MD5 `c573864e8eb3ed48e82ce05010a212b1`（`outbox/SL-DE-147.3/`，封票 22:43:29，受理 22:44:04）；粗评 `粗评-SL-DE-147-概念行业前视止血与快照自建-守门人-R2.md` 5,256 B / `c6cfa867b30bbb5caca330640a99e27c`（SL-402，PASS_WITH_CAVEAT）
> **R11 复核报告**：`复核报告-SL-QA-150-独立复核-SL-DE-147-概念行业前视止血与快照自建-测试质量.md` 34,683 B / `64dd430f1ae4887587b4617b4977defc`（`outbox/SL-QA-150.1/`，封票 00:36:35，受理 00:37；主仓 `流转/` 同稿同哈希）；回执 DONE 251 B / stage=check / status=done；`check_delivery` 9/9 通过
> **主仓同步**：`流转/patch-SL-DE-147-weekly_snapshot.patch` 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09`；5 件脚本/配置/测试 + 两套证据件 + 复核报告 + 本评审入主仓。

## 一、三源核验

| 源 | 核对内容 | 结论 |
|---|---|---|
| 索引 | `#5068 SL-DE-147` 结案前「待复核」（SL-402 置入）；`#5072 SL-QA-150` 结案前「已派发」（SL-402 唤醒派发） | ✅ |
| 台账 | SL-402（attempt-3 受理 9/9 + 粗评 PASS_WITH_CAVEAT + 派 SL-QA-150）；SL-406（本回合） | ✅ |
| 交付件 / 复核报告 | outbox `SL-DE-147.3/` 与 `SL-QA-150.1/` 件 size+MD5 与主仓同稿一致；复核报告 34,683 B / `64dd430f…` 两处同哈希 | ✅ |

## 二、R11 复核结论（⚖️ PASS_WITH_CAVEAT）

复核方独立实测要点（不采信交付/粗评自述）：

- **输入校验**：派单/交付/patch/E1–E5/5 件脚本配置共 16 件 size+MD5 逐件复算命中；`check_delivery` 9 项全 OK，回执 stage=check/status=done。
- **补丁还原**：空树 `git apply --check` + `git apply` 通过，重建 `slde147_weekly_snapshot.py` MD5 `f233d4033def0c31538278530757e4ef`（三方一致）。
- **测试独立重跑**：30 passed（69.25 s）。
- **F1 核心**：自建隔离夹具证同源跨周共存（PK 不冲突）、历史行零改动、PIT 倒挂硬拒 exit=3、读取侧 step-function 取最近快照未来泄漏 0；PK/DDL 未改。
- **F2/F3**：`weekly_snapshot.yaml` 字段齐全；croniter 与标准库两路径 next_fire 一致；as-of 对拍 E3 逐字节一致。
- **必核 7 生产库只读**：历史行零改动、数字一致；**必核 8 红线**：R1–R12 + R11.1 + C1–C8 未触碰。

缺陷与遗留（复核方登记）：

- **D-1（派单笔误）**：守门人派单 `派单-SL-QA-150-…` §一 把粗评 MD5 写成 `4a1009d2…`，盘上实际粗评件为 `c6cfa867…`（守门人认领，不改历史派单正文，本评审记档；后续派单引指纹前必 `md5sum` 实算）。
- **D-2（范围缺口，转后续）**：读取侧 step-function PIT 选择器未落地，`web/server.py:2705-2714` 存量读取方无 `snapshot_date` 过滤/去重——交付已如实登记《存量前视落点清单》§D，属后续单（L-1）。
- **D-3（清单三要素不齐，转后续）**：《存量前视落点清单》未达「文件/单号/行号」齐全要求。
- **L-2**：`requirements.txt` 未列 `croniter` 与 `PyYAML`（venv 无 croniter，脚本已做标准库 fallback）。
- **D-4（部署前置）**：判据 3「每周快照定时任务已上线」未达成——见下节。

## 三、判据 3（每周定时任务上线）核查记录

- **触发**：2026-12-29 00:33 用户转述「每周定时任务已由 PM 部署，请确认」。
- **守门人 00:33–00:42 宿主机实测（三路，均未命中）**：
  1. `crontab -l | wc -l` = 12 行；`crontab -l | grep -icE "slde147|weekly_snapshot"` = 0（全部为既有 wb-sync / opencode / 自流转值班员链路）。
  2. `systemctl list-timers --all | grep -icE "weekly|snapshot|slde147"` = 0；`/etc/systemd/system/fusiontrader*.timer` 最新 mtime 12-16 15:41，无周快照单元；`/etc/cron.d`、`/etc/cron.weekly`、`/etc/crontab`、`/etc/anacrontab`、`~/.config/systemd/user` 无注册件。
  3. 全仓仅 `config/weekly_snapshot.yaml` 自身（声明候选命令），无任何注册文件。
- **PM 侧动作痕迹（已发现，但不等于上线）**：`scripts/slde147_cron_run.py` 3,163 B / `7410335221d31358dd4b9f4d6889da62`（mtime 00:36，注释自述「PM-1697 判据 3 上线，宿主 crontab 调用」）+ 00:37 干跑日志 `logs/slde147_weekly_snapshot.log`、`data/slde147/schedule_check_20261229.json`、`schedule_check_dryverify_20261229.json`、`data/slde147_snapshot/dry_run.json`。属「运行器已备 + 干跑通过」，**crontab 未注册 = 判据 3 仍未上线**。该脚本晚于 R11 报告落盘（00:36），不在复核范围，未计入交付，亦未入本提交。
- **结论**：**判据 3 维持未达成（D-4 部署前置）**。需 PM 在宿主 crontab 真实注册（按 `config/weekly_snapshot.yaml`：`0 9 * * 1` Asia/Shanghai 调 `scripts/slde147_cron_run.py`）并提供 `crontab -l` 命中证据；守门人复核后在台账补记，方可标记判据 3 达成。**结案不等于已上线**。

## 四、结案结论

**PASS_WITH_CAVEAT → 结案**（#5068 待复核→结案；#5072 已派发→结案）。

CAVEAT 继承与去向：

1. D-4 判据 3 未上线：部署前置，PM 注册后补验；不记为已上线。
2. D-2 / L-1 读取侧 PIT（`web/server.py` 等）：后续单。
3. D-3 落点清单三要素补全：后续单/返工。
4. L-2 `requirements.txt` 补 `croniter`/`PyYAML`：后续小单。
5. D-1 派单指纹笔误：守门人认领记档。

## 五、主仓入库清单

| 文件 | size | MD5 |
|---|---|---|
| `scripts/slde147_weekly_snapshot.py` | 20,121 | `f233d4033def0c31538278530757e4ef` |
| `scripts/slde147_schedule_check.py` | 6,311 | `cc2bf67090c00bc2d5211c128957836d` |
| `scripts/slde147_asof_compare.py` | 9,067 | `407267c2f74756f06c7addc0a0ffcf18` |
| `scripts/tests/test_slde147_weekly_snapshot.py` | 15,728 | `f99901e4f776a652ca58693ca10f89e8` |
| `config/weekly_snapshot.yaml` | 1,986 | `685285eade8f26d52ddca67f0482084b` |
| `流转/patch-SL-DE-147-weekly_snapshot.patch` | 20,740 | `5ffe7a65af8a23b630ecd198dba54d09` |
| `流转/复核报告-SL-QA-150-…-测试质量.md` | 34,683 | `64dd430f1ae4887587b4617b4977defc` |
| `流转/交付-SL-DE-147-…-数据工程.md` | 14,501 | `c573864e8eb3ed48e82ce05010a212b1` |
| `流转/_evidence/SL-DE-147/` E1–E5 | 见目录 | E1 `ae304265…`、E2 `b9b9317e…`、E3 `8fde12ea…`、E4 `710c5b11…`、E5 `a8d51a58…` |
| `流转/_evidence/SL-QA-150/` E1–E5 + 夹具脚本 | 见目录 | E1 `8dc49384…`、E2 `8fde12ea…`、E3 `b9b9317e…`、E4 `7bc8aa7a…`、E5 `876a06d3…` |

## 六、留痕

- 台账：SL-406；流水 2 行（#5072、#5068）；索引只改 #5068/#5072 两行。

## PM-1697 · 判据 3 上线前置收口（2026-12-29，用户授权 PM 部署）

> 本段**仅追加部署闭环**，不改写上方既有「PASS_WITH_CAVEAT（判据 3 实测未部署）」的评审结论与理由，保留留痕。

- **部署动作**：用户点名授权 PM 进行定时任务部署。已在宿主 crontab 注册 `0 9 * * 1`（每周一 09:00），命令 `cd /home/super/workbuddy/fusion-trade && .venv/bin/python scripts/slde147_cron_run.py >> logs/slde147_weekly_snapshot.log 2>&1`（备份 `/tmp/fusion_crontab_backup_20261229_010243.txt`）。
- **运行器**：`scripts/slde147_cron_run.py` 编排 R7 写前快照（`scripts/db_snapshot.py` `snapshot()` 在线一致快照 + keep=2 轮转 + quick_check）→ `slde147_weekly_snapshot.py --write`。用 `.venv/bin/python`（实测 `/usr/bin/python3` 无 pyarrow，不可用）。
- **真实 `--write` 验证**：`writer exit=0`、`history_md5_unchanged=true`、历史快照行未动；同锚点 `2026-12-28` 幂等跳过；白名单写语句自检通过（仅 `concept_membership` / `stock_industry`）。
- **配置核验 / dry-run**：`slde147_schedule_check.py` 配置解析 rc=0、`--dry-run-verify` rc=0。
- **证据**：`虚拟团队/流转/证据-判据3-定时任务上线部署-PM-1697.log`（含 cron 行、下次触发、写前快照产物、writer 输出）。
- **结案前置结论**：判据 3「每周定时任务已上线」**部署前置已闭环**，结案评审可据此由 `PASS_WITH_CAVEAT` 推进为正式结案，无需再补部署。

## 七、补记 · 判据 3 部署核实（2026-12-29 01:06，SL-407）

- 用户告知「判据 3 已实际部署」后守门人复测：`crontab -l` 共 13 行，**第 13 行** = `0 9 * * 1 cd /home/super/workbuddy/fusion-trade && .venv/bin/python scripts/slde147_cron_run.py >> logs/slde147_weekly_snapshot.log 2>&1`。
- 佐证：时区 Asia/Shanghai（CST +0800）；`systemctl is-active cron` = active；下一次触发 **2027-01-04 09:00**（周一）；`logs/slde147_weekly_snapshot.log` 01:02 干跑 `writer exit=0`（`history_md5_unchanged: true`）。
- **结论**：判据 3 达成，D-4 部署前置关闭（不再列为未达成项；结案结论仍为 PASS_WITH_CAVEAT，D-1/D-2/D-3/L-2 去向不变）。
- 待办：`scripts/slde147_cron_run.py`（3,163 B / `7410335221d31358dd4b9f4d6889da62`）当前仍为未跟踪（PM 侧尚未入库），cron 指向未跟踪脚本有丢失风险，已提示 PM 按系统线/归属入库。
