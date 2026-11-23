"""DS-DE-049 · 六步安全协议写库（sz.000693 2006 段扩窗补源，1 行）。

复用 de048 已加固口径：SQLite 在线 backup API（避开 WAL 锁）+ scratch 清理非致命。
只碰 stock_st_period 一张表。
"""
import datetime as dt
import hashlib
import json
import pathlib
import sqlite3
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/de049"
DB = ROOT / "data/fusiontrader.db"
CN_TZ = dt.timezone(dt.timedelta(hours=8))
TARGET = "stock_st_period"


def log(m):
    print(f"[{dt.datetime.now(CN_TZ).strftime('%H:%M:%S')}] {m}", flush=True)


def tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'") if r[0] != "sqlite_sequence"]


def fp(c):
    d = {"n_tables": 0, "tables": {}}
    for t in tables(c):
        n = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        ent = {"rows": n}
        if t == TARGET:
            h = hashlib.md5()
            for row in c.execute(f'SELECT * FROM "{t}" ORDER BY rowid'):
                h.update(repr(tuple(row)).encode("utf-8", "ignore"))
            ent["content_md5"] = h.hexdigest()
        d["tables"][t] = ent
        d["n_tables"] += 1
    return d


def online_backup(dst_path):
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dst = sqlite3.connect(dst_path)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()


def main():
    plan = json.load(open(OUT / "write_plan_de049.json", encoding="utf-8"))
    log(f"写入计划 {len(plan)} 行；目标表 {TARGET}")
    tag = "de049"
    run_id = uuid.uuid4().hex[:8]
    ts = dt.datetime.now(CN_TZ).strftime("%Y%m%d_%H%M%S")

    # ① 备份（在线一致）
    bdir = ROOT / f"data/backup_{tag}"
    bdir.mkdir(parents=True, exist_ok=True)
    bpath = bdir / f"fusiontrader_before_{tag}_{ts}.db"
    log(f"① 备份 → {bpath.name}")
    online_backup(bpath)

    # ② 副本 dry-run
    scratch = OUT / f"_scratch_{run_id}.db"
    online_backup(scratch)
    sc = sqlite3.connect(scratch)
    bn = sc.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    for r in plan:
        assert not sc.execute(f"SELECT 1 FROM {TARGET} WHERE code=? AND start_date=?",
                              (r["code"], r["start_date"])).fetchone(), f"重复 {r['code']}/{r['start_date']}"
        sc.execute("INSERT INTO stock_st_period(code,start_date,end_date,status,basis,source_tag,ann_date,note)"
                   " VALUES(?,?,?,?,?,?,?,?)",
                   (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
                    r["source_tag"], r["ann_date"], r["note"]))
    an = sc.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    assert an == bn + len(plan)
    sc.close()
    log(f"② 副本 dry-run OK: {bn} → {an} (+{len(plan)})")
    try:
        import os
        os.remove(scratch)
    except Exception as e:
        log(f"② scratch 清理失败(非致命): {e}")

    # ③ 主库写入
    conn = sqlite3.connect(DB)
    bfp = fp(conn)
    bn = conn.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    for r in plan:
        conn.execute("INSERT INTO stock_st_period(code,start_date,end_date,status,basis,source_tag,ann_date,note)"
                     " VALUES(?,?,?,?,?,?,?,?)",
                     (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
                      r["source_tag"], r["ann_date"], r["note"]))
    conn.commit()
    an = conn.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    assert an == bn + len(plan)
    log(f"③ 主库写入 OK: {TARGET} {bn} → {an}")

    # ④⑤ 指纹 + 差异
    afp = fp(conn)
    changed = [t for t in bfp["tables"] if bfp["tables"][t]["rows"] != afp["tables"][t]["rows"]]
    tgt = bfp["tables"][TARGET]["content_md5"] != afp["tables"][TARGET]["content_md5"]
    assert changed == [TARGET], f"非预期表变化 {changed}"
    assert tgt
    log(f"④⑤ 差异: 变化表={changed} 内容变化={tgt}")

    # ⑥ 锚点
    out = {"tag": tag, "task": "DS-DE-049 sz.000693 2006段扩窗补源(1行)",
           "generated_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
           "mode": "quick(rows+target_content_md5)", "pre_backup": bpath.name,
           "before": bfp, "after": afp,
           "diff": {"changed_tables": changed, "target_delta_rows": an - bn, "target_content_changed": tgt},
           "invalidates": "fingerprint_de048.json", "inserted": len(plan)}
    (ROOT / f"data/fingerprint_{tag}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"⑥ 新锚点 → data/fingerprint_{tag}.json (as_of {out['generated_at']})")
    conn.close()
    log("DONE 六步全通过")


if __name__ == "__main__":
    main()
