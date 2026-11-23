"""DS-DE-048 · 六步安全协议写库（DS-DE-008 口径，quick fingerprint）。

只碰 stock_st_period 一张表，插入 write_plan_de048.json 的 4 行。
步骤: ①备份 ②副本验证 ③主库写入 ④前后指纹 ⑤差异核对 ⑥新锚点。
"""
import datetime as dt
import hashlib
import json
import pathlib
import shutil
import sqlite3
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/de048"
DB = ROOT / "data/fusiontrader.db"
CN_TZ = dt.timezone(dt.timedelta(hours=8))
TABLES_IGNORE = {"sqlite_sequence"}


def log(m):
    print(f"[{dt.datetime.now(CN_TZ).strftime('%H:%M:%S')}] {m}", flush=True)


def table_names(c):
    return [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table'") if r[0] not in TABLES_IGNORE]


def quick_fingerprint(c):
    fp = {"generated_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
          "db_file": DB.name, "mode": "quick(rows+content_md5_target)",
          "n_tables": 0, "tables": {}}
    for t in table_names(c):
        rows = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        fp["tables"][t] = {"rows": rows}
        fp["n_tables"] += 1
    # content md5 of target table (stock_st_period) to catch field changes
    h = hashlib.md5()
    for row in c.execute('SELECT * FROM stock_st_period ORDER BY code,start_date'):
        h.update(repr(tuple(row)).encode())
    fp["tables"]["stock_st_period"]["content_md5"] = h.hexdigest()
    return fp


def main():
    plan = json.load(open(OUT / "write_plan_de048.json", encoding="utf-8"))
    log(f"写入计划 {len(plan)} 行；目标表 stock_st_period")
    tag = "de048"
    run_id = uuid.uuid4().hex[:8]

    # ① 备份
    bdir = ROOT / f"data/backup_{tag}"
    bdir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now(CN_TZ).strftime("%Y%m%d_%H%M%S")
    bpath = bdir / f"fusiontrader_before_{tag}_{ts}.db"
    log(f"① 备份 → {bpath.name}")
    # 在线一致备份（WAL 下 de037/de024 常驻进程会锁文件，shutil.copy2 会 WinError33）
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dst = sqlite3.connect(bpath)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()

    # ② 副本验证 + dry-run
    scratch = OUT / f"_scratch_{run_id}.db"
    ssrc = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sdst = sqlite3.connect(scratch)
    with sdst:
        ssrc.backup(sdst)
    sdst.close()
    ssrc.close()
    sc = sqlite3.connect(scratch)
    before_n = sc.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    for r in plan:
        dup = sc.execute(
            "SELECT 1 FROM stock_st_period WHERE code=? AND start_date=?",
            (r["code"], r["start_date"])).fetchone()
        assert not dup, f"重复行 {r['code']}/{r['start_date']}"
        sc.execute(
            "INSERT INTO stock_st_period(code,start_date,end_date,status,basis,source_tag,ann_date,note)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
             r["source_tag"], r["ann_date"], r["note"]))
    after_n_scratch = sc.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    assert after_n_scratch == before_n + len(plan), "副本插入数不符"
    sc.commit()
    log(f"② 副本 dry-run OK: {before_n} → {after_n_scratch} (+{len(plan)})")
    try:
        import os
        os.remove(scratch)  # sandbox trash-shim 可能对 .db 失败；非致命，残留后续清理
    except Exception as e:
        log(f"② scratch 清理失败(非致命，稍后手动清理): {e}")

    # ③ 主库写入
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys=ON")
    bfp = quick_fingerprint(conn)
    before_n = conn.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    for r in plan:
        conn.execute(
            "INSERT INTO stock_st_period(code,start_date,end_date,status,basis,source_tag,ann_date,note)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (r["code"], r["start_date"], r["end_date"], r["status"], r["basis"],
             r["source_tag"], r["ann_date"], r["note"]))
    conn.commit()
    after_n = conn.execute("SELECT COUNT(*) FROM stock_st_period").fetchone()[0]
    assert after_n == before_n + len(plan), "主库插入数不符"
    log(f"③ 主库写入 OK: stock_st_period {before_n} → {after_n}")

    # ④ 后指纹
    afp = quick_fingerprint(conn)

    # ⑤ 差异核对
    changed = []
    for t in bfp["tables"]:
        if bfp["tables"][t]["rows"] != afp["tables"][t]["rows"]:
            changed.append(t)
    target_changed = bfp["tables"]["stock_st_period"]["content_md5"] != afp["tables"]["stock_st_period"]["content_md5"]
    diff = {"changed_tables": changed, "target_content_changed": target_changed,
            "stock_st_period": {"before": before_n, "after": after_n}}
    log(f"⑤ 差异: 变化表={changed} 目标内容变化={target_changed}")
    assert changed == ["stock_st_period"], f"非预期表变化: {changed}"
    assert target_changed, "目标表内容未变化?"

    # ⑥ 新锚点
    fp_out = {"before": bfp, "after": afp, "diff": diff,
              "anchor": {"tag": tag, "run_id": run_id,
                         "as_of": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
                         "invalidates": "fingerprint_after_de047.json"},
              "inserted": len(plan)}
    (ROOT / f"data/fingerprint_{tag}.json").write_text(
        json.dumps(fp_out, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"⑥ 新锚点 → data/fingerprint_{tag}.json (as_of {fp_out['anchor']['as_of']})")
    conn.close()
    log("DONE 六步全通过")


if __name__ == "__main__":
    main()
