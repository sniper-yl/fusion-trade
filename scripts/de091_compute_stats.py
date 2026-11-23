#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-091 · 盘中延迟基线四统计量计算（数据工程）

输入：data/de091/samples.json（盘中轮询样本，由采样时逐条落盘）
输出：data/de091/stats.json（四统计量 min/median/P95/max + sample_count）
       data/de091/timestamp_table.csv（时间戳对照表）

口径诚实（红线 §三-2）：
- 平台 query_time = 数据平台响应打点时刻，≠ 交易所原始 tick 时刻
- 本脚本算的是「本地壁钟收包时刻 − 平台 query_time」= 平台响应/数据新鲜度口径
- 不得冒充交易所级 L1 延迟；是否达标由架构/守门人裁定
"""
import json
import statistics
from datetime import datetime, timezone, timedelta
from pathlib import Path

CST = timezone(timedelta(hours=8))
D = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de091")
SAMPLES = D / "samples.json"


def parse_dt(s):
    """解析 'YYYY-MM-DD HH:MM:SS' -> datetime(CST)"""
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST)


def main():
    if not SAMPLES.exists():
        print("❌ samples.json 不存在，先盘中采样")
        return 1
    data = json.loads(SAMPLES.read_text(encoding="utf-8"))
    samples = data.get("samples", [])
    valid = [s for s in samples if s.get("query_time") and s.get("local_recv_time")]

    print(f"=== DS-DE-091 延迟四统计量 ===")
    print(f"总采样次数: {len(samples)}")
    print(f"有效样本(query_time+local_recv 齐全): {len(valid)}")

    if not valid:
        print("❌ 零有效样本")
        (D / "stats.json").write_text(json.dumps({
            "sample_count": 0, "status": "ZERO_SAMPLE",
            "note": "零有效样本，延迟测量未完成",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return 2

    # 延迟 = 本地壁钟收包时刻 − 平台 query_time（秒）
    delays = []
    rows = []
    for s in valid:
        qt = parse_dt(s["query_time"])
        lr = parse_dt(s["local_recv_time"])
        d = (lr - qt).total_seconds()
        delays.append(d)
        rows.append({
            "seq": s.get("seq"),
            "query_time": s["query_time"],
            "local_recv_time": s["local_recv_time"],
            "market_status": s.get("market_status"),
            "latest_m1": s.get("latest_m1"),
            "delay_sec": round(d, 3),
        })

    delays_sorted = sorted(delays)
    n = len(delays)
    p95_idx = min(int(round(0.95 * n)) - 1, n - 1)

    stats = {
        "sample_count": n,
        "status": "OK",
        "delay_sec": {
            "min": round(min(delays), 3),
            "median": round(statistics.median(delays), 3),
            "P95": round(delays_sorted[p95_idx], 3),
            "max": round(max(delays), 3),
            "mean": round(statistics.mean(delays), 3),
        },
        "metric_definition": "delay_sec = 本地壁钟收包时刻(local_recv_time) − 平台query_time；单位秒",
        "caliber_warning": (
            "平台 query_time 是数据平台响应打点时刻，非交易所原始 tick 时刻。"
            "本统计量为『平台响应延迟/数据新鲜度』口径，不得冒充交易所级 L1 延迟。"
            "口径是否可作 DA-SYS-05 解锁依据由架构/守门人裁定。"
        ),
        "sampling_window": {
            "first_query_time": valid[0]["query_time"],
            "last_query_time": valid[-1]["query_time"],
        },
        "market_status_distribution": {},
    }
    for s in valid:
        ms = s.get("market_status", "unknown")
        stats["market_status_distribution"][ms] = stats["market_status_distribution"].get(ms, 0) + 1

    (D / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    # 时间戳对照表 CSV
    import csv
    with open(D / "timestamp_table.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["seq", "query_time", "local_recv_time",
                                          "market_status", "latest_m1", "delay_sec"])
        w.writeheader()
        w.writerows(rows)

    print(f"\n四统计量（平台响应/数据新鲜度口径，秒）:")
    print(f"  min    = {stats['delay_sec']['min']}")
    print(f"  median = {stats['delay_sec']['median']}")
    print(f"  P95    = {stats['delay_sec']['P95']}")
    print(f"  max    = {stats['delay_sec']['max']}")
    print(f"  mean   = {stats['delay_sec']['mean']}")
    print(f"  sample_count = {n}")
    print(f"\n市场状态分布: {stats['market_status_distribution']}")
    print(f"采样窗口: {stats['sampling_window']['first_query_time']} ~ {stats['sampling_window']['last_query_time']}")
    print(f"\n✅ stats.json + timestamp_table.csv 已写")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())