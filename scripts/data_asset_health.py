#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据底座资产健康度检查（只读，零写入）。

设计：脚本只校验「物理一致性与漂移」，不推翻业务就绪度(status)。
- status 含义：ok=已具备合规 / warn=已有有缺口 / blocked=缺失或合规未过 / lock=待拍板
- 物理校验(measure_phys) 返回 present(物理数据是否在) 或 None(非机检项，无物理 anchor)

两类真问题会被标 ALERT：
  ① 登记 ok/warn 但物理缺失  -> 数据丢失
  ② 登记 blocked/lock 但物理源存在 -> 下载了没按手续入库（"下载≠可用"实证）

最后列出「缺口待补清单」(status in blocked/lock) = 项目真正还需要去获取的数据。

用法：python scripts/data_asset_health.py
"""
import sqlite3, glob, os, json, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "fusiontrader.db")
JSONP = os.path.join(ROOT, "data", "底座-数据资产台账.json")


def table_exists(conn, t):
    try:
        conn.execute(f"SELECT 1 FROM {t} LIMIT 1")
        return True
    except Exception:
        return False


def md5_table(conn, table):
    cur = conn.execute(f"SELECT * FROM {table}")
    h = hashlib.md5()
    for row in cur:
        h.update(repr(row).encode("utf-8", "ignore"))
    return h.hexdigest()


def measure_phys(a, conn):
    """返回 (present: bool|None, detail: str)。None = 非机检项。"""
    an = a.get("anchor") or {}
    kind = an.get("kind")
    if kind in (None, "none", "pending", "derived", "registry", "ledger",
                "sim_db", "doc", "schema", "probe"):
        return None, "非机检项(无物理anchor)"
    if kind == "rowcount":
        table = an["table"]
        col = an.get("col")
        if not table_exists(conn, table):
            return False, f"表 {table} 不存在"
        try:
            if col:
                cnt = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} IS NOT NULL").fetchone()[0]
            else:
                cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception as e:
            return False, f"查询失败:{e}"
        return (cnt > 0), f"实测 {cnt} 行 / 目标 {an.get('expected')}"
    if kind == "md5":
        table = an["table"]
        if not table_exists(conn, table):
            return False, f"表 {table} 不存在"
        try:
            m = md5_table(conn, table)
        except Exception as e:
            return False, f"md5失败:{e}"
        return True, f"md5匹配:{m == an.get('expected')}"
    if kind == "filecount":
        cnt = len(glob.glob(an["glob"]))
        return (cnt > 0), f"实测 {cnt} 文件"
    if kind == "file":
        ok = os.path.exists(an["path"])
        return ok, f"文件存在:{ok}"
    if kind == "tables":
        miss = [t for t in an["tables"] if not table_exists(conn, t)]
        return (not miss), f"缺失表:{miss or '无'}"
    return None, "未识别anchor类型"


def verdict_of(status, present):
    if present is None:
        return "非机检", "-"
    if present and status in ("ok", "warn"):
        return "PASS", "物理在,业务预期"
    if present and status in ("blocked", "lock"):
        return "ALERT", "物理源存在但未入库/未登记"
    if (not present) and status == "ok":
        return "ALERT", "登记ok但物理缺失"
    if (not present) and status == "warn":
        return "ALERT", "登记warn但物理缺失"
    return "缺项符合预期", "缺失(符合登记)"


def main():
    data = json.load(open(JSONP, encoding="utf-8"))
    conn = None
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    except Exception as e:
        print(f"[WARN] 生产库只读打开失败: {e}")

    rows, alerts, missing = [], [], []
    stat = {"PASS": 0, "ALERT": 0, "非机检": 0, "缺项符合预期": 0}
    n_ok = n_total = 0
    for a in data["assets"]:
        n_total += 1
        if a.get("status") == "ok":
            n_ok += 1
        present, detail = measure_phys(a, conn) if conn else (None, "库不可达")
        v, vnote = verdict_of(a.get("status"), present)
        stat[v] = stat.get(v, 0) + 1
        rows.append((a["data_id"], a.get("line_ownership", ""), a.get("status"), v, detail))
        if v == "ALERT":
            alerts.append((a["data_id"], a.get("name"), detail))
        if a.get("status") in ("blocked", "lock"):
            missing.append((a["data_id"], a.get("name"), a.get("line_ownership"),
                           a.get("register_no"), (a.get("anchor") or {}).get("note", "")))
    if conn:
        conn.close()

    print("=" * 100)
    print("数据底座资产健康度报告（只读扫描）")
    print(f"DB={DB}")
    print("=" * 100)
    print(f"{'DataID':14}{'归属':10}{'登记':10}{'校验':12} 说明")
    print("-" * 100)
    for r in rows:
        print(f"{r[0]:14}{r[1]:10}{r[2]:10}{r[3]:12}  {r[4]}")
    print("-" * 100)
    print(f"物理一致性：PASS={stat.get('PASS',0)}  ALERT={stat.get('ALERT',0)}  "
          f"非机检={stat.get('非机检',0)}  缺项符合预期={stat.get('缺项符合预期',0)}")
    print(f"业务就绪率(ok占比) = {n_ok}/{n_total} = {n_ok/n_total*100:.1f}%")

    print("\n>>> ALERT 明细（需人工关注）")
    if alerts:
        for d, name, det in alerts:
            print(f"  [!] {d} {name} :: {det}")
    else:
        print("  无")

    print("\n>>> 缺口待补清单（status=blocked/lock，即项目还需获取的数据）")
    for d, name, own, reg, note in missing:
        own_cn = {"strategic": "策略线独有", "system": "系统线独有", "dual": "双线共用"}.get(own, own)
        print(f"  - {d} [{own_cn}] {name} | 登记单={reg} | {note}")
    print("=" * 100)


if __name__ == "__main__":
    main()
