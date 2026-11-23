#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-088 交付件覆盖度统计（只读 mode=ro）"""
import sqlite3

conn = sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)
T = "stock_yjyg_report"

print("=== SL-DE-088 覆盖度统计 ===")
print("总行数:", conn.execute(f"SELECT COUNT(*) FROM {T}").fetchone()[0])
print("票数(DISTINCT code):", conn.execute(f"SELECT COUNT(DISTINCT code) FROM {T}").fetchone()[0])
print("报告期数:", conn.execute(f"SELECT COUNT(DISTINCT report_period) FROM {T}").fetchone()[0])
print("报告期范围:", conn.execute(f"SELECT MIN(report_period),MAX(report_period) FROM {T}").fetchone())
print("announce_date 范围:", conn.execute(f"SELECT MIN(announce_date),MAX(announce_date) FROM {T}").fetchone())

print("\n=== 抽样对照 registry 探测值 (20081231=918 / 20241231=7448) ===")
for p in ["20081231", "20241231"]:
    c = conn.execute(f"SELECT COUNT(*) FROM {T} WHERE report_period=?", (p,)).fetchone()[0]
    print(f"  {p}: {c} 行")

print("\n=== 必填/红线列非空终态 ===")
for c in ["code", "name", "report_period", "announce_date", "vendor", "source_tag", "as_of", "level_tag"]:
    tot = conn.execute(f"SELECT COUNT(*) FROM {T}").fetchone()[0]
    nn = conn.execute(f"SELECT COUNT(*) FROM {T} WHERE {c} IS NOT NULL AND {c} != ''").fetchone()[0]
    print(f"  {c}: {nn}/{tot} ({nn/tot*100:.2f}%)")

print("\n=== 前缀分布 ===")
for pre in ["sh.", "sz.", "bj."]:
    print(f"  {pre}: {conn.execute(f'SELECT COUNT(*) FROM {T} WHERE code LIKE ?', (pre + '%',)).fetchone()[0]}")
bare = conn.execute(
    f"SELECT COUNT(*) FROM {T} WHERE code NOT LIKE 'sh.%' AND code NOT LIKE 'sz.%' AND code NOT LIKE 'bj.%'"
).fetchone()[0]
print(f"  裸代码(应=0): {bare}")

print("\n=== 多版本统计 (同 code,report_period 多 announce_date) ===")
multi = conn.execute(
    f"SELECT COUNT(*) FROM (SELECT code,report_period FROM {T} GROUP BY code,report_period HAVING COUNT(DISTINCT announce_date)>1)"
).fetchone()[0]
print("  多版本(code,report_period)组合数:", multi)
maxver = conn.execute(
    f"SELECT MAX(cnt) FROM (SELECT COUNT(DISTINCT announce_date) cnt FROM {T} GROUP BY code,report_period)"
).fetchone()[0]
print("  单组合最多版本数:", maxver)

print("\n=== 声明值字段非空(供参考, 可空) ===")
for c in ["forecast_value", "change_pct"]:
    tot = conn.execute(f"SELECT COUNT(*) FROM {T}").fetchone()[0]
    nn = conn.execute(f"SELECT COUNT(*) FROM {T} WHERE {c} IS NOT NULL").fetchone()[0]
    print(f"  {c}: {nn}/{tot} ({nn/tot*100:.2f}%)")

conn.close()