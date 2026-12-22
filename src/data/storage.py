"""SQLite 存储层 (C2)。方案 B: 存原始价 + adj_factor，vendor 列。"""
import sqlite3
from pathlib import Path as _P

DB_PATH = _P("data/fusiontrader.db")


def get_conn(db_path=DB_PATH):
    db_path = _P(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(db_path=DB_PATH):
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS stock_daily (
        code TEXT NOT NULL,
        trade_date TEXT NOT NULL,
        open REAL,
        high REAL,
        low REAL,
        close REAL,
        volume REAL,
        amount REAL,
        vendor TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'post_close',
        filled INTEGER NOT NULL DEFAULT 0,
        filled_span INTEGER NOT NULL DEFAULT 0,
        adj_factor REAL,
        PRIMARY KEY (code, trade_date)
    );
    CREATE TABLE IF NOT EXISTS data_source_registry (
        name TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        cover_start TEXT,
        cover_end TEXT,
        frequency TEXT,
        quality_status TEXT,
        notes TEXT
    );
    CREATE TABLE IF NOT EXISTS quality_ledger (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        code TEXT,
        trade_date TEXT,
        issue_type TEXT NOT NULL,
        detail TEXT,
        resolved INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS dirty_data_ledger (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT,
        field TEXT,
        issue TEXT NOT NULL,
        sample TEXT,
        ts TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS factor_validation_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        code TEXT NOT NULL,
        factor TEXT NOT NULL,
        ic REAL,
        rankic REAL,
        icir REAL,
        t_value REAL,
        ic_win_rate REAL,
        monotonicity TEXT,
        ic_decay REAL,
        corr_ok INTEGER,
        passed INTEGER,
        gates TEXT,
        source TEXT NOT NULL DEFAULT 'post_close',
        is_latest INTEGER NOT NULL DEFAULT 1,
        evaluation_method TEXT,
        turnover_value REAL,
        net REAL,
        ic_recent REAL,
        ic_6m REAL,
        decay_note TEXT,
        n_samples INTEGER,
        cross_section_periods INTEGER,
        min_period_n INTEGER,
        -- DS-DEV-353 (O-1①): 以下 4 列与实库（生产库 30 列）对齐；旧库升级由 migrate_schema 幂等补列
        level_tag TEXT NOT NULL DEFAULT 'advice',  -- B1_ROLLING/B3_POINTINTIME/advice（DS-DE-118 档位标注）
        holding_period TEXT,                       -- 'h5'/'h20' 双口径（SL-DE-127）
        window_end TEXT,                           -- 信息闭合日 T_last_closed+H（DS-DEV-016 / AR-062）
        decision_date TEXT                         -- 滚动行决策日 D（DS-DEV-017 / AR-068）
    );
    CREATE TABLE IF NOT EXISTS custom_factor_registry (
        name TEXT PRIMARY KEY,
        expr TEXT NOT NULL,
        ts TEXT NOT NULL,
        -- DS-DEV-353 (O-1①): 与实库对齐；登记时绑定持有期口径（SL-DEV-036 / SL-DE-127）
        holding_period TEXT
    );
    CREATE TABLE IF NOT EXISTS factor_pool_scale (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        builtin_count INTEGER,
        custom_count INTEGER,
        total_count INTEGER,
        caveat TEXT
    );
    CREATE TABLE IF NOT EXISTS selection_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        batch TEXT NOT NULL,
        code TEXT NOT NULL,
        rank INTEGER,
        score REAL,
        factor_contributions TEXT,
        factor_library_status TEXT,
        source TEXT NOT NULL DEFAULT 'post_close'
    );
    CREATE TABLE IF NOT EXISTS signals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        code TEXT NOT NULL,
        signal_type TEXT NOT NULL,
        confidence REAL,
        trigger_factor TEXT,
        position_suggestion REAL,
        source TEXT NOT NULL DEFAULT 'post_close',
        -- DS-DE-287：信号结果回填列（仅扩列，不改既有 8 列；前复权口径 R5 同基准）
        outcome TEXT,                -- 命中/未命中/未定（前向收益 vs ±3% 口径，原型 SG2）；数据不足 NULL
        fwd_ret_5d REAL,            -- 5 日前向收益（前复权；NULL=数据不足，R1 不造数）
        fwd_ret_10d REAL,           -- 10 日前向收益（前复权）
        signal_price REAL,          -- 信号日收盘前复权价
        cur_price REAL,             -- 回填基准日现价（前复权）
        batch TEXT,                 -- 批次（LGB-T5；库内无批次表，留 NULL 如实，不硬凑）
        data_date TEXT              -- 回填基准日
    );
    CREATE TABLE IF NOT EXISTS backtest_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        strategy TEXT NOT NULL,
        params TEXT,
        codes TEXT NOT NULL,
        start_date TEXT,
        end_date TEXT,
        slippage REAL NOT NULL,
        commission REAL NOT NULL,
        slippage_source TEXT NOT NULL,
        initial_capital REAL NOT NULL,
        final_equity REAL,
        total_return REAL,
        annual_return REAL,
        max_drawdown REAL,
        sharpe REAL,
        n_trades INTEGER,
        win_rate REAL,
        n_unfilled INTEGER,
        run_seconds REAL,
        source TEXT NOT NULL DEFAULT 'post_close'
    );
    CREATE TABLE IF NOT EXISTS backtest_trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL,
        code TEXT NOT NULL,
        direction TEXT NOT NULL,
        signal_date TEXT,
        entry_date TEXT,
        exit_date TEXT,
        entry_price REAL,
        exit_price REAL,
        shares REAL,
        cost REAL,
        pnl REAL,
        return REAL,
        mae REAL,
        mfe REAL,
        holding_days INTEGER,
        exit_reason TEXT
    );
    CREATE TABLE IF NOT EXISTS backtest_unfilled (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL,
        code TEXT NOT NULL,
        signal_date TEXT,
        exec_date TEXT,
        signal_type TEXT,
        reason TEXT
    );
    CREATE TABLE IF NOT EXISTS trade_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        code TEXT NOT NULL,
        direction TEXT,
        signal_date TEXT,
        entry_date TEXT,
        exit_date TEXT,
        entry_price REAL,
        exit_price REAL,
        quantity INTEGER,
        position_value REAL,
        mae REAL,
        mfe REAL,
        cost REAL,
        planned_price REAL,
        actual_price REAL,
        stop_loss REAL,
        target_price REAL,
        setup_tag TEXT,
        r_result REAL,
        execution_status TEXT,
        decision_basis TEXT,
        source TEXT NOT NULL DEFAULT 'simulated',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS trade_abandoned (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        code TEXT NOT NULL,
        signal_date TEXT,
        signal_type TEXT,
        confidence REAL,
        trigger_factor TEXT,
        reason_abandoned TEXT,
        opportunity_cost REAL,
        subsequent_return_5d REAL,
        subsequent_return_10d REAL,
        source TEXT NOT NULL DEFAULT 'post_close',
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS position_snapshot (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER,
        code TEXT NOT NULL,
        quantity INTEGER,
        cost_price REAL,
        close_price REAL,
        unrealized_pnl REAL,
        snapshot_date TEXT,
        source TEXT NOT NULL DEFAULT 'simulated'
    );
    -- DS-DEV-001 (C-1 / C6): 策略迭代轮数计数器表，仅结构，不写入任何试验/因子数据。
    -- 字段：策略名 / 因子关联 / 迭代轮数 / 时间戳 / 备注。
    -- 设计基线收敛对账 C-1 欠账闭合：阶段 2 硬项「迭代轮数 ≤ 5」计数器；
    -- 重新预注册成功后归零。本表不构成 gate1 准入凭证。
    CREATE TABLE IF NOT EXISTS strategy_iteration_count (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        strategy TEXT NOT NULL,
        factor_name TEXT,
        iteration INTEGER NOT NULL DEFAULT 0,
        ts TEXT NOT NULL,
        note TEXT
    );
    """)
    conn.commit()
    conn.close()
    migrate_schema(db_path)
    try:
        from .universe_store import ensure_universe_tables
        ensure_universe_tables(db_path)
    except Exception:
        pass


def migrate_schema(db_path=DB_PATH):
    """增量迁移：为既有库补新列/改约束 (幂等)."""
    conn = get_conn(db_path)
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()]
    add = {
        "is_latest": "INTEGER NOT NULL DEFAULT 1",
        "evaluation_method": "TEXT",
        "turnover_value": "REAL",
        "net": "REAL",
        "ic_recent": "REAL",
        "ic_6m": "REAL",
        "decay_note": "TEXT",
        "n_samples": "INTEGER",
        "cross_section_periods": "INTEGER",
        "min_period_n": "INTEGER",
        # DS-DEV-353 (O-1① / A2): 4 列与实库对齐（旧库 ALTER 补列；实库已存在则跳过，幂等）
        "level_tag": "TEXT NOT NULL DEFAULT 'advice'",
        "holding_period": "TEXT",
        "window_end": "TEXT",
        "decision_date": "TEXT",
    }
    for name, ddl in add.items():
        if name not in cols:
            cur.execute(f"ALTER TABLE factor_validation_results ADD COLUMN {name} {ddl}")
    # G#2: passed 改可空 (NOT NULL -> NULL 允许)。SQLite 不能改约束，需重建。
    info = cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()
    passed_notnull = any(r[1] == "passed" and r[3] == 1 for r in info)
    if passed_notnull:
        cur.execute("""
        CREATE TABLE factor_validation_results_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            code TEXT NOT NULL,
            factor TEXT NOT NULL,
            ic REAL, rankic REAL, icir REAL, t_value REAL, ic_win_rate REAL,
            monotonicity TEXT, ic_decay REAL, corr_ok INTEGER,
            passed INTEGER,
            gates TEXT, source TEXT NOT NULL DEFAULT 'post_close',
            is_latest INTEGER NOT NULL DEFAULT 1,
            evaluation_method TEXT, turnover_value REAL, net REAL,
            ic_recent REAL, ic_6m REAL, decay_note TEXT, n_samples INTEGER,
            cross_section_periods INTEGER, min_period_n INTEGER,
            level_tag TEXT NOT NULL DEFAULT 'advice', holding_period TEXT,
            window_end TEXT, decision_date TEXT
        )""")
        cur.execute("""
        INSERT INTO factor_validation_results_new
            (id,ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
             corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
             ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n,
             level_tag,holding_period,window_end,decision_date)
        SELECT id,ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
             corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
             ic_recent,ic_6m,decay_note,NULL,NULL,NULL,
             level_tag,holding_period,window_end,decision_date
        FROM factor_validation_results""")
        cur.execute("DROP TABLE factor_validation_results")
        cur.execute("ALTER TABLE factor_validation_results_new RENAME TO factor_validation_results")
    # DS-DEV-353 (O-1① / A2): custom_factor_registry 补 holding_period 列（幂等）
    rcols = [r[1] for r in cur.execute("PRAGMA table_info(custom_factor_registry)").fetchall()]
    if "holding_period" not in rcols:
        cur.execute("ALTER TABLE custom_factor_registry ADD COLUMN holding_period TEXT")
    # P0-2: factor_pool_scale 加 caveat 列
    pcols = [r[1] for r in cur.execute("PRAGMA table_info(factor_pool_scale)").fetchall()]
    if "caveat" not in pcols:
        cur.execute("ALTER TABLE factor_pool_scale ADD COLUMN caveat TEXT")
    # S5 退修 C5: trade_log 补 方向/止损/目标/setup标签/R结果 (幂等)
    tcols = [r[1] for r in cur.execute("PRAGMA table_info(trade_log)").fetchall()]
    for name, ddl in {
        "direction": "TEXT",
        "stop_loss": "REAL",
        "target_price": "REAL",
        "setup_tag": "TEXT",
        "r_result": "REAL",
    }.items():
        if name not in tcols:
            cur.execute(f"ALTER TABLE trade_log ADD COLUMN {name} {ddl}")
    # DS-DEV-002 (C-2 / D-7): trade_log 违规盈利标记列 (幂等)。
    # 依据数据字典 §一 violation_flag 契约（已裁定 D-7）：违规却盈利的笔数标记，
    # 危险信号不作经验保留。列可空、默认 NULL；禁止为历史 18 笔补值（R1 禁造数/回溯改历史）。
    # 开发不得自行判定「违规」口径（须架构裁定）——本步仅加列，不写入任何值。
    if "violation_flag" not in tcols:
        cur.execute("ALTER TABLE trade_log ADD COLUMN violation_flag INTEGER")
    # S5 退修 P2-2/P0-1: trade_abandoned 补 run_id / opportunity_cost (幂等)
    acols = [r[1] for r in cur.execute("PRAGMA table_info(trade_abandoned)").fetchall()]
    for name, ddl in {
        "run_id": "INTEGER",
        "opportunity_cost": "REAL",
    }.items():
        if name not in acols:
            cur.execute(f"ALTER TABLE trade_abandoned ADD COLUMN {name} {ddl}")
    # DS-DE-287: signals 扩列（信号结果回填；仅扩列不动既有 8 列，幂等）
    scols = [r[1] for r in cur.execute("PRAGMA table_info(signals)").fetchall()]
    for name, ddl in {
        "outcome": "TEXT",
        "fwd_ret_5d": "REAL",
        "fwd_ret_10d": "REAL",
        "signal_price": "REAL",
        "cur_price": "REAL",
        "batch": "TEXT",
        "data_date": "TEXT",
    }.items():
        if name not in scols:
            cur.execute(f"ALTER TABLE signals ADD COLUMN {name} {ddl}")
    conn.commit()
    conn.close()


def upsert_daily(rows, db_path=DB_PATH):
    conn = get_conn(db_path)
    cur = conn.cursor()
    for r in rows:
        code, trade_date = r[0], r[1]
        vendor = r[8]
        existing = cur.execute(
            "SELECT vendor FROM stock_daily WHERE code=? AND trade_date=?", (code, trade_date)
        ).fetchone()
        if existing and existing["vendor"] != vendor:
            from .quality import record_dirty
            record_dirty(code, "vendor", "VENDOR_CHANGE_REJECTED",
                        f"existing={existing['vendor']} new={vendor} date={trade_date}", db_path)
            raise ValueError(f"vendor change rejected for {code} {trade_date}: {existing['vendor']} -> {vendor}")
        cur.execute(
            """INSERT INTO stock_daily (code,trade_date,open,high,low,close,volume,amount,vendor,source,filled,filled_span,adj_factor)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(code,trade_date) DO UPDATE SET
                 open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
                 volume=excluded.volume, amount=excluded.amount, source=excluded.source,
                 filled=excluded.filled, filled_span=excluded.filled_span, adj_factor=excluded.adj_factor""",
            r,
        )
    conn.commit()
    conn.close()


def register_source(name, kind, cover_start, cover_end, frequency, quality_status, notes="", db_path=DB_PATH):
    conn = get_conn(db_path)
    conn.execute(
        """INSERT INTO data_source_registry (name,kind,cover_start,cover_end,frequency,quality_status,notes)
           VALUES (?,?,?,?,?,?,?)
           ON CONFLICT(name) DO UPDATE SET kind=excluded.kind, cover_start=excluded.cover_start,
             cover_end=excluded.cover_end, frequency=excluded.frequency, quality_status=excluded.quality_status, notes=excluded.notes""",
        (name, kind, cover_start, cover_end, frequency, quality_status, notes),
    )
    conn.commit()
    conn.close()


def log_quality(code, trade_date, issue_type, detail, db_path=DB_PATH):
    import datetime
    conn = get_conn(db_path)
    conn.execute(
        "INSERT INTO quality_ledger (ts,code,trade_date,issue_type,detail) VALUES (?,?,?,?,?)",
        (datetime.datetime.now().isoformat(), code, trade_date, issue_type, detail),
    )
    conn.commit()
    conn.close()


def log_dirty(code, field, issue, sample="", db_path=DB_PATH):
    import datetime
    conn = get_conn(db_path)
    conn.execute(
        "INSERT INTO dirty_data_ledger (code,field,issue,sample,ts) VALUES (?,?,?,?,?)",
        (code, field, issue, sample, datetime.datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()


def count_rows(db_path=DB_PATH):
    conn = get_conn(db_path)
    n = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    conn.close()
    return n


def real_rate(db_path=DB_PATH):
    conn = get_conn(db_path)
    total = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    filled = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE filled=1").fetchone()[0]
    conn.close()
    if total == 0:
        return 0.0, 0, 0
    return (total - filled) / total, total, filled


def latest_adj_factor(code: str, db_path=DB_PATH):
    """返回该 code 在最新交易日（trade_date 最大且 adj_factor 非 NULL）的复权因子。"""
    conn = get_conn(db_path)
    row = conn.execute(
        "SELECT adj_factor FROM stock_daily "
        "WHERE code=? AND adj_factor IS NOT NULL "
        "AND trade_date=(SELECT MAX(trade_date) FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL) "
        "LIMIT 1",
        (code, code),
    ).fetchone()
    conn.close()
    return row[0] if row else None

