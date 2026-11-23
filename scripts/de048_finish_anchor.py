"""DS-DE-048 · 完成六步 ④⑤⑥（数据已由前次运行写入，此处核验+落锚点）。

数据已写入: stock_st_period 1353→1357 (+4)。本脚本:
  ① 取合法 pre-write 备份(1353 行) ②指纹 before(备份)/after(现库)
  ③差异核对(仅 stock_st_period +4) ④落新锚点 fingerprint_de048.json。
"""
import datetime as dt
import glob
import hashlib
import json
import pathlib
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "data/fusiontrader.db"
CN_TZ = dt.timezone(dt.timezone(dt.timedelta(hours=8))) if False else dt.timezone(dt.timedelta(hours=8))
TABLES_IGNORE = {"sqlite_sequence"}
TARGET = "stock_st_period"


def log(m):
    print(f"[{dt.datetime.now(CN_TZ).strftime('%H:%M:%S')}] {m}", flush=True)


def tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'") if r[0] not in TABLES_IGNORE]


def fp(c, content_tables=(TARGET,)):
    d = {"n_tables": 0, "tables": {}}
    for t in tables(c):
        n = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        ent = {"rows": n}
        if t in content_tables:
            h = hashlib.md5()
            for row in c.execute(f'SELECT * FROM "{t}" ORDER BY rowid'):
                h.update(repr(tuple(row)).encode("utf-8", "ignore"))
            ent["content_md5"] = h.hexdigest()
        d["tables"][t] = ent
        d["n_tables"] += 1
    return d


def main():
    # ① 找合法 pre-write 备份: 行数 == 1353
    cands = sorted(glob.glob(str(ROOT / "data/backup_de048/fusiontrader_before_de048_*.db")))
    pre = None
    for p in cands:
        try:
            bc = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            n = bc.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
            bc.close()
            if n == 1353:
                pre = p
                break
        except Exception as e:
            log(f"  备份不可读 {p}: {e}")
    assert pre, "找不到 1353 行的 pre-write 备份"
    log(f"① pre-write 备份(1353): {pathlib.Path(pre).name}")

    # ② 指纹
    bc = sqlite3.connect(f"file:{pre}?mode=ro", uri=True)
    bfp = fp(bc)
    bc.close()
    ac = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    afp = fp(ac)
    # ③ 差异
    changed = [t for t in bfp["tables"] if bfp["tables"][t]["rows"] != afp["tables"][t]["rows"]]
    tgt_changed = bfp["tables"][TARGET].get("content_md5") != afp["tables"][TARGET].get("content_md5")
    delta = afp["tables"][TARGET]["rows"] - bfp["tables"][TARGET]["rows"]
    log(f"③ 变化表={changed} 目标Δ行={delta:+d} 内容变化={tgt_changed}")
    assert changed == [TARGET], f"非预期表变化: {changed}"
    assert delta == 4, f"目标行数Δ应为4，实为{delta}"
    assert tgt_changed, "目标内容未变化?"
    ac.close()

    # ④ 锚点
    out = {
        "tag": "de048", "task": "DS-DE-048 stock_st_period P-3 补源(4行)",
        "generated_at": dt.datetime.now(CN_TZ).isoformat(timespec="seconds"),
        "mode": "quick(rows+target_content_md5)",
        "pre_backup": pathlib.Path(pre).name,
        "before": bfp, "after": afp,
        "diff": {"changed_tables": changed, "target_delta_rows": delta, "target_content_changed": tgt_changed},
        "invalidates": "fingerprint_after_de047.json",
        "note": "数据由 de048_write.py 前次运行写入(1353→1357)；本脚本核验并落锚点。scratch 清理经 trash-shim 失败属非致命。",
    }
    (ROOT / "data/fingerprint_de048.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"④ 新锚点 → data/fingerprint_de048.json (as_of {out['generated_at']}, {afp['n_tables']} 表)")
    log("DONE 六步核验完成")


if __name__ == "__main__":
    main()
