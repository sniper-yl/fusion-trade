---
task_id: DS-DE-297
role: qa
stage: check
line: DS
index_row: 670
status: delivered
r11: applicable
report_md5: 0ef6a5b8cf2719e6746bc3c3ab9508a8
report_sha256: 4aacc341cd4548e1afe9d789817f0bed0c1ba4b6018e3234bce169757343491a
reviewer: tester
review_date: 2026-12-18
---

# DONE · R11 独立复核 DS-DE-297（QA-321）

> 执行方：测试/质量（QA） · 复核单号：DS-QA-321 · 被复核单：DS-DE-297（索引 #670）
> 复核报告：`虚拟团队/流转/复核报告-DS-QA-321-独立复核-DS-DE-297-测试质量.md`

## 结论：PASS

A1–A4 亲证通过；B1–B3 反例独立复跑/构造均守住；写库前主快照 quick_check=ok、md5 与交付件一致；R1–R12 + R11.1 无触碰；C1–C8 符合。

## 核点摘要

| 项 | 判据 | 实测 | 判定 |
|---|---|---|---|
| A1 | 12-18 日线入库 | 只读 URI：`stock_daily` 12-18 rows=5216，MAX(trade_date)=2026-12-18；daily_result rows_inserted=5216/no_data_count=362/fp_diff.pass=true；filled=0 全行 | ✅ PASS |
| A2 | adj_factor 回补 | 12-18 adj 非空=5212、NULL=4（sh.601399/sh.603183/sh.688130/sz.002305，12-17 锚点均缺失）；dsde242 日志 4 条「留 NULL 登记」逐条一致、幂等同值跳过 0 | ✅ PASS |
| A3 | 成熟度 | `--check-maturity` rc=0：h20 reb=2026-11-20 target=2026-12-18 status=mature reason=null target_adj_non_null=5212；frontier max/adj=2026-12-18 | ✅ PASS |
| A4 | 锁死配置未动 | `--print-config-sha`=4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7（基线）；`--verify-manifest` rc=0；`data/sl-ar006`/`scripts/` git 零改动 | ✅ PASS |
| B1 | 反例：无新数据跳过 | 亲跑 `dsde155_main.py --daily` → status=skipped / reason=no_new_data | ✅ PASS |
| B2 | 反例：异常期拒写 | 独立探针：ref<=0 → WARNING 跳过、factor series 保持 1.0；assert_gbbq_covers 未覆盖 → SystemExit [R2 拒绝执行] | ✅ PASS |
| B3 | 反例：前沿截断 | cal 截到 2026-12-17 → h20 reb=2026-11-20 skipped `fwd_not_mature:target_beyond_data_frontier` | ✅ PASS |
| 快照 | 写库前快照 | 主快照 backup_20261218_180526.db：size 4,608,286,720 B、quick_check=ok、md5 28dae62419e15d5c0ebf0f21dffcd94b；rt 快照存在（19GB，quick_check 未在本窗口完成，如实登记） | ✅ PASS |
| 边界 | #409/样本外/零脚本改动 | 日志 #409 0 处、样本外 0 处；git status 无 scripts/config/data/sl-ar006 改动 | ✅ PASS |

## 如实登记（不阻塞）

1. E2 实时快照 `backup_rt_20261218_180750.db` 的 md5 未算、size/quick_check 未在本窗口实测（19GB）。
2. 观察项 O1：交付件 E 矩阵 E10–E12 `size` 列记 468/477/319，实测 644/513/241（三行 md5 均与交付件一致）。

## 台账回合

QA-321（复核单 DS-QA-321，被复核单 DS-DE-297）
