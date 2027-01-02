"""SL-AR-044 read-only sample-feasibility probe (IS window 2024-11-01..2026-11-20)."""
import sqlite3

DB = "file:data/fusiontrader.db?mode=ro&immutable=1"
S, E = "2024-11-01", "2026-11-20"
c = sqlite3.connect(DB, uri=True)
c.execute("PRAGMA query_only=ON")


def q(label, sql, *args):
    try:
        rows = c.execute(sql, args).fetchall()
        print(f"[{label}] {rows}", flush=True)
    except Exception as e:
        print(f"[{label}] ERR {type(e).__name__}: {e}", flush=True)


print(f"IS={S}..{E} db={DB} query_only=ON", flush=True)
# 1. PIT calendar
q("pit_dates", "SELECT COUNT(*), MIN(rebalance_date), MAX(rebalance_date) FROM universe_snapshot_pit WHERE included=1")
q("pit_dates_2020plus", "SELECT COUNT(*) FROM universe_snapshot_pit WHERE included=1 AND rebalance_date>='2020-01-01'")
q("pit_dates_IS", "SELECT COUNT(*) FROM universe_snapshot_pit WHERE included=1 AND rebalance_date BETWEEN ? AND ?", S, E)
q("pit_cross_section_IS", "SELECT MIN(n_cross_section), AVG(n_cross_section), MAX(n_cross_section) FROM universe_snapshot_pit WHERE included=1 AND rebalance_date BETWEEN ? AND ?", S, E)
q("pit_tradable_IS", "SELECT COUNT(DISTINCT a.rebalance_date), AVG(a.n_cross_section) FROM universe_snapshot_pit a JOIN universe_tradable_pit b ON a.rebalance_date=b.rebalance_date AND a.code=b.code WHERE a.included=1 AND b.tradable=1 AND a.rebalance_date BETWEEN ? AND ?", S, E)

# 2. LHB seat history
q("lhb_seat_hist_IS", "SELECT COUNT(*), COUNT(DISTINCT code||'|'||trade_date), COUNT(DISTINCT code), MIN(trade_date), MAX(trade_date) FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ?", S, E)
q("lhb_seat_hist_type_IS", "SELECT seat_type, COUNT(*), COUNT(DISTINCT seat_uid), COUNT(DISTINCT code) FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ? GROUP BY seat_type", S, E)
q("lhb_seat_hist_reason_IS", "SELECT reason, COUNT(*) FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ? GROUP BY reason ORDER BY 2 DESC LIMIT 8", S, E)
q("lhb_seat_hist_dir_IS", "SELECT direction, COUNT(*), SUM(buy_amt), SUM(sell_amt) FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ? GROUP BY direction", S, E)
q("lhb_seat_hist_asof_next", "SELECT COUNT(*), SUM(CASE WHEN b.as_of=c.next_td THEN 1 ELSE 0 END) FROM stock_lhb_seat_history b JOIN (SELECT trade_date, LEAD(trade_date) OVER (ORDER BY trade_date) next_td FROM trade_calendar WHERE is_open=1) c ON b.trade_date=c.trade_date WHERE b.trade_date BETWEEN ? AND ?", S, E)
q("lhb_seat_hist_uid_notnull_IS", "SELECT COUNT(*), COUNT(DISTINCT seat_uid) FROM stock_lhb_seat_history WHERE trade_date BETWEEN ? AND ? AND seat_uid IS NOT NULL AND seat_uid<>'S0'", S, E)

# 3. LHB detail
q("lhb_detail_IS", "SELECT COUNT(*), COUNT(DISTINCT code||'|'||trade_date), COUNT(DISTINCT code), AVG(turnover_rate), AVG(net_buy_ratio) FROM stock_lhb_detail WHERE as_of BETWEEN ? AND ?", S, E)
q("lhb_detail_reason_IS", "SELECT reason, COUNT(*) FROM stock_lhb_detail WHERE as_of BETWEEN ? AND ? GROUP BY reason ORDER BY 2 DESC LIMIT 6", S, E)

# 4. Board / limit-up / zhaaban
q("board_history_IS", "SELECT COUNT(*), COUNT(DISTINCT code), MIN(trade_date), MAX(trade_date) FROM board_history WHERE trade_date BETWEEN ? AND ?", S, E)
q("board_history_lianban_IS", "SELECT lianban, COUNT(*) FROM board_history WHERE trade_date BETWEEN ? AND ? GROUP BY lianban ORDER BY lianban LIMIT 10", S, E)
q("board_calendar_IS", "SELECT COUNT(*), SUM(n_stocks), SUM(n_first_board), SUM(n_continuation), MAX(max_lianban) FROM board_calendar WHERE trade_date BETWEEN ? AND ?", S, E)
q("stock_limit_up_IS", "SELECT COUNT(*), COUNT(DISTINCT code||'|'||trade_date), COUNT(DISTINCT code) FROM stock_limit_up WHERE trade_date BETWEEN ? AND ?", S, E)
q("stock_zhaaban_IS", "SELECT COUNT(*), COUNT(DISTINCT code||'|'||trade_date), COUNT(DISTINCT code), MIN(pct_chg), MAX(pct_chg), AVG(1.0*pct_chg/limit_pct) FROM stock_zhaaban WHERE trade_date BETWEEN ? AND ?", S, E)
q("tradability_limit_IS", "SELECT COUNT(*), SUM(is_limit_up), SUM(is_limit_down), SUM(is_suspended) FROM stock_tradability WHERE trade_date BETWEEN ? AND ?", S, E)

