# -*- coding: utf-8 -*-
"""SL-DE-116 返工 v2 · DA-CMN-06 流通市值抽查源改 NeoData MCP

返工要求：抽查对比源 腾讯财经 → mcp__neodata__market_cap；口径改为直接比
  NeoData circulating_shares vs 本地反推流通股本。

抽样：当期 universe_snapshot 流通市值升序三等分各档等距取 12 只（确定性非随机）。
NeoData 流通股本：会话内 mcp__neodata__market_cap 实查（A 类可用性 B 类/疑同源，裁定 Q2），
  快照 as-of 2026-11-21 20:02:21 落 JSON（凭证不落盘）。
本地反推流通股本：daily_market_cap.circulating_mv ÷ stock_daily.close（主源口径）。
阈值 0.1% 硬编码；AUDIT 如实；禁造数；禁写「双源交叉验证通过」（PM-088）。
留痕：data/slde116/spotcheck/spotcheck_v2_neodata_<ts>.json
"""
import json, sqlite3, os
from pathlib import Path
from datetime import datetime

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde116" / "spotcheck"
WORK.mkdir(parents=True, exist_ok=True)
FLAG = 0.001
SRC_MAIN = "local_daily_market_cap_em_component"
SRC_EXT = "neodata_mcp_market_cap"

# NeoData MCP 实查快照（as-of 2026-11-21 20:02:21，会话内 connector；code -> circulating_shares）
NEODATA = {
    "001400.SZ": 32214000, "300421.SZ": 233402947, "603035.SH": 366347080,
    "002540.SZ": 858201358, "688237.SH": 89962169, "002951.SZ": 401121894,
    "300997.SZ": 394591347, "600780.SH": 1146502523, "002881.SZ": 183634560,
    "002975.SZ": 138235182, "603118.SH": 787276406, "300738.SZ": 984926069,
}
NEODATA_ASOF = "2026-11-21 20:02:21"

def pick_universe(cur):
    d = cur.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
    u = cur.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    rows = cur.execute("SELECT p.code,m.circulating_mv FROM universe_snapshot p "
                       "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
                       "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL AND m.circulating_mv>0 "
                       "ORDER BY m.circulating_mv", (d, u)).fetchall()
    n = len(rows); picks=[]; seen=set()
    for ti,tier in enumerate(["small","mid","large"]):
        seg=rows[ti*n//3:(ti+1)*n//3]; step=max(1,len(seg)//4); c=0
        for i in range(0,len(seg),step):
            code,mv=seg[i]
            if code in seen: continue
            seen.add(code);c+=1;picks.append({"code":code,"tier":tier,"mv_local_1e8":round(mv/1e8,3)})
            if c>=4: break
    return picks,d,u

def main():
    ts=datetime.now().strftime("%Y%m%d_%H%M%S")
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    picks,d,u=pick_universe(cur)
    report={"task":"SL-DE-116 返工v2 · DA-CMN-06 抽查源改 NeoData MCP（流通股本直接比对）",
            "ts":ts,"main_source":{"name":SRC_MAIN,"table":"daily_market_cap.circulating_mv / stock_daily.close"},
            "external_source":{"name":SRC_EXT,"tool":"mcp__neodata__market_cap","asof":NEODATA_ASOF,
                "independence":"裁定Q2: NeoData 疑同源/仅B类可用性（底层含东财系），非A类独立；抽查≠双源互验"},
            "caliber":"直接比 NeoData circulating_shares vs 本地反推流通股本(daily_market_cap.circulating_mv÷close)",
            "threshold":FLAG,"selection":{"rule":"当期交易池流通市值升序三等分各档等距取(确定性非随机)",
                "universe_date":u,"main_as_of":d,"n":len(picks)},
            "per_code":{},"summary":{"compared":0,"audit":0,"not_run":0,"errors":0},
            "pm088_declaration":"东财主源+NeoData独立源抽查，非双源互验，禁写「双源交叉验证通过」"}
    audits=[]
    for p in picks:
        code=p["code"]; mkt,plain=code.split("."); nd_code=f"{plain}.{mkt.upper()}"
        row=cur.execute("SELECT m.circulating_mv,(SELECT close FROM stock_daily s WHERE s.code=m.code AND s.trade_date=m.trade_date) "
                        "FROM daily_market_cap m WHERE m.code=? AND m.trade_date=?", (code,d)).fetchone()
        if not row or row[0] is None or row[1] is None:
            report["per_code"][code]={"status":"NOT_RUN","reason":"主源流通市值/close NULL","tier":p["tier"]}
            report["summary"]["not_run"]+=1; continue
        mv,cl=row; local_shares=mv/cl
        if nd_code not in NEODATA:
            report["per_code"][code]={"status":"NOT_RUN","reason":"NeoData 未返回","tier":p["tier"]}
            report["summary"]["not_run"]+=1; continue
        ext_shares=NEODATA[nd_code]
        rel=abs(ext_shares-local_shares)/local_shares
        status="AUDIT" if rel>FLAG else "COMPARED"
        report["per_code"][code]={"status":status,"tier":p["tier"],
            "local_shares_1e8":round(local_shares/1e8,4),"neodata_shares_1e8":round(ext_shares/1e8,4),
            "rel_diff":round(rel,6),"over_threshold":rel>FLAG,
            "review_direction":("限售扣除口径分歧(本地/东财宽 vs NeoData严),对照巨潮/公告核实" if status=="AUDIT" else None)}
        report["summary"]["audit" if status=="AUDIT" else "compared"]+=1
        if status=="AUDIT":
            audits.append({"code":code,"local_shares_1e8":round(local_shares/1e8,4),
                "neodata_shares_1e8":round(ext_shares/1e8,4),"rel_diff":round(rel,6),
                "review_direction":report["per_code"][code]["review_direction"]})
        print(f"  {code}({p['tier']}): 本地 {local_shares/1e8:.4f}亿 vs NeoData {ext_shares/1e8:.4f}亿 rel={rel:.4%} → {status}")
    report["summary"]["total_codes"]=len(picks)
    con.close()
    if audits:
        report["audit_items"]=audits
        report["alert"]=f"AUDIT {len(audits)} 项差异>0.1%，人工按留痕复核"
    out=WORK/f"spotcheck_v2_neodata_{ts}.json"
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"[SUMMARY] {json.dumps(report['summary'],ensure_ascii=False)}")
    print(f"[DONE] {out}")

if __name__=="__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__))+"/..")
    main()
