"""缺失值处理纪律 (R1)。方案 B: 存原始价，清洗层不做复权。"""
import pandas as pd
from pathlib import Path as _P

OHLCV_FIELDS = ["open", "high", "low", "close", "volume", "amount"]
FINANCIAL_FIELDS = ["pe", "pb", "roe", "eps", "revenue", "net_profit", "total_shares", "float_shares"]
MAX_FILL_SPAN = 5


def is_trading_day(d):
    return d.weekday() < 5


def eligible_for_fill(df, code_col, date_col, suspended_set):
    mask = pd.Series(False, index=df.index)
    for i in df.index:
        d = pd.to_datetime(df.loc[i, date_col]).date()
        code = df.loc[i, code_col]
        if (code, d) in suspended_set:
            mask.loc[i] = True
        elif not is_trading_day(d):
            mask.loc[i] = True
    return mask


def forward_fill_ohlcv(df, code_col="code", date_col="trade_date", suspended_set=None, db_path=None):
    if suspended_set is None:
        suspended_set = set()
    df = df.copy().sort_values([code_col, date_col]).reset_index(drop=True)
    df["filled"] = 0
    df["filled_span"] = 0
    orig = {f: df[f].copy() if f in df.columns else None for f in OHLCV_FIELDS}

    out_parts = []
    for code in df[code_col].unique():
        g = df[df[code_col] == code].copy().reset_index(drop=True)
        elig = eligible_for_fill(g, code_col, date_col, suspended_set)
        orig_snap = {f: (g[f].copy() if f in g.columns else None) for f in OHLCV_FIELDS}
        for f in OHLCV_FIELDS:
            if f not in g.columns:
                continue
            is_na = g[f].isna()
            last = None
            spans = [0] * len(g)
            span = 0
            for i in range(len(g)):
                if is_na.iloc[i] and elig.iloc[i]:
                    span += 1
                else:
                    span = 0
                spans[i] = span
            for i in range(len(g)):
                if pd.isna(g.loc[i, f]):
                    if elig.iloc[i] and last is not None:
                        g.loc[i, f] = last
                        g.loc[i, "filled"] = 1
                        g.loc[i, "filled_span"] = spans[i]
                else:
                    last = g.loc[i, f]
            # 超限回退: 整段不填 (P1-4)
            over_mask = (g["filled"] == 1) & (g["filled_span"] > MAX_FILL_SPAN)
            if over_mask.any():
                # 找到所有同属超限缺口的整段 filled 行并回退
                # 标记 gap_id: 连续 filled 行
                gap_ids = (g["filled"].diff().fillna(0) != 0).cumsum()
                over_gaps = set(gap_ids[over_mask].tolist())
                revert_mask = g["filled"].eq(1) & gap_ids.isin(over_gaps)
                if db_path is not None:
                    from .storage import log_quality
                    logged = False
                    for i in g[revert_mask].index:
                        if not logged:
                            log_quality(code, str(g.loc[i, date_col]), "FILL_EXCEED",
                                        f"field={f} span>{MAX_FILL_SPAN} (whole gap reverted)", db_path)
                            logged = True
                for i in g[revert_mask].index:
                    if orig_snap[f] is not None:
                        g.loc[i, f] = orig_snap[f].iloc[i]
                g.loc[revert_mask, "filled"] = 0
                g.loc[revert_mask, "filled_span"] = 0
        # 源缺口登记
        if db_path is not None:
            from .storage import log_quality
            for i in range(len(g)):
                for f in OHLCV_FIELDS:
                    if f in g.columns and pd.isna(g.loc[i, f]) and not elig.iloc[i]:
                        log_quality(code, str(g.loc[i, date_col]), "GAP_NOT_ELIGIBLE",
                                    f"field={f} not eligible", db_path)
        g.loc[g["filled"] == 0, "filled_span"] = 0
        out_parts.append(g)
    out = pd.concat(out_parts, ignore_index=True) if out_parts else df.copy()
    return out


def validate_no_financial_fill(df: pd.DataFrame) -> list:
    violations = []
    for f in FINANCIAL_FIELDS:
        if f in df.columns:
            s = df[f]
            run = 1
            for i in range(1, len(s)):
                if pd.notna(s.iloc[i]) and s.iloc[i] == s.iloc[i - 1]:
                    run += 1
                    if run >= 3:
                        violations.append(f)
                        break
                else:
                    run = 1
    return violations


def reject_if_missing_reference(df, required_cols):
    for c in required_cols:
        if c not in df.columns:
            return False
        if df[c].isna().all():
            return False
    return True
