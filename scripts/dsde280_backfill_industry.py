# -*- coding: utf-8 -*-
"""
DS-DE-280 步骤3：stock_industry / zs_index 回补（行业链路恢复）

口径（唯一依据 = 278 §4.3 schema 映射草案 + 280 派单 §一 步骤3）：
  - 权威源 = data/tdx_parsed/B4_blocks/tdx_blocks_stock_to_hy.parquet（tdx_blocks.json）
    （非 tdxhy.cfg：两源对 82 码行业归属不一致，而 stock_to_hy 与库内现状 0 不一致，
     证明库内现状是 stock_to_hy 系；tdxhy.cfg 的 82 码差异为源级观察，如实登记）
  - tdx_l1/l2/l3 = industry_tree(TDXNHY) 按 tdx_industry_code 前缀反查（level1=code[:3],
    level2=code[:5], level3=自身若为 level3）；已全量校验 5230 共同码 0 不一致
  - sw_industry_code/sw_l1/sw_l2/sw_l3 = 保留现值不动（死线，B4 产物无法供给）
  - snapshot_date = 2026-12-06（today，满足 expect_snapshot_date: today）
  - 全集差（源有库无 356 / 库有源无 437）不 INSERT 不 DELETE，如实登记交 PM（278 §4.4 #4）

本脚本幂等：重复执行仍把 snapshot_date 设为目标日期，内容零变化。
--write 前必须已由调用方确认无并发写库（本单与 DS-DE-279 写库互斥）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
B4 = ROOT / "data" / "tdx_parsed" / "B4_blocks"
OUT = ROOT / "data" / "dsde280"
S2H = B4 / "tdx_blocks_stock_to_hy.parquet"
TODAY = date.today().isoformat()

sys.path.insert(0, str(ROOT / "scripts"))
import db_snapshot  # noqa: E402  (统一写库前快照助手，AGENTS 硬规矩 3)


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def norm(code: str) -> str:
    """'000001.SZ' -> 'sz.000001'（278 §4.3：6位去分隔符 + 小写市场前缀）"""
    p, m = code.split(".")
    return f"{m.lower()}.{p}"


def load_industry_tree(con: sqlite3.Connection) -> dict:
    def _lvl(n: int) -> dict:
        return dict(con.execute(
            f"SELECT code,name FROM industry_tree WHERE taxonomy='TDXNHY' AND level={n}"))
    return {1: _lvl(1), 2: _lvl(2), 3: _lvl(3)}


def lookup(ind: str, tree: dict):
    return (tree[1].get(ind[:3]), tree[2].get(ind[:5]), tree[3].get(ind))


def sql_whitelist_scan() -> list:
    """自扫描本文件真实的 execute/executemany 写语句，断言白名单。
    ast 解析：只取字符串常量实参（跳过 f-string），禁 DELETE/DROP/INSERT/REPLACE/
    ALTER/CREATE/VACUUM；允许的写语句 = 白名单两条 UPDATE。"""
    import ast
    text = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(text)
    stmts = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not (isinstance(node.func, ast.Attribute)
                and node.func.attr in ("execute", "executemany")):
            continue
        if node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            stmts.append(node.args[0].value)
    allowed_exact = {
        "UPDATE stock_industry SET snapshot_date=? WHERE code=?",
        "UPDATE zs_index SET snapshot_date=?",
    }
    bad = []
    for s in stmts:
        up = s.strip().upper()
        if up.startswith(("UPDATE", "DELETE", "INSERT", "REPLACE",
                          "DROP", "ALTER", "CREATE")):
            if s.strip() not in allowed_exact:
                bad.append(s.strip()[:80])
    return bad


def sw_snapshot(con: sqlite3.Connection) -> dict:
    """申万列死线指纹：非空行数 + 逐行内容 md5（按 code 排序）。"""
    rows = con.execute(
        "SELECT code,sw_industry_code,sw_l1,sw_l2,sw_l3 FROM stock_industry "
        "ORDER BY code").fetchall()
    nonnull = {c: sum(1 for r in rows if r[i + 1]) for i, c in
               enumerate(("sw_industry_code", "sw_l1", "sw_l2", "sw_l3"))}
    payload = "\n".join("|".join("" if v is None else str(v) for v in r) for r in rows)
    return {"rows": len(rows), "nonnull": nonnull,
            "md5": hashlib.md5(payload.encode()).hexdigest()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="执行写库（默认 dry-run 只验证）")
    ap.add_argument("--snapshot-date", default=TODAY, help="snapshot_date（默认 today）")
    ap.add_argument("--out", default=str(OUT), help="取证目录")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    snap_date = args.snapshot_date

    ev = {"snapshot_date": snap_date, "write": args.write, "generated_at": TODAY}

    # ---- 守卫1：源产物存在 ----
    for p in (S2H,):
        if not p.exists():
            print(f"[FATAL] 源产物缺失 {p}")
            return 2
    ev["source_artifact"] = str(S2H)

    # ---- 守卫2：SQL 白名单（防顺手引入 DELETE/INSERT）----
    bad = sql_whitelist_scan()
    if bad:
        print(f"[FATAL] SQL 白名单违规: {bad}")
        return 3
    ev["sql_whitelist"] = "PASS（本文件仅 UPDATE stock_industry / UPDATE zs_index）"

    # ---- 加载映射 ----
    s2h = pd.read_parquet(S2H)
    src = {norm(b): i for b, i in zip(s2h["block"], s2h["code"])}
    ro = f"file:{DB}?mode=ro&immutable=1"
    con_ro = sqlite3.connect(ro, uri=True)
    tree = load_industry_tree(con_ro)
    db_codes = {r[0] for r in con_ro.execute("SELECT code FROM stock_industry")}
    common = sorted(set(src) & db_codes)
    only_src = sorted(set(src) - db_codes)
    only_db = sorted(db_codes - set(src))
    ev["universe"] = {
        "source": len(src), "db": len(db_codes),
        "common": len(common), "source_only": len(only_src),
        "db_only": len(only_db),
        "source_only_market": {p: sum(1 for c in only_src if c.startswith(p + "."))
                               for p in ("sh", "sz", "bj")},
        "db_only_sample": only_db[:5],
        "note": "全集差（356 源有库无 / 437 库有源无）不 INSERT 不 DELETE，"
                "交 PM 按 278 §4.4 #4 裁决",
    }

    # ---- 内容一致性证明：共同码 tdx 列 == 源重算（0 差异）----
    mism = {"ind": 0, "l1": 0, "l2": 0, "l3": 0}
    for code in common:
        ni = src[code]
        a, b, d = lookup(ni, tree)
        row = con_ro.execute(
            "SELECT tdx_industry_code,tdx_l1,tdx_l2,tdx_l3 FROM stock_industry WHERE code=?",
            (code,)).fetchone()
        if row[0] != ni: mism["ind"] += 1
        if row[1] != a: mism["l1"] += 1
        if row[2] != b: mism["l2"] += 1
        if row[3] != d: mism["l3"] += 1
    ev["content_proof"] = {"common": len(common), **mism,
                           "pass": all(v == 0 for v in mism.values()),
                           "meaning": "0 差异 = 库内现状与权威源完全一致，"
                                      "回补为 snapshot_date 刷新，内容零变更"}
    if not ev["content_proof"]["pass"]:
        print(f"[FATAL] 内容一致性失败: {mism}")
        return 4

    # ---- 写前基线 ----
    n_stock_before = con_ro.execute("SELECT COUNT(*) FROM stock_industry").fetchone()[0]
    n_zs_before = con_ro.execute("SELECT COUNT(*) FROM zs_index").fetchone()[0]
    sw_before = sw_snapshot(con_ro)
    zs_content_before = con_ro.execute(
        "SELECT block_code,block_name FROM zs_index ORDER BY block_code").fetchall()
    zs_hash_before = hashlib.md5(
        "\n".join(f"{a}|{b}" for a, b in zs_content_before).encode()).hexdigest()
    con_ro.close()

    if not args.write:
        ev["dry_run"] = True
        ev["would_update"] = {"stock_industry_rows": len(common),
                              "zs_index_rows": n_zs_before}
        (out / "evidence_step3.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(ev, ensure_ascii=False, indent=1))
        print(f"[DRY-RUN] 将 UPDATE stock_industry {len(common)} 行 + zs_index "
              f"{n_zs_before} 行 snapshot_date={snap_date}")
        return 0

    # ---- 写库前快照（AGENTS 硬规矩 3，统一助手 backup API + keep=2）----
    snap = db_snapshot.snapshot(str(DB), out, f"backup_dsde280", keep=2)
    ev["snapshot"] = {"name": snap.name, "bytes": snap.stat().st_size,
                      "md5": md5_file(snap)}
    md5_before = md5_file(DB)

    # ---- 写库（UPDATE 仅 snapshot_date，内容零变更）----
    con = sqlite3.connect(str(DB), timeout=60)
    con.execute("PRAGMA busy_timeout=45000")
    try:
        con.execute("BEGIN IMMEDIATE")
        con.executemany(
            "UPDATE stock_industry SET snapshot_date=? WHERE code=?",
            [(snap_date, c) for c in common])
        con.execute("UPDATE zs_index SET snapshot_date=?", (snap_date,))
        con.commit()
    finally:
        con.close()

    # ---- checkpoint（短窗，忙重试）----
    chk = None
    for attempt in range(8):
        ck = sqlite3.connect(str(DB), timeout=45)
        try:
            chk = ck.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
            ck.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            break
        except sqlite3.OperationalError:
            ck.close()
            import time
            time.sleep(5)
        finally:
            try:
                ck.close()
            except Exception:
                pass
    ev["checkpoint"] = list(chk) if chk else "FAILED"

    md5_after = md5_file(DB)

    # ---- 写后验证 ----
    con_ro = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    n_stock_after = con_ro.execute("SELECT COUNT(*) FROM stock_industry").fetchone()[0]
    n_zs_after = con_ro.execute("SELECT COUNT(*) FROM zs_index").fetchone()[0]
    max_stock = con_ro.execute("SELECT MAX(snapshot_date) FROM stock_industry").fetchone()[0]
    max_zs = con_ro.execute("SELECT MAX(snapshot_date) FROM zs_index").fetchone()[0]
    sw_after = sw_snapshot(con_ro)
    zs_content_after = con_ro.execute(
        "SELECT block_code,block_name FROM zs_index ORDER BY block_code").fetchall()
    zs_hash_after = hashlib.md5(
        "\n".join(f"{a}|{b}" for a, b in zs_content_after).encode()).hexdigest()
    # 共同码 snapshot 全部 = snap_date
    n_bumped = con_ro.execute(
        f"SELECT COUNT(*) FROM stock_industry WHERE code IN "
        f"({','.join('?' * len(common))}) AND snapshot_date=?",
        [*common, snap_date]).fetchone()[0]
    con_ro.close()

    ev["verify"] = {
        "rows": {"stock_industry": [n_stock_before, n_stock_after],
                 "zs_index": [n_zs_before, n_zs_after]},
        "rows_unchanged": (n_stock_before == n_stock_after and n_zs_before == n_zs_after),
        "max_snapshot": {"stock_industry": max_stock, "zs_index": max_zs,
                         "expect": snap_date},
        "max_ok": (max_stock == snap_date and max_zs == snap_date),
        "sw_deadline": {"before": sw_before, "after": sw_after,
                        "pass": sw_before == sw_after,
                        "meaning": "申万列非空行数+内容 md5 前后逐位一致（死线）"},
        "zs_content_unchanged": zs_hash_before == zs_hash_after,
        "common_bumped": {"expect": len(common), "actual": n_bumped},
        "md5": {"before": md5_before, "after": md5_after},
    }
    ev["verify"]["pass"] = all([
        ev["verify"]["rows_unchanged"], ev["verify"]["max_ok"],
        ev["verify"]["sw_deadline"]["pass"], ev["verify"]["zs_content_unchanged"],
        n_bumped == len(common)])

    (out / "evidence_step3.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(ev, ensure_ascii=False, indent=1))
    print(f"[{'PASS' if ev['verify']['pass'] else 'FAIL'}] "
          f"stock_industry {n_stock_before}->{n_stock_after}, MAX={max_stock}; "
          f"zs_index {n_zs_before}->{n_zs_after}, MAX={max_zs}; "
          f"sw 死线 {'PASS' if ev['verify']['sw_deadline']['pass'] else 'FAIL'}")
    return 0 if ev["verify"]["pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
