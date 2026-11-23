"""DS-DE-019 S4 · working spine 五源可达性实测 + 249 万 legacy T1/T2 决策树统计。

口径依据: 交付-DS-AR-013 §五 Q5「249 万 legacy 决策树」「数据源（现行）」；
          交付-DS-AR-011 §2 五源表；交付-DS-AR-012 §二.2 五源降为校验层。
边界: 五源仅作对拍与盲区填补，不作区间主源；legacy 整表废弃重建，仅校验层；
      不写成「双源交叉验证通过」；某源不可达如实登记，不拼凑。

用法: python scripts/validate_st_period_sources.py
产物: data/cninfo_st/s4_sources_report.json / s4_legacy_decision.json
"""
import collections
import datetime as dt
import json
import pathlib
import socket
import sqlite3
import time

OUT = pathlib.Path("data/cninfo_st")
DB = "data/fusiontrader.db"
T1, T2 = 0.95, 0.98

socket.setdefaulttimeout(12)


def probe(name, fn):
    t = time.time()
    try:
        r = fn()
        return {"source": name, "status": "OK", "elapsed_s": round(time.time() - t, 2),
                "result": r}
    except Exception as exc:  # noqa: BLE001 - 如实登记不可达原因
        return {"source": name, "status": "UNREACHABLE_AT_THIS_TIME",
                "elapsed_s": round(time.time() - t, 2), "error": repr(exc),
                "note": "按 PM-025 证据门槛只写『当前时点不可达·待复测』，不写『无源』"}


def src_sz_name():
    import akshare as ak
    df = ak.stock_info_sz_change_name("简称变更")
    cols = list(df.columns)
    n = len(df)
    datecol = next((c for c in cols if "日期" in str(c) or "date" in str(c).lower()), None)
    namecol = next((c for c in cols if "简称" in str(c)), None)
    st_rows = 0
    dmin, dmax = None, None
    if namecol:
        st_rows = int(df[namecol].astype(str).str.upper().str.contains("ST", na=False).sum())
    if datecol:
        s = df[datecol].astype(str)
        dmin, dmax = s.min(), s.max()
    return {"rows": n, "columns": cols, "date_column": datecol,
            "name_column": namecol, "rows_with_ST": st_rows,
            "date_min": dmin, "date_max": dmax,
            "coverage_note": "深市 1994~（AR-011 声明），实测行数与日期范围如上"}


def src_baostock():
    import baostock as bs
    lg = bs.login()
    try:
        rs = bs.query_history_k_data_plus(
            "sh.600000", "date,isST", start_date="2024-11-04",
            end_date="2024-12-31", frequency="d", adjustflag="3")
        rows = []
        while (rs.error_code == "0") and rs.next():
            rows.append(rs.get_row_data())
        ones = sum(1 for r in rows if len(r) > 1 and r[1] == "1")
        return {"login_error_code": lg.error_code, "query_error_code": rs.error_code,
                "sample_code": "sh.600000", "sample_window": "2024-11-04~2024-12-31",
                "rows": len(rows), "isST_1_rows": ones,
                "coverage_note": "稀疏（AR-011 实测 sz.000024 2015-2017 仅 243 行全 0）"}
    finally:
        bs.logout()


def src_sina_name():
    import akshare as ak
    # AR-012 G4-T5：参数名变体纪律。首测 code= 报 TypeError，
    # 实测签名为 (symbol: str = '000503')，故改 symbol= 复测（证据 s4_sina_variant_probe.json）。
    df = ak.stock_info_change_name(symbol="000001")
    cols = list(df.columns)
    txt = df.astype(str).to_string()
    return {"rows": len(df), "columns": cols,
            "contains_ST": ("ST" in txt.upper()),
            "param_used": "symbol='000001'",
            "t5_variant_probe": "data/cninfo_st/s4_sina_variant_probe.json",
            "t5_note": "首测 code= 为参数名错误（非源不可达），按 G4-T5 试变体后可达；"
                       "不得据首测写『源不可达』",
            "coverage_note": "无日期（AR-011 表：序列校验，仅确认『曾戴帽』连续性）"}