# 5. Block trade
q("dzjy_IS", "SELECT COUNT(*), COUNT(DISTINCT code||'|'||trade_date), COUNT(DISTINCT code), SUM(CASE WHEN deal_amount>0 THEN 1 ELSE 0 END), AVG(premium_rate) FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ?", S, E)
q("dzjy_inst_IS", "SELECT COUNT(*), COUNT(DISTINCT code), SUM(CASE WHEN buyer_dept LIKE '%机构专用%' THEN 1 ELSE 0 END), SUM(CASE WHEN seller_dept LIKE '%机构专用%' THEN 1 ELSE 0 END) FROM stock_dzjy_detail WHERE trade_date BETWEEN ? AND ?", S, E)
q("dzjy_factor_IS", "SELECT COUNT(*), COUNT(DISTINCT code), AVG(factor_value), MIN(as_of), MAX(as_of) FROM stock_dzjy_factor WHERE as_of BETWEEN ? AND ?", S, E)

# 6. GDHQ
q("gdhq_IS", "SELECT COUNT(*), COUNT(DISTINCT code), SUM(CASE WHEN change_shares IS NOT NULL AND change_shares<>0 THEN 1 ELSE 0 END) FROM stock_gdhq_change WHERE filing_date BETWEEN ? AND ?", S, E)
q("gdhq_reason_IS", "SELECT change_reason, COUNT(*) FROM stock_gdhq_change WHERE filing_date BETWEEN ? AND ? GROUP BY change_reason ORDER BY 2 DESC LIMIT 8", S, E)

# 7. Announcements / events
q("yjyg_IS", "SELECT COUNT(*), COUNT(DISTINCT code), SUM(CASE WHEN change_pct IS NOT NULL THEN 1 ELSE 0 END) FROM stock_yjyg_report WHERE announce_date BETWEEN ? AND ?", S, E)
q("yjyg_type_IS", "SELECT forecast_type, COUNT(*) FROM stock_yjyg_report WHERE announce_date BETWEEN ? AND ? GROUP BY forecast_type ORDER BY 2 DESC LIMIT 8", S, E)
q("yjkb_IS", "SELECT COUNT(*), COUNT(DISTINCT code), SUM(CASE WHEN net_profit_yoy IS NOT NULL THEN 1 ELSE 0 END), SUM(CASE WHEN revenue_yoy IS NOT NULL THEN 1 ELSE 0 END) FROM stock_yjkb_report WHERE announce_date BETWEEN ? AND ?", S, E)
q("pead_IS", "SELECT COUNT(*), COUNT(DISTINCT code), SUM(CASE WHEN sue_value IS NOT NULL THEN 1 ELSE 0 END) FROM stock_pead_factor WHERE announce_date BETWEEN ? AND ?", S, E)
q("xdxr_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT event_type) FROM stock_xdxr_event WHERE ex_date BETWEEN ? AND ?", S, E)
q("unlock_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date) FROM stock_unlock WHERE trade_date BETWEEN ? AND ?", S, E)
q("st_period_IS", "SELECT COUNT(*), COUNT(DISTINCT code) FROM stock_st_period WHERE ann_date BETWEEN ? AND ?", S, E)

# 8. Fund flow / sector
q("l4_flow_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date), AVG(main_net_inflow_pct) FROM stock_l4_fund_flow_eastmoney WHERE trade_date BETWEEN ? AND ?", S, E)
q("l4_flow_pit_align", "SELECT COUNT(DISTINCT trade_date) FROM stock_l4_fund_flow_eastmoney WHERE trade_date IN (SELECT DISTINCT rebalance_date FROM universe_snapshot_pit)")
q("sector_heat_IS", "SELECT COUNT(*), COUNT(DISTINCT sector_code), COUNT(DISTINCT trade_date), MIN(heat_rank), MAX(heat_rank) FROM sector_heat_calendar WHERE trade_date BETWEEN ? AND ?", S, E)
q("sector_heat_pit_align", "SELECT COUNT(DISTINCT trade_date) FROM sector_heat_calendar WHERE trade_date IN (SELECT DISTINCT rebalance_date FROM universe_snapshot_pit)")
q("moneyflow_sector_IS", "SELECT COUNT(*), COUNT(DISTINCT sector_code), COUNT(DISTINCT trade_date), MIN(trade_date), MAX(trade_date) FROM moneyflow_sector WHERE trade_date BETWEEN ? AND ?", S, E)
q("concept_membership", "SELECT snapshot_date, COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT block_code) FROM concept_membership GROUP BY snapshot_date")
q("stock_industry", "SELECT snapshot_date, COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT sw_l1) FROM stock_industry GROUP BY snapshot_date")

# 9. Daily price/volume availability (bounded)
q("daily_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date), SUM(CASE WHEN open IS NOT NULL AND close IS NOT NULL AND volume>0 THEN 1 ELSE 0 END) FROM stock_daily WHERE trade_date BETWEEN ? AND ?", S, E)
q("mcap_IS", "SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT trade_date) FROM daily_market_cap WHERE trade_date BETWEEN ? AND ?", S, E)
c.close()
