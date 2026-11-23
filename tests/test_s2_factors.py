import sys, os, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sqlite3
from src.factors.custom import register, unregister, CUSTOM_FACTOR_CAP
from src.factors.pipeline import run

def test_custom_cap():
    for i in range(CUSTOM_FACTOR_CAP):
        register(f"cf_{i}", "df['close']")
    try:
        register("cf_overflow", "df['close']")
        assert False, "should raise"
    except ValueError:
        pass
    for i in range(CUSTOM_FACTOR_CAP):
        unregister(f"cf_{i}")

def test_pipeline_persists(tmp_path):
    # P1-1: 用临时库副本, 不污染生产库 (全表零增长)
    db = str(tmp_path / "fusiontrader.db")
    import os
    src_db = os.environ.get("FT_TEST_DB", "data/fusiontrader.db")
    shutil.copyfile(src_db, db)
    run("sh.600000", db_path=db)
    c = sqlite3.connect(db)
    n = c.execute("SELECT COUNT(*) FROM factor_validation_results WHERE code='sh.600000'").fetchone()[0]
    assert n > 0
    ps = c.execute("SELECT total_count FROM factor_pool_scale ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert ps > 0
    c.close()
