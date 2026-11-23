#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-055 · 事件流族可达性实测（退回整改版）

任务：对分析师一致预期、大宗交易、股东增减持等事件流做只读可达性实测
输出：data/de055/probe_results.json（可复跑留痕）

整改重点：
1. ✅ 落盘可复跑（脚本 + JSON + 命令输出）
2. ✅ 更正大宗交易口径（东财大宗交易真实接口，非两融 RPTA_WEB_RZRQ_GGMX）
3. ✅ 单源标注（禁写「双源交叉验证通过」）
"""

import json
import requests
import time
from datetime import datetime

OUT = "data/de055/probe_results.json"

# 东财数据中心 API 基础 URL
BASE_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://data.eastmoney.com/",
}

results = {
    "task": "DS-DE-055",
    "probe_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "events": {},
}


def probe_eastmoney_api(report_name, event_name, test_params=None):
    """
    探测东财数据中心 API
    返回：实测结果 dict
    """
    print(f"\n{'='*60}")
    print(f"探测：{event_name}")
    print(f"接口：{report_name}")
    print(f"{'='*60}")

    result = {
        "report_name": report_name,
        "event_name": event_name,
        "test_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    try:
        # 默认测试参数
        if test_params is None:
            test_params = {
                "reportName": report_name,
                "columns": "ALL",
                "pageSize": 5,
                "pageNumber": 1,
                "source": "WEB",
                "client": "WEB",
            }

        t0 = time.time()
        response = requests.get(BASE_URL, params=test_params, headers=HEADERS, timeout=15)
        elapsed_ms = int((time.time() - t0) * 1000)

        result["http_status"] = response.status_code
        result["elapsed_ms"] = elapsed_ms
        result["request_url"] = response.url

        if response.status_code == 200:
            data = response.json()

            if data.get("result") and data["result"].get("data"):
                rows = data["result"]["data"]
                result["success"] = True
                result["row_count_page1"] = len(rows)
                result["total_count"] = data["result"].get("count", 0)
                result["pages"] = data["result"].get("pages", 0)

                # 取第一条记录的所有字段
                if rows:
                    result["fields"] = list(rows[0].keys())
                    result["sample_row"] = rows[0]

                    # 尝试找日期字段
                    date_fields = [f for f in result["fields"] if "DATE" in f.upper() or "date" in f.lower()]
                    result["date_fields"] = date_fields

                    print(f"  ✅ HTTP {response.status_code}，第 1 页 {len(rows)} 行，总计 {result['total_count']} 行")
                    print(f"  字段数：{len(result['fields'])}")
                    print(f"  日期字段：{date_fields}")
                    print(f"  样本：{list(rows[0].items())[:5]}...")
                else:
                    result["success"] = False
                    result["error"] = "返回数据为空"
                    print(f"  ❌ 返回数据为空")
            else:
                result["success"] = False
                result["error"] = data.get("message", "未知错误")
                print(f"  ❌ API 返回失败：{result['error']}")
        else:
            result["success"] = False
            result["error"] = f"HTTP {response.status_code}"
            print(f"  ❌ HTTP {response.status_code}")

    except Exception as e:
        result["success"] = False
        result["error"] = f"{type(e).__name__}: {str(e)}"
        print(f"  ❌ 异常：{result['error']}")

    return result


# ========== 1. 分析师一致预期 ==========
print("\n" + "#"*60)
print("# 1. 分析师一致预期")
print("#"*60)

# 东财盈利预测接口（分析师一致预期）
# 排序列改为 RATING_ORG_NUM（机构评级数量）
results["events"]["analyst_consensus"] = probe_eastmoney_api(
    report_name="RPT_WEB_RESPREDICT",
    event_name="分析师一致预期（盈利预测）",
    test_params={
        "reportName": "RPT_WEB_RESPREDICT",
        "columns": "WEB_RESPREDICT",  # 指定列名
        "pageSize": 500,
        "pageNumber": 1,
        "sortColumns": "RATING_ORG_NUM",  # 正确的排序列
        "sortTypes": "-1",
        "source": "WEB",
        "client": "WEB",
    }
)

time.sleep(1)

# ========== 2. 大宗交易（更正：使用真实大宗交易接口）==========
print("\n" + "#"*60)
print("# 2. 大宗交易（更正口径）")
print("#"*60)
print("注：前次交付错用 RPTA_WEB_RZRQ_GGMX（两融接口），现更正为东财大宗交易专用接口")

# 东财大宗交易接口（真实接口名：RPT_DATA_BLOCKTRADE）
results["events"]["block_trade"] = probe_eastmoney_api(
    report_name="RPT_DATA_BLOCKTRADE",
    event_name="大宗交易（东财专用接口）",
    test_params={
        "reportName": "RPT_DATA_BLOCKTRADE",
        "columns": "TRADE_DATE,SECURITY_CODE,SECURITY_NAME_ABBR,CLOSE_PRICE,DEAL_PRICE,PREMIUM_RATIO,DEAL_VOLUME,DEAL_AMT,BUYER_NAME,SELLER_NAME",
        "filter": '(TRADE_DATE=\'2024-01-15\')',  # 测试某交易日
        "pageSize": 5,
        "pageNumber": 1,
        "sortColumns": "TRADE_DATE",
        "sortTypes": "-1",
        "source": "WEB",
        "client": "WEB",
    }
)

time.sleep(1)

# ========== 3. 股东增减持 ==========
print("\n" + "#"*60)
print("# 3. 股东增减持")
print("#"*60)

# 东财股东增减持接口（真实接口名：RPT_HOLDERS_BASIC_INFO）
results["events"]["shareholder_change"] = probe_eastmoney_api(
    report_name="RPT_HOLDERS_BASIC_INFO",
    event_name="股东增减持（股东持股变动）",
    test_params={
        "reportName": "RPT_HOLDERS_BASIC_INFO",
        "columns": "ALL",
        "filter": "(END_DATE='2024-12-31')",  # 测试某报告期
        "pageSize": 5,
        "pageNumber": 1,
        "sortColumns": "HOLDER_NUM,HOLDER_NEW",
        "sortTypes": "-1,-1",
        "source": "WEB",
        "client": "WEB",
    }
)

# ========== 保存结果 ==========
print("\n" + "="*60)
print("保存实测结果")
print("="*60)

json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"✅ 已保存：{OUT}")
print(f"\n实测汇总：")
for event_key, event_data in results["events"].items():
    status = "✅" if event_data.get("success") else "❌"
    print(f"  {status} {event_data['event_name']}: HTTP {event_data.get('http_status', 'N/A')}, "
          f"总计 {event_data.get('total_count', 0)} 行")
