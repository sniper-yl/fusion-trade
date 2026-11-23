"""DS-DE-032 补探测取数验证（DATA-036 五接口 + DATA-035 stock_cyq_em）。

临时探测脚本，不落 src/。产出证据 JSON 到 data/de032/。
边界：只读探测，不写生产库、不建表、不改 src/。
"""
import os, sys, json, time, traceback

OUT = "data/de032"
os.makedirs(OUT, exist_ok=True)


def try_call(label, fn, kwargs=None, bypass_proxy=False, attempts=1):
    """调用接口，捕获结果，bypass_proxy=True 时临时清代理环境变量。"""
    kwargs = kwargs or {}
    results = []
    saved = {}
    if bypass_proxy:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
            saved[k] = os.environ.pop(k, None)
    try:
        for i in range(attempts):
            t0 = time.time()
            try:
                df = fn(**kwargs)
                dt = time.time() - t0
                cols = [str(c) for c in (df.columns.tolist() if hasattr(df, "columns") else [])]
                results.append({
                    "attempt": i + 1, "ok": True, "ms": round(dt * 1000),
                    "rows": int(len(df)), "cols_n": len(cols), "cols": cols[:12],
                    "head": (df.head(2).to_dict("records") if len(df) else []),
                })
            except Exception as e:
                dt = time.time() - t0
                results.append({
                    "attempt": i + 1, "ok": False, "ms": round(dt * 1000),
                    "err_type": type(e).__name__, "err": str(e)[:300],
                })
    finally:
        if bypass_proxy:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
    ok = any(r["ok"] for r in results)
    return {"label": label, "bypass_proxy": bypass_proxy, "attempts": results, "any_ok": ok}


def main():
    import akshare as ak
    out = {}

    # ---- DATA-036 五接口 ----
    print("== DATA-036 五接口（带代理） ==")
    d036 = {}
    d036["stock_margin_sse"] = try_call(
        "stock_margin_sse", ak.stock_margin_sse, {"start_date": "20261105", "end_date": "20261112"})
    d036["stock_margin_szse"] = try_call(
        "stock_margin_szse", ak.stock_margin_szse, {"date": "20261110"})
    d036["stock_margin_underlying_info_szse"] = try_call(
        "stock_margin_underlying_info_szse", ak.stock_margin_underlying_info_szse, {"date": "20261110"})
    d036["stock_margin_account_info"] = try_call(
        "stock_margin_account_info", ak.stock_margin_account_info)
    d036["stock_margin_detail_szse"] = try_call(
        "stock_margin_detail_szse", ak.stock_margin_detail_szse, {"date": "20261110"})
    out["DATA-036"] = d036

    # ---- DATA-035 stock_cyq_em ----
    print("== DATA-035 stock_cyq_em（带代理 + 绕代理） ==")
    cyq = {}
    cyq["with_proxy_600000"] = try_call(
        "stock_cyq_em(600000, with_proxy)", ak.stock_cyq_em, {"symbol": "600000", "adjust": ""}, attempts=2)
    cyq["bypass_proxy_600000"] = try_call(
        "stock_cyq_em(600000, bypass_proxy)", ak.stock_cyq_em, {"symbol": "600000", "adjust": ""}, bypass_proxy=True, attempts=3)
    cyq["bypass_proxy_000001"] = try_call(
        "stock_cyq_em(000001, bypass_proxy)", ak.stock_cyq_em, {"symbol": "000001", "adjust": ""}, bypass_proxy=True, attempts=2)
    out["DATA-035"] = cyq

    with open(os.path.join(OUT, "probe_de032.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)

    # 摘要
    print("\n=== 摘要 ===")
    for did, grp in out.items():
        for name, r in grp.items():
            ok = r["any_ok"]
            detail = ""
            for a in r["attempts"]:
                if a["ok"]:
                    detail = f"rows={a['rows']} cols={a['cols_n']}"
                    break
            if not detail:
                last = r["attempts"][-1]
                detail = f"ERR {last.get('err_type')}: {last.get('err','')[:60]}"
            print(f"{did} {name}: {'OK' if ok else 'FAIL'} | {detail}")


if __name__ == "__main__":
    main()
