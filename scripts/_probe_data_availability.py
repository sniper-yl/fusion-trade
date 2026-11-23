# -*- coding: utf-8 -*-
"""阶段2 · 章程 §五 数据可得性探针（守门人，2026-11-08，纯只读）

只读边界：
  - 仅向外发 HTTP GET，取真实返回的最早/最晚日期；
  - 不写生产库、不改 src、不落任何行情数据到本地磁盘；
  - 仅把「探针结果」写成 data/probe_data_availability.json 作为证据（非生产数据）。

回答两个数字：
  ① 历史分钟数据能否补到 >= 2 年、代价如何；
  ② 外部候选数据能给多少年历史、有没有第二家完全独立的源（AD-023 A 类互验）。

上游 URL 由 akshare 1.18.97 源码实证（非推测），见 SOURCE_MAP。
"""
import warnings
warnings.filterwarnings("ignore")
import socket
socket.setdefaulttimeout(20)
import requests
requests.Session.trust_env = False  # 绕开系统代理，直连（项目既有结论）

import json
import os
import time
import akshare as ak

OUT = "data/probe_data_availability.json"

# 上游归属（读 akshare 源码 URL 实证，用于 AD-023 独立性判定）
SOURCE_MAP = {
    "东财·分钟K线": "push2his.eastmoney.com/api/qt/stock/{trends2,kline}/get",
    "东财·个股资金流": "push2his.eastmoney.com / push2.eastmoney.com",
    "东财·龙虎榜": "datacenter-web.eastmoney.com / data.eastmoney.com",
    "深交所官网·融资融券": "www.szse.cn/api/report/ShowReport",
    "上交所官网·融资融券": "query.sse.com.cn/marketdata/tradedata/queryMargin.do",
    "新浪·分钟线": "quotes.sina.cn / hq.sinajs.cn（若接口存在，需实测确认）",
    "腾讯·日线": "web.ifzq.gtimg.cn（若接口存在，需实测确认）",
}


def run(name, fn, source, note="", date_col=None):
    t0 = time.time()
    rec = {"name": name, "source": source, "note": note}
    try:
        df = fn()
        rec["elapsed_s"] = round(time.time() - t0, 2)
        if df is None or len(df) == 0:
            rec.update(status="ok_empty", rows=0, first=None, last=None)
        else:
            # 若指定日期列，用全列 min/max（避免把「序号」当成日期）
            if date_col and date_col in df.columns:
                rec.update(
                    status="ok", rows=int(len(df)),
                    cols=[str(c) for c in df.columns][:20],
                    first=str(df[date_col].min()), last=str(df[date_col].max()),
                    date_col=date_col,
                )
            else:
                c0 = df.columns[0]
                rec.update(
                    status="ok", rows=int(len(df)),
                    cols=[str(c) for c in df.columns][:20],
                    first=str(df.iloc[0][c0]), last=str(df.iloc[-1][c0]),
                )
    except Exception as e:
        rec.update(
            status="fail",
            elapsed_s=round(time.time() - t0, 2),
            error=f"{type(e).__name__}: {str(e)[:220]}",
        )
    print(
        f"[{rec['status']:8s}] {name:30s} rows={str(rec.get('rows','-')):>7s} "
        f"first={str(rec.get('first','-')):20s} last={str(rec.get('last','-')):20s} "
        f"{rec['elapsed_s']}s {rec.get('error','')[:70]}",
        flush=True,
    )
    return rec


def main():
    print("akshare 版本:", getattr(ak, "__version__", "?"), flush=True)
    print("=== 纯只读探针开始 ===", flush=True)
    results = []

    # ① 历史分钟数据可得性（东财 kline，beg=0 全历史）
    for period, label in [("5", "东财5分钟"), ("15", "东财15分钟"), ("60", "东财60分钟")]:
        results.append(run(
            f"min_{period}",
            lambda p=period: ak.stock_zh_a_hist_min_em(
                symbol="000001", period=p,
                start_date="1979-09-01 09:30:00", end_date="2222-01-01 15:00:00",
                adjust="",
            ),
            SOURCE_MAP["东财·分钟K线"], f"{label}，取平安银行，全历史请求",
        ))

    # 1 分钟（trends2，ndays=5 固定）
    results.append(run(
        "min_1",
        lambda: ak.stock_zh_a_hist_min_em(
            symbol="000001", period="1",
            start_date="1979-09-01 09:30:00", end_date="2222-01-01 15:00:00",
            adjust="",
        ),
        SOURCE_MAP["东财·分钟K线"], "东财1分钟（源码 ndays=5 固定）",
    ))

    # ② 外部新数据族：历史跨度
    results.append(run(
        "fund_flow_one",
        lambda: ak.stock_individual_fund_flow(stock="000001", market="sz"),
        SOURCE_MAP["东财·个股资金流"], "个股资金流，单票全历史",
    ))
    for sd, ed, tag in [("20030101", "20031231", "2003"), ("20050101", "20051231", "2005"), ("20200101", "20201231", "2020")]:
        results.append(run(
            f"lhb_{tag}",
            lambda s=sd, e=ed: ak.stock_lhb_detail_em(start_date=s, end_date=e),
            SOURCE_MAP["东财·龙虎榜"], f"龙虎榜 {tag} 年区间", date_col="上榜日",
        ))
    for d, tag in [("20150105", "2015"), ("20200102", "2020"), ("20241101", "2024")]:
        results.append(run(
            f"margin_szse_{tag}",
            lambda x=d: ak.stock_margin_detail_szse(date=x),
            SOURCE_MAP["深交所官网·融资融券"], f"深交所融资融券 {tag} 日期",
        ))
        results.append(run(
            f"margin_sse_{tag}",
            lambda x=d: ak.stock_margin_detail_sse(date=x),
            SOURCE_MAP["上交所官网·融资融券"], f"上交所融资融券 {tag} 日期",
        ))

    # ③ 第二家独立源（分钟线 / 日线）
    if hasattr(ak, "stock_zh_a_minute"):
        results.append(run(
            "sina_min5",
            lambda: ak.stock_zh_a_minute(symbol="sh600000", period="5", adjust=""),
            SOURCE_MAP["新浪·分钟线"], "新浪5分钟线（潜在独立源）",
        ))
    else:
        results.append({"name": "sina_min5", "status": "absent",
                        "note": "akshare 1.18.97 无此接口"})
        print("[absent ] sina_min5", flush=True)

    if hasattr(ak, "stock_zh_a_hist_tx"):
        results.append(run(
            "tx_daily",
            lambda: ak.stock_zh_a_hist_tx(
                symbol="sh600000", start_date="19900101", end_date="20261108", adjust=""),
            SOURCE_MAP["腾讯·日线"], "腾讯日线（潜在独立源）",
        ))
    else:
        results.append({"name": "tx_daily", "status": "absent",
                        "note": "akshare 1.18.97 无此接口"})
        print("[absent ] tx_daily", flush=True)

    payload = {
        "probe": "阶段2 章程§五 数据可得性探针",
        "date": "2026-11-08",
        "readonly": True,
        "akshare_version": getattr(ak, "__version__", "?"),
        "source_map": SOURCE_MAP,
        "results": results,
    }
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("=== 探针结果已写入", OUT, "===", flush=True)


if __name__ == "__main__":
    main()
