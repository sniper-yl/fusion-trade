"""SL-AR-044 literature citation verification via Crossref REST API (read-only web)."""
import json
import urllib.parse
import urllib.request

QUERIES = [
    "Maxing out Stocks as lotteries and the cross-section of expected returns Bali Cakici Whitelaw",
    "All that glitters The effect of attention and news on the buying behavior of individual and institutional investors Barber Odean",
    "The cross-section of volatility and expected returns Ang Hodrick Xing Zhang",
    "Illiquidity and stock returns cross-section and time-series effects Amihud",
    "Evidence of predictable behavior of security returns Jegadeesh",
    "Digesting anomalies An investment approach Hou Xue Zhang",
    "Time series momentum Moskowitz Ooi Pedersen",
    "Predictable behavior profits and attention Seasholes Wu",
    "Daily price limits and destructive market behavior Chen Gao He Jiang Xiong",
    "Investor attention aggregate limit-hits and stock returns China",
    "Could increasing price limits reduce up limit herding Evidence from Chinas capital market reform",
    "The MAX effect Lottery stocks with price limits and limits to arbitrage",
    "Post-earnings-announcement drift Bernard Thomas",
    "The relation between earnings changes and stock returns Ball Brown",
    "Short-term reversal Chinese stock market growth-anchored Jiang Lao",
    "Stock Price Limit and Its Predictability in the Chinese Stock Market Liang Hu",
    "Overnight return reversal in the Chinese stock market Zhang Zhang Xue",
    "Changes in institutional ownership and stock returns China block trades",
    "Do institutions trade on information from block trades Bian Chan Shi",
    "Limited attention and the earnings announcement effect Hirshleifer Lim Teoh",
]

out = []
for q in QUERIES:
    url = "https://api.crossref.org/works?rows=2&query.bibliographic=" + urllib.parse.quote(q)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SL-AR-044/1.0 (citation-audit)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.load(r)
        items = []
        for it in d["message"]["items"]:
            items.append({
                "DOI": it.get("DOI"),
                "title": (it.get("title") or [""])[0],
                "author": [f"{a.get('family','')} {a.get('given','')}".strip() for a in (it.get("author") or [])[:4]],
                "container": (it.get("container-title") or [""])[0],
                "year": (it.get("published", {}).get("date-parts") or [[None]])[0][0],
                "type": it.get("type"),
                "score": it.get("score"),
            })
        out.append({"query": q, "http": 200, "items": items})
        print("OK", q[:60], "->", items[0]["DOI"] if items else "NONE", items[0]["title"][:70] if items else "", flush=True)
    except Exception as e:
        out.append({"query": q, "http": "ERR", "error": f"{type(e).__name__}: {e}"})
        print("ERR", q[:60], type(e).__name__, e, flush=True)

with open("虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/literature_crossref.json", "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
