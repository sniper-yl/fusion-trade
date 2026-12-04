#!/usr/bin/env python3
"""
DS-DE-263: P-07/P-11 风险日历数据层建表
创建 stock_unlock（解禁事件）+ stock_suspend（停牌事件）表
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = "data/fusiontrader.db"

def main():
    print(f"[{datetime.now().isoformat()}] 开始建表 DS-DE-263")
    
    # 只读连接先检查现状
    conn_ro = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    c_ro = conn_ro.cursor()
    
    for t in ['stock_unlock', 'stock_suspend']:
        c_ro.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{t}'")
        if c_ro.fetchone():
            print(f"⚠️ 表 {t} 已存在")
        else:
            print(f"✅ 表 {t} 不存在，将创建")
    conn_ro.close()
    
    # 读写连接创建表
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    try:
        # 1. stock_unlock - 解禁事件表
        # server.py 查询需要：trade_date, volume
        # 按数据字典规范：code/trade_date/event字段/source标记/level_tag
        c.execute("""
            CREATE TABLE IF NOT EXISTS stock_unlock (
                code          TEXT NOT NULL,           -- sh.600000 / sz.000001
                trade_date    TEXT NOT NULL,           -- 解禁日期 YYYY-MM-DD
                unlock_type   TEXT,                    -- 解禁类型：首发限售/定增限售/股权激励等
                volume        REAL,                    -- 解禁数量（股）
                unlock_ratio  REAL,                    -- 解禁比例（占总股本/流通股本）
                source_tag    TEXT NOT NULL,           -- 数据来源：tdx_local / em_restricted_release / sina_restricted_release
                level_tag     TEXT NOT NULL DEFAULT 'advice',  -- 层级标签
                validation    TEXT NOT NULL DEFAULT 'blocked_pending_resume',
                ingest_ts     TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (code, trade_date)
            )
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_unlock_date ON stock_unlock(trade_date)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_unlock_source ON stock_unlock(source_tag)")
        print("✅ stock_unlock 表创建完成（含索引）")
        
        # 2. stock_suspend - 停牌事件表
        # 用于候选池剔除（P-11）：停牌股剔出选股候选池
        c.execute("""
            CREATE TABLE IF NOT EXISTS stock_suspend (
                code          TEXT NOT NULL,           -- sh.600000 / sz.000001
                suspend_date  TEXT NOT NULL,           -- 停牌起始日期 YYYY-MM-DD
                resume_date   TEXT,                    -- 复牌日期 YYYY-MM-DD（NULL=尚未复牌）
                suspend_reason TEXT,                   -- 停牌原因：重大事项/股东大会/临时停牌/恢复上市等
                suspend_type  TEXT,                    -- 停牌类型：主动/被动/监管/重组等
                source_tag    TEXT NOT NULL,           -- 数据来源：tdx_local / em_suspend / sina_suspend
                level_tag     TEXT NOT NULL DEFAULT 'advice',
                validation    TEXT NOT NULL DEFAULT 'blocked_pending_resume',
                ingest_ts     TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (code, suspend_date)
            )
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_suspend_resume ON stock_suspend(resume_date)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_suspend_source ON stock_suspend(source_tag)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_suspend_date_range ON stock_suspend(suspend_date, resume_date)")
        print("✅ stock_suspend 表创建完成（含索引）")
        
        conn.commit()
        
        # 验证建表结果
        c.execute("PRAGMA table_info(stock_unlock)")
        print("\n=== stock_unlock schema ===")
        for row in c.fetchall():
            print(f"  {row}")
        c.execute("PRAGMA index_list(stock_unlock)")
        for row in c.fetchall():
            print(f"  INDEX: {row}")
            
        c.execute("PRAGMA table_info(stock_suspend)")
        print("\n=== stock_suspend schema ===")
        for row in c.fetchall():
            print(f"  {row}")
        c.execute("PRAGMA index_list(stock_suspend)")
        for row in c.fetchall():
            print(f"  INDEX: {row}")
            
        # 前后 md5 对照
        import hashlib
        md5_after = hashlib.md5(open(DB_PATH, 'rb').read()).hexdigest()
        print(f"\n主库 md5 (after): {md5_after}")
        
    except Exception as e:
        conn.rollback()
        print(f"❌ 建表失败: {e}")
        raise
    finally:
        conn.close()
    
    print(f"[{datetime.now().isoformat()}] 建表完成")

if __name__ == "__main__":
    main()