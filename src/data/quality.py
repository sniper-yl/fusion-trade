"""数据质量校验。以真实率/校验通过率为准，非"完整率"。"""
from .storage import real_rate, log_quality, log_dirty


def check_real_rate(db_path=None, threshold=0.95):
    rate, total, filled = real_rate(db_path)
    ok = rate >= threshold
    if not ok:
        log_quality(None, None, "REAL_RATE_LOW", f"real_rate={rate:.4f} total={total} filled={filled}")
    return {"real_rate": rate, "total": total, "filled": filled, "ok": ok}


def check_required_reference(df, required_cols):
    """关键参考数据缺失时拒绝加载。"""
    missing = [c for c in required_cols if c not in df.columns or df[c].isna().all()]
    if missing:
        for c in missing:
            log_quality(None, None, "MISSING_REFERENCE", f"column {c} all null/absent")
        return False, missing
    return True, []


def record_dirty(code, field, issue, sample="", db_path=None):
    log_dirty(code, field, issue, sample, db_path if db_path else "data/fusiontrader.db")
