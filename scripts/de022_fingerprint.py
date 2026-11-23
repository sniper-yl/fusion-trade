# -*- coding: utf-8 -*-
"""DS-DE-022 · 逐表行数 + md5 指纹（与 scripts/db_fingerprint.py 同款算法，只读）。

用法: python scripts/de022_fingerprint.py <db_path> <out_json>
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path


def fingerprint(db_path):
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


if __name__ == "__main__":
    db, out = sys.argv[1], sys.argv[2]
    fp = fingerprint(db)
    Path(out).write_text(json.dumps(fp, indent=2, sort_keys=True, ensure_ascii=False),
                         encoding="utf-8")
    print(f"fingerprint: {len(fp)} tables -> {out}")
