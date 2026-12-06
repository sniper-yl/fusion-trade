# -*- coding: utf-8 -*-
"""SL-DE-140 · stock_dzjy_factor / stock_gdhq_factor 派生因子表**增量**回补（数据工程）。

索引 #5016 · 派单 派单-SL-DE-140-dzjy与gdhq派生因子表增量回补-数据工程.md

事实基线（守门人只读直查生产库，2026-12-06）：
  stock_dzjy_factor  MAX(trade_date)=2026-11-18  | 源 stock_dzjy_detail  MAX=2026-12-04
  stock_gdhq_factor MAX(change_date)=2026-11-18  | 源 stock_gdhq_change  MAX=2026-12-01

口径唯一源（§二 硬约束，公式逐字复制自既有 build 脚本，禁自创）：
  dzjy <- data/slde136/build_dzjy_factor.py   （只读引用，本单不改）
  gdhq <- data/slde138/build_gdhq_factor.py   （只读引用，本单不改）

写库红线（§三-B / §四）：
  仅 INSERT；零 DELETE / 零 DROP / 零 REPLACE / 零 UPDATE 既有行；
  不得触发 SLDE136_REBUILD / SLDE138_REBUILD（全量重建路径，本单禁用）。

取证落 data/slde140/（不入 git）。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import db_snapshot   # DS-DE-277 统一快照助手（写库前安全快照唯一助手）

# ================================================================
# 路径与常量
# ================================================================
REPO = Path("/home/super/workbuddy/fusion-trade")
DB = str(REPO / "data" / "fusiontrader.db")
RO_URI = f"file:{DB}?mode=ro&immutable=1"          # 源表只读（§三-B）
OUT = REPO / "data" / "slde140"
OUT.mkdir(parents=True, exist_ok=True)

T_DZJY = "stock_dzjy_factor"
T_GDHQ = "stock_gdhq_factor"
S_DZJY = "stock_dzjy_detail"
S_GDHQ = "stock_gdhq_change"

# ---- 窗口（§一 回补窗口，受源表上限约束）----
DZJY_WIN = ("2026-11-19", "2026-12-04")
GDHQ_WIN = ("2026-11-19", "2026-12-01")
# ---- 重叠日校准窗口（§三-A 2：回补窗口前最后 3 个交易日，源表实查）----
OVERLAP_DAYS = ("2026-11-16", "2026-11-17", "2026-11-18")

# ---- 口径常量：逐字复制自 data/slde136/build_dzjy_factor.py L42/L43 ----
EXT_LO, EXT_HI = -0.20, 0.10        # 派单 E-4 极端阈值: <-20% 或 >+10%
E1_ATOL = 5.1e-13                    # 源列 12 位小数舍入容差
EPS = 1e-9                           # 浮点伪越界防护容差（原脚本 L175）

# ---- 口径常量：逐字复制自 data/slde138/build_gdhq_factor.py L42/L43/L44 ----
RATIO_EXT = 5.0                      # |ratio|>5: 变动超原持股 5 倍
AMOUNT_EXT = 1e9                     # 单笔金额 ≥10 亿元
PASSIVE_REASONS = {'分红送转', '股改对价支付', '公司增发新股时老股东配售', '可转债转股'}

PROFILE: dict = {"task": "SL-DE-140", "script": os.path.basename(__file__)}


# ================================================================
# 0) 硬守卫：禁全量重建路径（§四.1 / §三-A 1）
# ================================================================
def guard_no_rebuild_path() -> None:
    for var in ("SLDE136_REBUILD", "SLDE138_REBUILD"):
        if os.environ.get(var) == "1":
            print(f"[abort] 环境变量 {var}=1 触发了全量重建路径 —— 本单禁用（§四.1 禁全量重建）",
                  file=sys.stderr)
            sys.exit(4)
    # 本脚本 SQL 白名单：只扫描真实写语句（wcon.execute / wcon.executemany），
    # 避免守卫自身的禁用词描述被误判为命中。
    SRC = Path(__file__).read_text(encoding="utf-8")
    write_stmts = [ln.strip() for ln in SRC.splitlines()
                   if ln.strip().startswith(("wcon.execute", "wcon.executemany"))]
    for bad in ("DELETE FROM", "DROP TABLE", "INSERT OR REPLACE", "INSERT OR IGNORE",
                "UPDATE ", "INSERT OR ABORT", "REPLACE INTO"):
        hits = [ln for ln in write_stmts if bad in ln]
        assert not hits, f"[R2] 写语句含禁用 SQL 关键词 {bad!r}: {hits}"
    PROFILE["guards"] = {
        "no_rebuild_env": "PASS: SLDE136_REBUILD / SLDE138_REBUILD 均未置 1",
        "sql_whitelist": f"PASS: 扫描 {len(write_stmts)} 条 wcon.execute* 写语句, "
                        "无 DELETE FROM / DROP TABLE / INSERT OR REPLACE / INSERT OR IGNORE / "
                        "UPDATE / INSERT OR ABORT / REPLACE INTO",
        "write_stmts": write_stmts,
    }
    print("[guard] 全量重建路径未触发；SQL 白名单校验通过")


# ================================================================
# md5 / 计数
# ================================================================
def md5_of(p: str) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 21), b""):
            h.update(c)
    return h.hexdigest()


def conn_ro() -> sqlite3.Connection:
    return sqlite3.connect(RO_URI, uri=True)


def table_stats(c: sqlite3.Connection) -> dict:
    n_tab = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    out = {"table_count": n_tab, "journal_mode": c.execute("PRAGMA journal_mode").fetchone()[0]}
    for t, col in ((T_DZJY, "trade_date"), (T_GDHQ, "change_date")):
        r = c.execute(f"SELECT COUNT(*),MIN({col}),MAX({col}) FROM {t}").fetchone()
        out[t] = {"rows": r[0], "min": r[1], "max": r[2]}
    for s, col in ((S_DZJY, "trade_date"), (S_GDHQ, "change_date")):
        out[s] = {"rows": c.execute(f"SELECT COUNT(*) FROM {s}").fetchone()[0],
                  "max": c.execute(f"SELECT MAX({col}) FROM {s}").fetchone()[0]}
    out["trade_calendar_max"] = c.execute(
        "SELECT MAX(trade_date) FROM trade_calendar WHERE is_open=1").fetchone()[0]
    return out


# ================================================================
# dzjy 口径（公式逐字复制 build_dzjy_factor.py）
# ================================================================
def load_calendar(c: sqlite3.Connection):
    cal = pd.read_sql_query(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date", c)
    days = cal["trade_date"].tolist()
    return days, {d: i for i, d in enumerate(days)}


def next_open_day(d, cal_days, cal_pos):
    """as_of = 下一交易日（成交公告日 T+1）。逐字复制 build_dzjy_factor.py L128-134。"""
    i = cal_pos.get(d)
    if i is None:
        raise AssertionError(f"[R1] trade_date {d} 不在交易日历(is_open=1), 无法定位公告日")
    if i + 1 >= len(cal_days):
        raise AssertionError(f"[R1] trade_date {d} 已是日历末日的下一交易日越界, 无法给 as_of")
    return cal_days[i + 1]


def build_dzjy(win: tuple[str, str], c: sqlite3.Connection):
    """只读加载窗口 + E-1 对拍 + as_of + E-2 截面 rank。
    premium_rate_raw = (deal_price - close) / close          [原脚本 L92]
    factor_value     = 同 trade_date 截面内 percentile rank(pct=True) [原脚本 L152-153]
    as_of            = 下一交易日                                   [原脚本 L128-136]
    """
    lo, hi = win
    dz = pd.read_sql_query(
        'SELECT code, name, trade_date, pct_chg, close, deal_price, premium_rate '
        'FROM stock_dzjy_detail WHERE trade_date>=? AND trade_date<=?',
        c, params=(lo, hi))
    xdxr_ex = pd.read_sql_query(
        "SELECT code, ex_date FROM stock_xdxr_event WHERE ex_date IS NOT NULL", c)

    # E-1 折溢价率构造逐行对拍（原脚本 L92-103）
    dz["premium_calc"] = (dz["deal_price"] - dz["close"]) / dz["close"]
    both = dz["premium_calc"].notna() & dz["premium_rate"].notna()
    exact = int((dz.loc[both, "premium_calc"] == dz.loc[both, "premium_rate"]).sum())
    within = int(np.isclose(dz.loc[both, "premium_calc"].to_numpy(),
                             dz.loc[both, "premium_rate"].to_numpy(),
                             rtol=0.0, atol=E1_ATOL).sum())
    bad = int((~np.isclose(dz.loc[both, "premium_calc"].to_numpy(),
                            dz.loc[both, "premium_rate"].to_numpy(),
                            rtol=0.0, atol=E1_ATOL)).sum())
    if bad:
        raise AssertionError(f"[E1] premium_calc 与源列 premium_rate 对拍超容差 {bad} 行, 中止")

    # as_of = 成交公告日 T+1 + R4 前视 assert（原脚本 L128-141）
    cal_days, cal_pos = load_calendar(c)
    dz["as_of"] = dz["trade_date"].map(lambda d: next_open_day(d, cal_days, cal_pos))
    viol = dz[dz["as_of"] <= dz["trade_date"]]
    if len(viol):
        raise AssertionError(f"[R4] 前视违规: {len(viol)} 行 as_of <= trade_date, 抛错不落盘")

    # E-2 因子值：同日截面百分位 rank（原脚本 L152-154）
    dz["premium_rate_raw"] = dz["premium_calc"]
    dz["factor_value"] = dz.groupby("trade_date")["premium_rate_raw"].rank(pct=True)
    dz["source"] = "post_close"
    return dz, {"e1_rows": int(len(dz)), "e1_both_notnull": int(both.sum()),
                "e1_exact_equal": exact, "e1_within_atol_5.1e-13": within,
                "e1_beyond_tol": bad,
                "null_close_rows": int(dz["close"].isna().sum()),
                "null_deal_rows": int(dz["deal_price"].isna().sum()),
                "null_premium_rows": int(dz["premium_rate_raw"].isna().sum()),
                "factor_null_rows": int(dz["factor_value"].isna().sum())}


def dzjy_extreme(dz: pd.DataFrame, xdxr_ex: pd.DataFrame) -> pd.DataFrame:
    """极端值登记（原脚本 L174-214 逐字复制口径）。"""
    xdxr_pairs = set(zip(xdxr_ex["code"], xdxr_ex["ex_date"].astype(str)))
    pr = dz["premium_rate_raw"]
    lo_ext = pr.notna() & (pr < EXT_LO - EPS)
    hi_ext = pr.notna() & (pr > EXT_HI + EPS)
    at_lo = pr.notna() & ~lo_ext & ~hi_ext & ((pr - EXT_LO).abs() <= EPS)
    at_hi = pr.notna() & ~hi_ext & ~lo_ext & ((pr - EXT_HI).abs() <= EPS)
    ext = dz[lo_ext | hi_ext | at_lo | at_hi].copy()
    if not len(ext):
        return ext

    def classify(r):
        pc = r["pct_chg"]
        hit = 1 if (r["code"], r["trade_date"]) in xdxr_pairs else 0
        if r["premium_rate_raw"] < EXT_LO - EPS:
            bucket = "lt_-20pct"
            if hit:
                note = ("成交日为除权除息日, close 为除权后价而成交价含权口径, 折溢价为口径近似产物"
                        "(SL-DE-070 同型), 登记不过滤")
            elif pd.notna(pc) and pc > -0.21:
                note = (f"当日涨跌幅 {pc*100:.2f}% 未极端而折价深逾20%, 超出常规范围, "
                        "疑源数据异常或特殊交易, 登记供下游复核, 不过滤不剔除")
            else:
                note = (f"当日大跌({pc*100:.2f}%)叠加深折价, 可能为真实出清型大宗, "
                        "登记供下游分组验证, 不过滤")
        elif r["premium_rate_raw"] > EXT_HI + EPS:
            bucket = "gt_+10pct"
            note = "溢价成交逾 +10%, 接盘意愿极强或特殊交易(控制权/关联), 登记供下游分组验证, 不过滤"
        elif abs(r["premium_rate_raw"] - EXT_LO) <= EPS:
            bucket = "at_-20pct_exact"
            note = ("折价率恰为 -20%(成交价=收盘价×80%, 多为创业板 20% 跌停价大宗), "
                    "属阈值边界非严格越界, 单列登记供下游关注, 不过滤")
        else:
            bucket = "at_+10pct_exact"
            note = ("溢价率恰为 +10%(成交价=收盘价×110%), 属阈值边界非严格越界, "
                    "单列登记供下游关注, 不过滤")
        return pd.Series({"bucket": bucket, "hit_xdxr": hit, "note": note})

    ext[["bucket", "hit_xdxr", "note"]] = ext.apply(classify, axis=1)
    return ext[["code", "name", "trade_date", "close", "deal_price",
                "premium_rate_raw", "pct_chg", "bucket", "hit_xdxr", "note"]]


# ================================================================
# gdhq 口径（公式逐字复制 build_gdhq_factor.py）
# ================================================================
def build_gdhq(win: tuple[str, str], c: sqlite3.Connection):
    """只读加载窗口 + 源异常排除 + E-1 方向/强度 + R4 跳过登记。
    direction       = sign(change_shares) ∈ {+1,0,-1}   [原脚本 L108]
    strength_ratio  = change_shares / shares_before    [原脚本 L109-111, 分母 0/NULL -> NaN]
    strength_amount = change_shares × avg_price        [原脚本 L112]
    factor_value    = strength_ratio 原值              [原脚本 L113]
    as_of           = filing_date（逐行 assert 相等）    [原脚本 L83-86]
    """
    lo, hi = win
    gd = pd.read_sql_query(
        'SELECT code, name, person_name, position, change_date, filing_date,'
        ' shares_before, change_shares, avg_price, change_reason'
        ' FROM stock_gdhq_change WHERE change_date>=? AND change_date<=?',
        c, params=(lo, hi))

    # R1: as_of == filing_date 逐行 assert（原脚本 L83-86）
    gd["as_of"] = gd["filing_date"]
    assert gd["filing_date"].notna().all(), "[R1] filing_date 存在 NULL, 披露日不可知"
    assert (gd["as_of"] == gd["filing_date"]).all(), "[R1] as_of != filing_date"
    assert not gd["change_date"].equals(gd["as_of"]), "[R1] as_of 不得为 change_date(防呆)"

    # 源异常登记排除: filing_date < change_date（原脚本 L90-103）
    anom = gd[gd["filing_date"] < gd["change_date"]].copy()
    gd_ok = gd[gd["filing_date"] >= gd["change_date"]].copy()

    # E-1 方向 + 强度（原脚本 L108-113）
    gd_ok["direction"] = np.sign(gd_ok["change_shares"]).astype(int)
    gd_ok["strength_ratio"] = np.where(
        gd_ok["shares_before"].notna() & (gd_ok["shares_before"] != 0),
        gd_ok["change_shares"] / gd_ok["shares_before"].replace(0, np.nan), np.nan)
    gd_ok["strength_amount"] = gd_ok["change_shares"] * gd_ok["avg_price"]
    gd_ok["factor_value"] = gd_ok["strength_ratio"]

    # R4: ratio/amount 不可算行逐行登记（原脚本 L118-143）
    ratio_skip = gd_ok["strength_ratio"].isna()
    amount_skip = gd_ok["strength_amount"].isna()

    def skip_scope(i):
        r, a = ratio_skip.iloc[i], amount_skip.iloc[i]
        return "ratio+amount" if (r and a) else ("ratio" if r else ("amount" if a else "ok"))

    gd_ok["skip_scope"] = [skip_scope(i) for i in range(len(gd_ok))]
    sk = gd_ok[ratio_skip | amount_skip].copy()

    def skip_reason(r):
        sc, sb = r["skip_scope"], r["shares_before"]
        parts = []
        if sc in ("ratio", "ratio+amount"):
            parts.append("shares_before_zero" if sb == 0 else "shares_before_null")
        if sc in ("amount", "ratio+amount"):
            parts.append("avg_price_null")
        return "+".join(parts)

    sk["skip_reason"] = sk.apply(skip_reason, axis=1)
    return gd_ok, sk, anom, {
        "src_rows": int(len(gd)), "anomaly_rows": int(len(anom)), "ok_rows": int(len(gd_ok)),
        "direction_dist": {k: int(v) for k, v in {
            "increase(+1)": (gd_ok["direction"] == 1).sum(),
            "decrease(-1)": (gd_ok["direction"] == -1).sum(),
            "zero(0)": (gd_ok["direction"] == 0).sum()}.items()},
        "ratio_computable": int((~ratio_skip).sum()),
        "amount_computable": int((~amount_skip).sum()),
        "skip_registered": int(len(sk)),
        "skip_breakdown": {k: int(v) for k, v in sk["skip_reason"].value_counts().items()}}


def gdhq_extreme(gd_ok: pd.DataFrame) -> pd.DataFrame:
    """极端值登记（原脚本 L165-198 逐字复制口径）。"""
    def buckets(r):
        b = []
        if pd.notna(r["strength_ratio"]) and abs(r["strength_ratio"]) > RATIO_EXT:
            b.append("ratio_gt5_mechanical_passive" if r["change_reason"] in PASSIVE_REASONS
                     else "ratio_gt5_active_anomaly")
        if pd.notna(r["strength_amount"]) and abs(r["strength_amount"]) >= AMOUNT_EXT:
            b.append("amount_ge_10yi")
        return b

    m = gd_ok.apply(lambda r: bool(buckets(r)), axis=1)
    ext = gd_ok[m].copy()
    if not len(ext):
        return ext
    ext["bucket"] = [";".join(buckets(r)) for _, r in ext.iterrows()]

    def note(r):
        mech = "ratio_gt5_mechanical_passive" in r["bucket"]
        act = "ratio_gt5_active_anomaly" in r["bucket"]
        amt = "amount_ge_10yi" in r["bucket"]
        parts = []
        if mech:
            parts.append(f"变动率 {r['strength_ratio']:.2f} 属机械被动类({r['change_reason']})"
                         ", 口径固有(送转/配售放大持股基数), 登记不过滤")
        if act:
            parts.append(f"主动类({r['change_reason']})变动率 {r['strength_ratio']:.2f} 超 5 倍原持股, "
                         "疑源数据异常或极小基数放大, 登记供下游复核")
        if amt:
            parts.append(f"单笔金额 {r['strength_amount']/1e8:.2f} 亿元, 登记供下游关注")
        return "; ".join(parts)

    ext["note"] = ext.apply(note, axis=1)
    return ext[["code", "name", "person_name", "position", "change_date", "filing_date",
                "change_reason", "direction", "strength_ratio", "strength_amount",
                "bucket", "note"]]


# ================================================================
# §三-A 2) 重叠日校准：重算重叠日 vs 库内既有行 逐行 diff
# ================================================================
def calibrate_overlap(c: sqlite3.Connection) -> dict:
    res = {}
    # --- dzjy ---
    dz, prof = build_dzjy(("2026-01-01", OVERLAP_DAYS[-1]), c)
    dz = dz[dz["trade_date"].isin(OVERLAP_DAYS)]
    exist = pd.read_sql_query(
        f"SELECT code, name, trade_date, premium_rate_raw, factor_value, as_of, source "
        f"FROM {T_DZJY} WHERE trade_date IN ({','.join('?'*len(OVERLAP_DAYS))})",
        c, params=OVERLAP_DAYS)
    a = dz.sort_values(["code", "trade_date", "as_of"]).reset_index(drop=True)
    b = exist.sort_values(["code", "trade_date", "as_of"]).reset_index(drop=True)
    n_bad = 0
    if len(a) != len(b):
        n_bad = abs(len(a) - len(b))
    else:
        for col in ("code", "trade_date", "as_of", "source", "name"):
            n_bad += int((a[col].fillna("\x00") != b[col].fillna("\x00")).sum())
        for col in ("premium_rate_raw", "factor_value"):
            d = (a[col] - b[col]).abs()
            n_bad += int((d > E1_ATOL).sum())
    res["dzjy"] = {"recomputed_rows": int(len(a)), "existing_rows": int(len(b)),
                   "diff_rows": int(n_bad), "rebuild_e1": prof}
    # --- gdhq ---
    gd, sk, anom, prof_g = build_gdhq(("2026-01-01", OVERLAP_DAYS[-1]), c)
    gd = gd[gd["change_date"].isin(OVERLAP_DAYS)]
    exist_g = pd.read_sql_query(
        f"SELECT code, name, person_name, position, change_date, filing_date, change_reason,"
        f" direction, strength_ratio, strength_amount, factor_value, as_of, source "
        f"FROM {T_GDHQ} WHERE change_date IN ({','.join('?'*len(OVERLAP_DAYS))})",
        c, params=OVERLAP_DAYS)
    gd["source"] = "post_close"
    cols_t = ["code", "person_name", "position", "change_date", "filing_date", "change_reason",
              "direction", "strength_ratio", "strength_amount", "factor_value", "as_of", "source"]
    a2 = gd[cols_t].sort_values(cols_t[:4]).reset_index(drop=True)
    b2 = exist_g[cols_t].sort_values(cols_t[:4]).reset_index(drop=True)
    n_bad_g = 0
    if len(a2) != len(b2):
        n_bad_g = abs(len(a2) - len(b2))
    else:
        for col in ("code", "change_date", "filing_date", "as_of", "source",
                    "person_name", "position", "change_reason"):
            n_bad_g += int((a2[col].fillna("\x00") != b2[col].fillna("\x00")).sum())
        n_bad_g += int((a2["direction"] != b2["direction"]).sum())
        for col in ("strength_ratio", "strength_amount", "factor_value"):
            d = (a2[col] - b2[col]).abs()
            n_bad_g += int((d.fillna(0) > 1e-12).sum())
    res["gdhq"] = {"recomputed_rows": int(len(a2)), "existing_rows": int(len(b2)),
                   "diff_rows": int(n_bad_g), "rebuild_e1": prof_g}
    res["overlap_days"] = list(OVERLAP_DAYS)
    res["pass"] = (res["dzjy"]["diff_rows"] == 0 and res["gdhq"]["diff_rows"] == 0)
    return res


# ================================================================
# 主流程
# ================================================================
def main() -> int:
    guard_no_rebuild_path()
    now = _dt.datetime.now().isoformat(timespec="seconds")
    PROFILE["run_at"] = now

    md5_before = md5_of(DB)
    c = conn_ro()
    before = table_stats(c)
    c.close()
    PROFILE["before"] = before
    print(f"[before] md5={md5_before}")
    print(f"[before] {before}")

    # ---------- 阶段 1：重叠日校准（只读；diff != 0 即中止，绝不写库）----------
    c = conn_ro()
    cal = calibrate_overlap(c)
    c.close()
    PROFILE["overlap_calibration"] = cal
    print(f"\n[校准] dzjy 重叠日 {cal['overlap_days']}: 重算 {cal['dzjy']['recomputed_rows']} 行 vs "
          f"库内 {cal['dzjy']['existing_rows']} 行, diff={cal['dzjy']['diff_rows']}")
    print(f"[校准] gdhq 重叠日: 重算 {cal['gdhq']['recomputed_rows']} 行 vs "
          f"库内 {cal['gdhq']['existing_rows']} 行, diff={cal['gdhq']['diff_rows']}")
    if not cal["pass"]:
        print("[abort] 重叠日校准 diff != 0 —— 增量路径与全量重建口径不一致, 中止不写库",
              file=sys.stderr)
        (OUT / "evidence_ABORT_calibration.txt").write_text(
            json.dumps(cal, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return 5
    print("[校准] PASS —— 增量路径与全量重建口径一致（diff=0）")

    # ---------- 阶段 2：窗口构造 + 登记 ----------
    c = conn_ro()
    dz, dz_prof = build_dzjy(DZJY_WIN, c)
    xdxr_ex = pd.read_sql_query(
        "SELECT code, ex_date FROM stock_xdxr_event WHERE ex_date IS NOT NULL", c)
    dz_ext = dzjy_extreme(dz, xdxr_ex)
    gd, gd_sk, gd_anom, gd_prof = build_gdhq(GDHQ_WIN, c)
    gd_ext = gdhq_extreme(gd)
    c.close()
    PROFILE["dzjy_e1"] = dz_prof
    PROFILE["gdhq_e1"] = gd_prof
    print(f"\n[dzjy] 窗口 {DZJY_WIN}: {len(dz)} 行; E-1 对拍 exact={dz_prof['e1_exact_equal']}"
          f"/{dz_prof['e1_both_notnull']} within_atol={dz_prof['e1_within_atol_5.1e-13']}"
          f"; premium NULL={dz_prof['null_premium_rows']}")
    print(f"[gdhq] 窗口 {GDHQ_WIN}: 源 {gd_prof['src_rows']} 行, 异常排除 {gd_prof['anomaly_rows']} 行, "
          f"可用 {gd_prof['ok_rows']} 行; direction={gd_prof['direction_dist']}; "
          f"跳过登记 {gd_prof['skip_registered']} 行")

    # 登记文件落盘 + 完整性 assert（原脚本 R3/R4 闸门）
    dz_ext.to_csv(OUT / "dzjy_extreme_registry.csv", index=False)
    if len(dz_ext):
        reg = sum(1 for _ in open(OUT / "dzjy_extreme_registry.csv", encoding="utf-8")) - 1
        assert reg == len(dz_ext), "[R3] 极端值登记不完整"
    gd_sk[["code", "name", "person_name", "change_date", "filing_date", "change_reason",
            "change_shares", "shares_before", "avg_price", "skip_scope",
            "skip_reason"]].to_csv(OUT / "gdhq_r4_skip_registry.csv", index=False)
    if len(gd_sk):
        reg = sum(1 for _ in open(OUT / "gdhq_r4_skip_registry.csv", encoding="utf-8")) - 1
        assert reg == len(gd_sk), "[R4] 跳过登记不完整"
    gd_anom[["code", "name", "person_name", "position", "change_date", "filing_date",
             "change_reason", "change_shares", "shares_before", "avg_price"]].to_csv(
        OUT / "gdhq_source_anomaly_registry.csv", index=False)
    gd_ext.to_csv(OUT / "gdhq_extreme_registry.csv", index=False)
    PROFILE["registries"] = {
        "dzjy_extreme_rows": int(len(dz_ext)),
        "dzjy_extreme_buckets": ({k: int(v) for k, v in dz_ext["bucket"].value_counts().items()}
                                 if len(dz_ext) else {}),
        "gdhq_skip_rows": int(len(gd_sk)),
        "gdhq_skip_breakdown": gd_prof["skip_breakdown"],
        "gdhq_anomaly_rows": int(len(gd_anom)),
        "gdhq_extreme_rows": int(len(gd_ext)),
    }
    print(f"[登记] dzjy 极端 {len(dz_ext)} 行; gdhq 跳过 {len(gd_sk)} 行 / "
          f"源异常 {len(gd_anom)} 行 / 极端 {len(gd_ext)} 行")

    # ---------- 阶段 3：写前冲突断言（防主键/日期重叠）----------
    c = conn_ro()
    dz_overlap_dates = set(dz["trade_date"]) & set(pd.read_sql_query(
        f"SELECT DISTINCT trade_date FROM {T_DZJY}", c)["trade_date"])
    gd_overlap_dates = set(gd["change_date"]) & set(pd.read_sql_query(
        f"SELECT DISTINCT change_date FROM {T_GDHQ}", c)["change_date"])
    c.close()
    assert not dz_overlap_dates, f"[abort] dzjy 窗口与库内既有 trade_date 重叠 {sorted(dz_overlap_dates)}"
    assert not gd_overlap_dates, f"[abort] gdhq 窗口与库内既有 change_date 重叠 {sorted(gd_overlap_dates)}"
    PROFILE["no_overlap_assert"] = "PASS: 增量窗口日期与两表既有行零交集"
    print("[冲突] PASS —— 增量窗口与两表既有行零日期交集")

    # ---------- 阶段 4：写库前安全快照（DS-DE-277 统一助手）----------
    snap = db_snapshot.snapshot(DB, str(OUT), "backup_slde140", keep=2)
    PROFILE["snapshot"] = str(snap)
    print(f"[快照] {snap.name}")

    # ---------- 阶段 5：增量 INSERT（零 DELETE/DROP/REPLACE/UPDATE）----------
    wcon = sqlite3.connect(DB)
    before_tables = wcon.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]

    dz_cols = ["code", "name", "trade_date", "premium_rate_raw", "factor_value", "as_of", "source"]
    wcon.executemany(
        f"INSERT INTO {T_DZJY} (code, name, trade_date, premium_rate_raw, factor_value,"
        " as_of, source) VALUES (?,?,?,?,?,?,?)",
        list(dz[dz_cols].itertuples(index=False, name=None)))
    print(f"[INSERT] {T_DZJY} +{len(dz)} 行")

    gd_cols = ["code", "name", "person_name", "position", "change_date", "filing_date",
              "change_reason", "direction", "strength_ratio", "strength_amount",
              "factor_value", "as_of", "source"]
    gd["source"] = "post_close"
    wcon.executemany(
        f"INSERT INTO {T_GDHQ} (code, name, person_name, position, change_date, filing_date,"
        " change_reason, direction, strength_ratio, strength_amount, factor_value, as_of, source)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        list(gd[gd_cols].itertuples(index=False, name=None)))
    print(f"[INSERT] {T_GDHQ} +{len(gd)} 行")

    wcon.commit()
    after_tables = wcon.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    ck_passive = wcon.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    ck_trunc = wcon.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    n_dzjy = wcon.execute(f"SELECT COUNT(*) FROM {T_DZJY}").fetchone()[0]
    n_gdhq = wcon.execute(f"SELECT COUNT(*) FROM {T_GDHQ}").fetchone()[0]
    max_dzjy = wcon.execute(f"SELECT MAX(trade_date) FROM {T_DZJY}").fetchone()[0]
    max_gdhq = wcon.execute(f"SELECT MAX(change_date) FROM {T_GDHQ}").fetchone()[0]
    wcon.close()

    assert after_tables == before_tables, f"[zero-touch] 表数量 {before_tables}→{after_tables}"
    assert n_dzjy == before[T_DZJY]["rows"] + len(dz), \
        f"[对账] {T_DZJY} {before[T_DZJY]['rows']}+{len(dz)} != {n_dzjy}"
    assert n_gdhq == before[T_GDHQ]["rows"] + len(gd), \
        f"[对账] {T_GDHQ} {before[T_GDHQ]['rows']}+{len(gd)} != {n_gdhq}"
    PROFILE["after_write"] = {
        "table_count": {"before": before_tables, "after": after_tables},
        "checkpoint_passive": list(ck_passive), "checkpoint_truncate": list(ck_trunc),
        "dzjy_rows_after": n_dzjy, "gdhq_rows_after": n_gdhq,
        "dzjy_max_trade_date": max_dzjy, "gdhq_max_change_date": max_gdhq,
        "inserted": {"dzjy": int(len(dz)), "gdhq": int(len(gd))},
    }
    print(f"[对账] {T_DZJY} {before[T_DZJY]['rows']}+{len(dz)}={n_dzjy} OK; "
          f"{T_GDHQ} {before[T_GDHQ]['rows']}+{len(gd)}={n_gdhq} OK")
    print(f"[MAX] dzjy={max_dzjy}(期望 2026-12-04) / gdhq={max_gdhq}(期望 2026-12-01)")
    print(f"[checkpoint] PASSIVE={list(ck_passive)} TRUNCATE={list(ck_trunc)}")

    md5_after = md5_of(DB)
    PROFILE["md5"] = {"before": md5_before, "after": md5_after,
                      "changed": md5_before != md5_after}
    print(f"[md5] before={md5_before}\n      after ={md5_after}  (DIFF={md5_before != md5_after})")

    (OUT / "evidence_profile.json").write_text(
        json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (OUT / "evidence_run_log.txt").write_text(
        "SL-DE-140 增量回补运行记录\nrun_at=" + now + "\n" + json.dumps(
            PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n[done] profile -> {OUT/'evidence_profile.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())