# -*- coding: utf-8 -*-
"""DS-DE-001 (B-1) + DS-DE-005 (C-3) · data_source_registry 覆盖起止刷新 + 实测登记

依据：派单 DS-DE-001/005；对账报告 B-1/C-3；DEV-003（声明值≠实测值）；DEV-008；
      AD-023（A 独立互验未得 → baostock 不得标 ok）；R1 禁造数。

范围边界（派单原文）：仅改 data_source_registry 的 cover_start/cover_end/quality_status/notes；
  禁止新增/删除行（→ akshare 补登独立行与本页边界冲突，升级 PM/架构裁决，本脚本不新增）；
  不碰其他表；所有新值均有「证据从哪拿」登记（notes 逐行写明实测/声明与出处）。

实测口径（2026-11-07 现场测得，脚本 scripts/db_fingerprint.py 与逐文件扫描）：
  - tdx_local：本地 D:/new_tdx/vipdoc/{sh,sz}/lday/*.day 全量扫描（11,979 文件）
      全局首交易日 1990-12-19、末交易日 2026-11-06 → 实测。
  - trade_calendar：库表 trade_calendar MIN/MAX(trade_date) = 2024-01-02 / 2026-11-04 → 实测。
  - stock_st_history：库表 MIN/MAX(trade_date) = 2024-11-04 / 2026-10-30 → 实测。
  - share_capital：库表 MIN/MAX(change_date) = 2009-12-28 / 2026-11-04 → 实测
      （原登记 20091227 差一天，格式统一为 YYYY-MM-DD）。
  - daily_market_cap：库表 MIN/MAX(trade_date) = 2024-11-04 / 2026-10-30 → 实测。
  - universe_snapshot：库表 MIN/MAX(rebalance_date) = 2024-11-29 / 2026-10-30（24 期）→ 实测
      （原登记 2024-11-04 非再平衡日，系窗口起点误登）。
  - stock_meta：当前快照（无历史区间概念），登记「快照口径」+ 库表可核字段。
  - baostock：Python ETL 不可直连（#77）+ meta_ipo 批「Baostock 不可达」实证（etl_state）
      → 覆盖起止 = 声明值，待实测（DEV-003）；quality_status 由 ok 改
      declared_unverified（未独立互备/不可现场实测，非「不合格」，AD-023）。

用法：python scripts/run_registry_refresh_dsde001.py --commit
默认 dry-run 打印将写入的 8 行，不落库。
"""
import csv
import sqlite3
import sys

DB = "data/fusiontrader.db"

# name -> (cover_start, cover_end, quality_status, notes)
UPDATES = {
    "tdx_local": (
        "1990-12-19", "2026-11-06", "ok",
        "通达信本地导出。覆盖起止=实测值：2026-11-07 全量扫描 D:/new_tdx/vipdoc/{sh,sz}/lday/*.day "
        "11,979 文件首末交易日（原登记 2024-11-04~2026-10-30 为入库窗口口径，非源覆盖）。"
        "DS-DE-001/005 刷新。"),
    "baostock": (
        None, None, "declared_unverified",
        "覆盖起止=声明值，待实测登记（DEV-003）：Python ETL 不可直连（#77），meta_ipo 批 "
        "「Baostock 不可达」实证在 etl_state；原登记 2024-11-04~2026-10-30 为 ETL 抓取窗口而非源覆盖。"
        "原 quality_status=ok 系 DEV-008 陈旧登记，改 declared_unverified（未独立互备/不可现场实测，"
        "非不合格，AD-023）。real_rate=1.0000 为历史批次值。DS-DE-001 状态更正。"),
    "trade_calendar": (
        "2024-01-02", "2026-11-04", "ok",
        "akshare tool_trade_date_hist_sina。覆盖起止=实测值：库表 trade_calendar "
        "MIN/MAX(trade_date)（686 行）。DS-DE-001/005 刷新。"),
    "stock_meta": (
        "1990-12-10", "2026-11-03", "ok",
        "Baostock query_stock_basic(ipo/out/status/name)+akshare stock_zh_a_st_em(ST当前快照); "
        "5562只Baostock有记录,1只(sh.688827)仅akshare。快照口径：起止=库表 ipo_date MIN/MAX 实测"
        "（当前快照无历史区间含义；ipo 字段来源 baostock，其可用性状态同 baostock 行 declared_unverified）。"
        "DS-DE-001/005 刷新。"),
    "stock_st_history": (
        "2024-11-04", "2026-10-30", "ok",
        "Baostock query_history_k_data_plus(isST) 按日。覆盖起止=实测值：库表 stock_st_history "
        "MIN/MAX(trade_date)（2,496,693 行）。入库历史源 baostock 状态见 baostock 行。DS-DE-001/005 刷新。"),
    "share_capital": (
        "2009-12-28", "2026-11-04", "ok",
        "akshare stock_share_change_cninfo (单位万股×1e4)。覆盖起止=实测值：库表 share_capital "
        "MIN/MAX(change_date)（原登记 20091227 差一天，格式统一 YYYY-MM-DD）。DS-DE-001/005 刷新。"),
    "daily_market_cap": (
        "2024-11-04", "2026-10-30", "ok",
        "circulating_shares × stock_daily.close(原始价)。派生表：起止=库表 daily_market_cap "
        "MIN/MAX(trade_date) 实测（随 stock_daily 窗口）。DS-DE-001/005 刷新。"),
    "universe_snapshot": (
        "2024-11-29", "2026-10-30", "ok",
        "rule_version=cs_mv_30e_200e_hs_v1。派生表：起止=库表 MIN/MAX(rebalance_date) 实测（24 期月频；"
        "原登记 2024-11-04 非再平衡日，系窗口起点误登）。DS-DE-001/005 刷新。"),
}


def main():
    commit = "--commit" in sys.argv
    con = sqlite3.connect(DB, timeout=60)
    cur = con.cursor()
    old = {r[0]: r for r in cur.execute(
        "SELECT name,cover_start,cover_end,quality_status FROM data_source_registry")}
    assert len(old) == 8, "registry 行数应为 8，实际 %d（禁止新增/删除行）" % len(old)
    print("== DS-DE-001/005 registry 刷新 (%s) ==" % ("COMMIT" if commit else "dry-run"))
    for name, (cs, ce, qs, notes) in sorted(UPDATES.items()):
        assert name in old, "未知行 %s" % name
        o = old[name]
        print("  %-18s %s~%s [%s]  ->  %s~%s [%s]" % (name, o[1], o[2], o[3], cs, ce, qs))
        if commit:
            cur.execute(
                "UPDATE data_source_registry SET cover_start=?, cover_end=?, "
                "quality_status=?, notes=? WHERE name=?",
                (cs, ce, qs, notes, name))
    if commit:
        con.commit()
        # 行数自检：仍为 8（未新增/删除）
        n = cur.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
        assert n == 8, "写库后行数=%d != 8" % n
        print("已提交，行数复核 = 8（无新增/删除）")
    else:
        print("dry-run 未写库；加 --commit 落库")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
