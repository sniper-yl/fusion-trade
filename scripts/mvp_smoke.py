"""系统线第一批盘后 MVP · 端到端可复跑留证脚本（只读生产库 / 只写独立模拟库）。

用法（服务已启动后）：
    python scripts/mvp_smoke.py
产物：data/mvp_evidence/*.json（逐条接口的原始响应与前后对照）
"""
import json
import os
import urllib.request
import urllib.error
import datetime

BASE = "http://127.0.0.1:8765"
OUT = "data/mvp_evidence"


def call(method, path, body=None):
    url = BASE + path
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "replace")}


def save(name, payload):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("  saved:", p)


def main():
    print("=== MVP 端到端留证 @", datetime.datetime.now().isoformat(timespec="seconds"), "===")

    st, health = call("GET", "/api/health")
    save("01_health.json", {"http_status": st, "response": health})
    print("[1] health:", st, health.get("status"), health.get("line"))

    st, uni = call("GET", "/api/universe?limit=20&offset=0")
    save("02_universe.json", {"http_status": st, "response": uni})
    print("[2] universe:", st, "distinct_included_total=", uni.get("distinct_included_total"),
          "period_included=", uni.get("period_included"), "returned=", uni.get("returned"),
          "periods=", len(uni.get("rebalance_dates", [])))

    req_body = {"n_codes": 30, "rebalance_date": uni["rebalance_date"]}
    t0 = datetime.datetime.now()
    st, run = call("POST", "/api/postclose/run", req_body)
    elapsed = (datetime.datetime.now() - t0).total_seconds()
    save("03_postclose_run.json", {"http_status": st, "request": req_body,
                                   "elapsed_seconds": round(elapsed, 2), "response": run})
    print("[3] postclose/run:", st, "elapsed=%.2fs" % elapsed,
          "run_id=", run.get("run_id"), "n_codes=", run.get("n_codes"),
          "n_factors=", run.get("n_factors"),
          "internal_records=", (run.get("module_calls") or {}).get("internal_records"))

    first_code = (run.get("items") or [{}])[0].get("code")
    if first_code:
        st, watch = call("GET", "/api/watch?code=%s&days=60" % first_code)
        save("04_watch.json", {"http_status": st, "code": first_code, "response": watch})
        print("[4] watch:", st, "code=", first_code, "points=", watch.get("points"))

    st, trades_before = call("GET", "/api/sim/trades")
    trade = {
        "code": first_code or "sh.600004",
        "signal_date": "2026-10-30",
        "entry_date": "2026-10-30",
        "exit_date": "2026-10-30",
        "entry_price": 10.00,
        "exit_price": 10.50,
        "quantity": 100,
        "cost": 5.0,
        "planned_price": 10.00,
        "actual_price": 10.00,
        "execution_status": "按提示执行",
        "decision_basis": "系统线 MVP 留证：手动回填一条模拟成交",
        "direction": "long",
    }
    st2, added = call("POST", "/api/sim/trades", trade)
    st3, trades_after = call("GET", "/api/sim/trades")
    save("05_sim_trade_before_after.json", {
        "before": {"http_status": st, "count": trades_before.get("count"),
                   "items": trades_before.get("items")},
        "request": trade,
        "insert": {"http_status": st2, "response": added},
        "after": {"http_status": st3, "count": trades_after.get("count"),
                  "items": trades_after.get("items")},
    })
    print("[5] sim trade:", st2, "id=", added.get("id"),
          "count before/after =", trades_before.get("count"), "->", trades_after.get("count"),
          "source=", (added.get("record") or {}).get("source"))

    st, review = call("GET", "/api/review")
    save("06_review.json", {"http_status": st, "response": review})
    gap = review.get("execution_gap") or {}
    print("[6] review:", st, "n_trades=", review.get("n_trades"),
          "total_net_pnl=", review.get("total_net_pnl"),
          "delay/exec/fixed/opp=", gap.get("delay_cost"), gap.get("execution_cost"),
          gap.get("fixed_cost"), gap.get("opportunity_cost"))

    st, runs = call("GET", "/api/sim/runs")
    save("07_sim_runs.json", {"http_status": st, "response": runs})
    print("[7] sim runs:", st, "count=", runs.get("count"))
    print("=== DONE ===")


if __name__ == "__main__":
    main()
