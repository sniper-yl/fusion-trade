"""计算 sqlite 库逐表指纹（行数 + 内容 md5），用于全量测试前后零污染核验。

用法:
    python scripts/db_fingerprint.py data/fusiontrader_slim.db > /tmp/before.json
    ... 跑测试 ...
    python scripts/db_fingerprint.py data/fusiontrader_slim.db > /tmp/after.json
    diff /tmp/before.json /tmp/after.json   # 无输出 = 零污染
"""
import sys
import json
import sqlite3
import hashlib


def fingerprint(db_path):
    conn = sqlite3.connect(db_path)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]
    out = {}
    for t in tables:
        rows = conn.execute(f'SELECT * FROM "{t}"').fetchall()
        h = hashlib.md5()
        for row in rows:
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
        out[t] = {"rows": len(rows), "md5": h.hexdigest()}
    conn.close()
    return out


if __name__ == "__main__":
    db = sys.argv[1] if len(sys.argv) > 1 else "data/fusiontrader_slim.db"
    print(json.dumps(fingerprint(db), indent=2, sort_keys=True, ensure_ascii=False))