def src_local_daily():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    r = c.execute("SELECT MIN(trade_date),MAX(trade_date),COUNT(DISTINCT code) "
                  "FROM stock_daily").fetchone()
    c.close()
    return {"cover_start": r[0], "cover_end": r[1], "codes": r[2],
            "coverage_note": "本地日线反推（inferred，pre-2026-07-06 仅主板）；"
                             "本单仅登记可达性与窗口，不用其反推结果生成 canonical"}


def src_risk_board():
    import akshare as ak
    df = ak.stock_zh_a_st_em()
    return {"rows": len(df), "columns": list(df.columns),
            "coverage_note": "当前风险警示板快照（无历史日期），仅判『目前』、每日落档；"
                             "不作历史区间主源"}


def legacy_decision():
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cal = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM stock_st_history ORDER BY trade_date")]
    nd = len(cal)
    rows_by_code = collections.Counter()
    st_days = collections.defaultdict(set)
    for code, d, is_st in conn.execute("SELECT code,trade_date,is_st FROM stock_st_history"):
        rows_by_code[code] += 1
        if is_st == 1:
            st_days[code].add(d)
    conn.close()

    periods = json.loads((OUT / "periods_all.json").read_text(encoding="utf-8"))
    canon_days = collections.defaultdict(set)
    for p in periods:
        s, e = p["start_date"], p["end_date"] or cal[-1]
        for d in cal:
            if s <= d <= e:
                canon_days[p["code"]].add(d)

    stat = {"T1": T1, "T2": T2, "legacy_trade_days": nd,
            "legacy_codes": len(rows_by_code),
            "canonical_codes": len(canon_days),
            "ge_T1": 0, "lt_T1": 0, "ge_T2": 0, "lt_T2_review_queue": 0,
            "no_legacy_st_days": 0, "no_overlap_window": 0}
    per_code = []
    for code, nrows in rows_by_code.items():
        cov = nrows / nd
        rec = {"code": code, "legacy_rows": nrows, "coverage_rate": round(cov, 6)}
        if cov >= T1:
            stat["ge_T1"] += 1
            ls, cs = st_days.get(code, set()), canon_days.get(code, set())
            if not ls:
                stat["no_legacy_st_days"] += 1
                rec["agreement"] = None
                rec["decision"] = "no_legacy_st_days"
            elif not cs:
                stat["no_overlap_window"] += 1
                rec["agreement"] = None
                rec["decision"] = "no_canonical_overlap"
            else:
                inter = len(ls & cs)
                agree = inter / len(ls)
                jac = inter / len(ls | cs)
                rec["agreement"] = round(agree, 6)
                rec["jaccard"] = round(jac, 6)
                rec["legacy_st_days"] = len(ls)
                rec["canonical_st_days"] = len(cs)
                if agree >= T2:
                    stat["ge_T2"] += 1
                    rec["decision"] = "basis=baostock_legacy (校验层, 非 canonical)"
                else:
                    stat["lt_T2_review_queue"] += 1
                    rec["decision"] = "人工复核队列"
        else:
            stat["lt_T1"] += 1
            rec["decision"] = "不并入（coverage_rate<T1），仅主脊重建"
        per_code.append(rec)
    per_code.sort(key=lambda r: -r["coverage_rate"])
    return {"stat": stat, "per_code": per_code,
            "conclusion": "整表废弃重建（canonical 仅 CNINFO 主脊）；"
                          "legacy 仅校验层，未混入 canonical"}


def main():
    sources = [
        probe("深市简称变更表 ak.stock_info_sz_change_name", src_sz_name),
        probe("baostock isST", src_baostock),
        probe("新浪曾用名 ak.stock_info_change_name", src_sina_name),
        probe("本地日线反推（stock_daily 只读）", src_local_daily),
        probe("交易所风险警示板 ak.stock_zh_a_st_em", src_risk_board),
    ]
    (OUT / "s4_sources_report.json").write_text(
        json.dumps({"probed_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "sources": sources,
                    "boundary": "五源仅对拍与盲区填补，不作区间主源；"
                                "本单未把任何校验层结果写成『双源交叉验证通过』"},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    dec = legacy_decision()
    (OUT / "s4_legacy_decision.json").write_text(
        json.dumps(dec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"sources": [{k: s[k] for k in ("source", "status", "elapsed_s")}
                                  for s in sources],
                      "legacy_stat": dec["stat"], "conclusion": dec["conclusion"]},
                     ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
