#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-118 台账追加 DE-142（05-台账.md 末尾追加，CRLF，字节保真）"""
from pathlib import Path
import hashlib

LEDGER = Path(r"D:\文档\WorkBuddy\FusionTrader\虚拟团队\05-台账.md")

ENTRY = """## 回合 DE-142 · DS-DE-118 DA-STR-21 财报公告日增量管道自动调度落地（数据工程，2026-11-21 20:2x）

> 承接 PM 派单 DS-DE-118（PM-342 §四第 2 步）。任务性质：把 AR-051 裁定调度口径工程化 + 实际挂载 Windows 任务计划程序 + 自验。台账取号 **DE-142**（数据工程段前最大 DE-141，自检 grep=0 未撞号）。基线：`scripts/slde105_scheduler_hardened.py` V3 扩展为新脚本 `scripts/dsde118_disclosure_scheduler.py`（不覆盖 V3，R7）。交付件：`流转/交付-DS-DE-118-...md`；证据 `data/dsde118/`；run/error 留痕沿用 `data/slde090r/`。

### 一、开工前置自检（§4.1 五项，写 `data/dsde118/precheck.json`）
1. **口径一致性** GREEN：确认按 C-1「CNINFO 覆盖 + conflicts 留痕」实现，do_upsert L371~379 真覆盖口径保持。
2. **零越权基线** GREEN：生产库 mode=ro 打开、写探测 blocked、mtime 2026-11-20 14:17:57 未变、src/ 最新 11-18 22:56 未改。
3. **标的清单** GREEN（带 mitigation）：主表在册 5222 只/241314 行；CNINFO hisAnnouncement 单次 30 条上限、无全市场一次拉取 → 采用「东财 stock_yysj_em 全市场打底 + CNINFO 逐只当期窗口覆盖」控制请求数。
4. **依赖可达** GREEN：CNINFO 直连 HTTP 200、akshare 1.18.97 可达、proxies=None 不依赖会话变量。
5. **调度回退** GREEN（带 note）：现有 FusionTrader 任务仅 DE065/DSDE116/DSDE119，无 DSDE118 重复；交易日校验采「周末硬跳过 + trade_calendar 缺行告警不误跳」（实测 11-21 周五在 trade_calendar 缺行，已在 precheck 记录）。
→ 五项全 GREEN，进入实现。

### 二、三关注点落实（PM-404 C-1/C-2/C-3）
- **C-1 覆盖+conflicts**：do_upsert 保持 V3 真覆盖口径（old_actual≠actual → UPDATE 以 CNINFO 为准 + append conflicts date_mismatch）。单测 `scripts/dsde118_test_c1.py` 构造同主键 主表 actual=10-31(东财) vs 新记录 08-15(CNINFO)：updated=1、actual→2026-08-15、source_tag→cninfo、change_count→2、conflicts 含该记录、仅目标表 —— 6/6 PASS（`data/dsde118/test_c1_result.json`）。
- **C-2 引用改标**：前视红线引用统一改标 `01-红线与约束.md` **L29**（原 L16~22 为 R1 造数条款，PM-404 C-2 瑕疵不影响结论）。脚本 docstring 与交付件均标 L29。
- **C-3 全标的+东财兜底**：① 扩展全标的循环（东财 stock_yysj_em 一次返回全市场 5222 只打底）；② 实接东财兜底（`fetch_eastmoney_all`）；③ CNINFO 命中即停（`fetch_cninfo_active` 当期活跃窗口、命中即返回）；④ 多窗口去重沿用 V3 `_PERIOD_WINDOWS`+`title_to_period`。来源优先级硬编码 CNINFO > eastmoney，build_records 中 CNINFO 覆盖东财对应主键。

### 三、调度挂载 + 独立进程实跑
- **交易日校验**：`is_trading_day()` 周末(weekday≥5)硬跳过 + trade_calendar 查询（缺行告警不误跳）。
- **独立进程实跑（--limit 5 --force）**：脱离 WorkBuddy 会话，东财 5222 行打底、CNINFO 覆盖命中 9 条、主库 UPSERT 更新 1 条、S1~S4 全过、指纹变化表仅目标表、run log `run_20261121_202116.json`、备份 `backup_dsde118_*.db`。全量 5222 只 CNINFO 逐只约 31min（2h 限额内），生产不带 --limit 跑全量。
- **注册**：`scripts/dsde118_schedule_config.py` 生成配置 + 实际 `Register-ScheduledTask`。任务名 `FusionTrader-DSDE118-DisclosureScheduler`，触发周一/三/五 16:00 盘后（DaysOfWeek=42）、脚本内交易日校验、IgnoreNew、2h 限额、StartWhenAvailable。State=Ready、NextRunTime=2026-11-23(周一)16:00。任务 XML 导出 `data/dsde118/task_export_*.xml`。回退：`Unregister-ScheduledTask -TaskName 'FusionTrader-DSDE118-DisclosureScheduler'`。

### 四、零越权边界
未改 `00-任务闭环索引.md` 主表状态行、未写任何 `复核报告-*.md`（R11）、未起子代理、未改 registry、未升 admission、未判 gate1（仍 0/23）、不触 OOS、未改 `data/slde090r/` 既有证据（R7，仅新增本单 run/备份）。目标表写入经 AR-051/派单授权，其余业务表零改动。本单完成 ≠ 注册启用完成，须经 PM 粗评 + 测试/质量 R11 独立复核「自动跑一次与人工跑一致」后方为 PM-342 §四第 4 步闭环。

**依据**：派单-DS-DE-118（PM-342 §四第2步）；裁定-DS-AR-051 §四 10 条；台账 PM-342/PM-403/PM-404（C-1/C-2/C-3）；`scripts/slde105_scheduler_hardened.py` V3（基线）；`scripts/slde089_schedule_config.py`（注册先例）；`01-红线与约束.md` L29 前视偏差硬约束、R1/R4/R5/R7/R11；precheck.json；test_c1_result.json；run_20261121_202116.json。
"""

def main():
    before = LEDGER.read_bytes()
    md5_before = hashlib.md5(before).hexdigest()
    if "## 回合 DE-142" in before.decode("utf-8", "ignore"):
        print("DE-142 已存在，跳过重复追加")
        return
    text = before.decode("utf-8")
    if not text.endswith("\n"):
        text += "\r\n"
    text += ENTRY
    out = text.replace("\n", "\r\n").encode("utf-8")
    LEDGER.write_bytes(out)
    md5_after = hashlib.md5(LEDGER.read_bytes()).hexdigest()
    print(f"追加完成 DE-142")
    print(f"  md5: {md5_before} -> {md5_after}")
    print(f"  size: {len(before)} -> {len(LEDGER.read_bytes())}")
    # 自证新号唯一
    cnt = LEDGER.read_text(encoding="utf-8").count("## 回合 DE-142")
    print(f"  '## 回合 DE-142' 出现次数={cnt}（应为 1）")

if __name__ == "__main__":
    main()
