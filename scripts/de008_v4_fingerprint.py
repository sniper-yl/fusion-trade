#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""逐表流式指纹（行数 + md5）。全表 or 指定表。可独立复跑。

用法:
  python scripts/de008_v4_fingerprint.py --db data/fusiontrader.db --out data/de008_v4/fingerprint_before.json
"""
import argparse
import datetime
import hashlib
import json
import sqlite3
from pathlib import Path


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def fingerprint(db_path, only=None):
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    if only:
        tabs = [t for t in tabs if t in set(only)]
    out = {"as_of": _now(), "db": str(db_path), "n_tables": len(tabs), "tables": {}}
    for t in tabs:
        cols = [d[1] for d in con.execute(f"PRAGMA table_info({t})")]
        h = hashlib.md5()
        n = 0
        cur = con.execute(f"SELECT * FROM {t}")
        while True:
            rows = cur.fetchmany(50000)
            if not rows:
                break
            for r in rows:
                h.update(("\x1f".join("" if v is None else str(v) for v in r) + "\x1e")
                         .encode("utf-8", "replace"))
                n += 1
        out["tables"][t] = {"rows": n, "md5": h.hexdigest(), "ncols": len(cols)}
    con.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*", default=None, help="只取这些表（默认全表）")
    a = ap.parse_args()
    fp = fingerprint(a.db, only=a.only)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(fp, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[fp] as_of=%s n_tables=%d -> %s" % (fp["as_of"], fp["n_tables"], a.out))


if __name__ == "__main__":
    main()
