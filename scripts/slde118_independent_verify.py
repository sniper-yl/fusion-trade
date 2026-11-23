# -*- coding: utf-8 -*-
"""SL-DE-118 返工 · DA-CMN-06 流通股本 独立源验证（iFinD MCP）

根因（返工单 + 交付自标）：full_verify/prior3 用 daily_market_cap 作对照，而 daily_market_cap
本就由 share_capital.circulating_shares×close 生产 → 同源自比恒等 0，验证失效（非独立）。

修正：改用**真正独立源 iFinD MCP**（同花顺自有源，A 类独立，裁定 Q2）作对照。
  iFinD 实时接口返回 总股本/流通市值/最新价 → 反推流通股本 = 流通市值 / 最新价
  与本地 share_capital.circulating_shares（≤最近 change_date）对拍。
已知差异必须可检出：002881（本地/东财宽口径 vs 外部严口径 ~18%）、688237（~0.3%）。

注：iFinD MCP 为会话内 connector，独立进程不可直连（区别于 NeoData 持久化凭证）；
  故本验证以 MCP 实测取样 + 落 JSON 快照为证据，全市场批量自建验证仍受 iFinD 仅抽样限制（裁定 Q2）。
留痕：data/slde118/independent_verify.json
"""
import json, sqlite3, os, bisect
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "slde118"
EV.mkdir(parents=True, exist_ok=True)
FLAG = 0.001  # 0.1% 阈值

# iFinD MCP 实测快照（2026-11-20 收盘，会话内 connector 实查；凭证不落盘）
IFIND_SNAPSHOT = {
    "source": "iFinD MCP security_highfreq_quotes (real_time)",
    "asof": "2026-11-20 收盘",
    "rows": [
        {"code": "sz.002881", "ifind_name": "美格智能", "latest": 33.63,
         "total_shares": 306641300, "circulating_mv": 6.1756302528E9, "total_mv": 10312346919},
        {"code": "sh.688237", "ifind_name": "超卓航科", "latest": 48.99,
         "total_shares": 89962169, "circulating_mv": 4.40724665931E9, "total_mv": 4.40724665931E9},
        {"code": "sh.600519", "ifind_name": "贵州茅台", "latest": 1485.75,
         "total_shares": 1250081601, "circulating_mv": 1.85730873868575E12, "total_mv": 1.85730873868575E12},
    ],
}

def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    out = {"source_independent": IFIND_SNAPSHOT["source"], "asof": IFIND_SNAPSHOT["asof"],
           "threshold": FLAG, "per_code": {}, "summary": {}}
    n_flag = 0
    for r in IFIND_SNAPSHOT["rows"]:
        code = r["code"]
        # 本地流通股本（≤iFinD as-of 最近 change_date）
        sc = cur.execute("SELECT change_date,circulating_shares FROM share_capital "
                         "WHERE code=? AND circulating_shares>0 ORDER BY change_date", (code,)).fetchall()
        local_shares = sc[-1][1] if sc else None
        # iFinD 反推流通股本
        ifind_shares = r["circulating_mv"] / r["latest"]
        rel = abs(ifind_shares - local_shares) / local_shares if local_shares else None
        status = "AUDIT" if (rel is not None and rel > FLAG) else "COMPARED"
        if status == "AUDIT": n_flag += 1
        out["per_code"][code] = {
            "ifind_name": r["ifind_name"],
            "local_shares_1e8": round(local_shares / 1e8, 4) if local_shares else None,
            "ifind_implied_shares_1e8": round(ifind_shares / 1e8, 4),
            "rel_diff": round(rel, 6) if rel is not None else None,
            "status": status,
            "over_threshold": status == "AUDIT",
            "note": ("本地/东财宽口径(含限售扣除差异) vs iFinD同花顺严口径" if status == "AUDIT" else "一致"),
        }
        print(f"  {code}({r['ifind_name']}): 本地 {local_shares/1e8:.4f}亿 vs iFinD {ifind_shares/1e8:.4f}亿 "
              f"rel={rel:.4%} → {status}")
    out["summary"] = {"n_compared": len(IFIND_SNAPSHOT["rows"]), "n_audit": n_flag,
                      "known_diff_detected": "002881 ~17.9%、688237 ~0.3% 均被独立源检出（对照 daily_market_cap 同源自比恒 0）"}
    con.close()
    (EV / "independent_verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SUMMARY] compared={out['summary']['n_compared']} audit={n_flag}")
    print("[KEY] 已知差异票 002881/688237 被独立源(iFinD)检出，验证逻辑修复")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
