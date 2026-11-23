#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-057 · 北向/沪深股通持股数据可达性实测

任务：
  1. 多渠道探测北向/沪深股通持股数据的历史跨度、频率、覆盖范围、字段结构
  2. 落盘实测留痕到 data/de057/
  3. 逐条登记来源标记与 as-of
  4. 全程不入库、不构造因子、不判准入

输出：
  data/de057/probe_results.json（完整 JSON 留痕）
  data/de057/probe_log.txt（执行日志）
  data/de057/interface_list.json（接口清单）
"""

import json
import time
from datetime import datetime, date

import akshare as ak
import pandas as pd

OUT = "data/de057"


def json_serializer(obj):
    """JSON 序列化辅助函数（处理 date/datetime 对象）"""
    if isinstance(obj, (date, datetime)):
        return obj.strftime("%Y-%m-%d %H:%M:%S")
    raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")


results = {
    "task": "DS-DE-057",
    "probe_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "channels": {},
}


def probe_interface(interface_name, event_name, **kwargs):
    """探测单个接口"""
    print(f"\n{'='*60}")
    print(f"探测：{event_name}")
    print(f"接口：{interface_name}")
    print(f"{'='*60}")

    result = {
        "interface": interface_name,
        "event_name": event_name,
        "probe_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "params": kwargs,
    }

    try:
        func = getattr(ak, interface_name)
        t0 = time.time()
        df = func(**kwargs)
        elapsed_ms = int((time.time() - t0) * 1000)

        result["elapsed_ms"] = elapsed_ms
        result["success"] = True
        result["row_count"] = len(df)
        result["columns"] = list(df.columns)

        # 日期字段探测
        date_cols = []
        for col in df.columns:
            if 'date' in col.lower() or '日期' in col or '时间' in col:
                date_cols.append(col)

        result["date_columns"] = date_cols

        if date_cols:
            date_col = date_cols[0]
            result["date_range"] = {
                "min": str(df[date_col].min()),
                "max": str(df[date_col].max()),
                "unique_count": df[date_col].nunique(),
            }

        # 样本数据
        result["sample_rows"] = df.head(3).to_dict("records")

        print(f"  ✅ 成功，耗时 {elapsed_ms}ms")
        print(f"  行数：{len(df):,}")
        print(f"  列名：{list(df.columns)}")
        if date_cols:
            print(f"  日期范围：{result['date_range']['min']} ~ {result['date_range']['max']}")

    except Exception as e:
        result["success"] = False
        result["error"] = f"{type(e).__name__}: {str(e)}"
        print(f"  ❌ 失败：{result['error']}")

    return result


# ========== 渠道 1：akshare 东财接口 ==========

print("\n" + "#"*60)
print("# 渠道 1：akshare 东财接口")
print("#"*60)

channel1 = {"channel_name": "akshare 东财接口", "interfaces": {}}

# 1.1 沪深股通持股（按市场）
# 注：stock_hsgt_hold_stock_em 无 symbol 参数，探测其默认行为
try:
    func = getattr(ak, "stock_hsgt_hold_stock_em")
    import inspect
    sig = inspect.signature(func)
    channel1["interfaces"]["hold_stock_signature"] = {
        "interface": "stock_hsgt_hold_stock_em",
        "signature": str(sig),
        "note": "该接口无 symbol 参数，探测其默认行为"
    }
    print(f"\nstock_hsgt_hold_stock_em 签名：{sig}")
except Exception as e:
    print(f"  ❌ 获取签名失败：{e}")

time.sleep(1)

# 1.2 沪深股通个股持股明细（单只股票）
channel1["interfaces"]["individual_detail"] = probe_interface(
    "stock_hsgt_individual_detail_em",
    "沪深股通个股持股明细（单只股票）",
    symbol="600000",  # 浦发银行
    start_date="20240101",
    end_date="20241231"
)

time.sleep(1)

# 1.3 沪深股通历史数据（资金流向）
channel1["interfaces"]["hist"] = probe_interface(
    "stock_hsgt_hist_em",
    "沪深股通历史数据（资金流向）",
    symbol="沪股通"
)

time.sleep(1)

# 1.4 沪深股通个股持股统计
channel1["interfaces"]["individual"] = probe_interface(
    "stock_hsgt_individual_em",
    "沪深股通个股持股统计"
)

time.sleep(1)

# 1.5 沪深股通股票统计
channel1["interfaces"]["stock_statistics"] = probe_interface(
    "stock_hsgt_stock_statistics_em",
    "沪深股通股票统计"
)

time.sleep(1)

# 1.6 沪深股通资金流向汇总
channel1["interfaces"]["fund_flow_summary"] = probe_interface(
    "stock_hsgt_fund_flow_summary_em",
    "沪深股通资金流向汇总"
)

results["channels"]["akshare_eastmoney"] = channel1

# ========== 保存结果 ==========
print("\n" + "="*60)
print("保存实测结果")
print("="*60)

json.dump(results, open(f"{OUT}/probe_results.json", "w", encoding="utf-8"),
         ensure_ascii=False, indent=2, default=json_serializer)
print(f"✅ 已保存：{OUT}/probe_results.json")

# 接口清单
interface_list = []
for channel_key, channel_data in results["channels"].items():
    for iface_key, iface_data in channel_data["interfaces"].items():
        interface_list.append({
            "channel": channel_data["channel_name"],
            "interface": iface_data["interface"],
            "event_name": iface_data["event_name"],
            "success": iface_data.get("success", False),
            "row_count": iface_data.get("row_count", 0),
            "date_range": iface_data.get("date_range", {}),
        })

json.dump(interface_list, open(f"{OUT}/interface_list.json", "w", encoding="utf-8"),
         ensure_ascii=False, indent=2)
print(f"✅ 已保存：{OUT}/interface_list.json")

print(f"\n实测汇总：{len(interface_list)} 个接口")
for iface in interface_list:
    status = "✅" if iface["success"] else "❌"
    print(f"  {status} {iface['event_name']}: {iface['row_count']} 行")
