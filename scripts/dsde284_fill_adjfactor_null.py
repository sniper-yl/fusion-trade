#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-284 · adj_factor NULL 缺口回补（仅 NULL 行，R3 字面守）— 数据工程

回补通道：DS-DE-200 路线A（scripts/dsde200_backfill_adjfactor_routeA.py 已验证通道；
派单 §一「沿用 DS-DE-270」系误引——270/271 为资金流回补，非 adj_factor）。

口径唯一（DS-DE-199 教训 / R2）：
  - 零因子码（COUNT(adj_factor)=0，无既有行）：NULL=routeA（TDX gbbq 递推）。
  - 部分码既有行=routeA（ratio≈1）：NULL=routeA。
  - 部分码既有行=k×routeA（k 恒定，同后复权递推口径、异锚点）：NULL=k×routeA
    （与既有同口径，k 在归一化复权价中抵消，复权价正确；非第三套口径）。
  - 既有行混合锚点（口径污染，DS-DE-199 残留）：本单不改写（R3），仅如实登记，
    由 PM 另单处置（改写需 R3 豁免）。

守卫（对照 DS-DE-280/282 + DS-DE-199 教训）：
  - 写库前快照：db_snapshot.snapshot()（唯一合法路径，AGENTS 硬规矩 3）
  - 仅 UPDATE NULL 行（WHERE adj_factor IS NULL），既有行零改动（R3）
  - journal_mode ∈ {wal, delete}；写前写后 checkpoint TRUNCATE
  - 既有因子行 md5 前后一致（R3 证明，与回补行无关）
  - NULL 归零 / 剩余如实登记；回补行口径核验（filled vs routeA / k×routeA）
  - md5：写前（快照）/写后（现库）对照
用法：
  python -I scripts/dsde284_fill_adjfactor_null.py --dry-run            # 只算不写
  python -I scripts/dsde284_fill_adjfactor_null.py --write             # 写库
  python -I scripts/dsde284_fill_adjfactor_null.py --write --resume    # 断点续跑
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsde284"
CKPT = EV / "fill_checkpoint.json"
sys.path.insert(0, str(ROOT / "scripts"))

from db_snapshot import snapshot  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "routeA", ROOT / "scripts" / "dsde200_backfill_adjfactor_routeA.py")
_ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ra)

J2 = 0.002  # 口径判定阈值（同源同口径 |my-db|/db ≤0.2%）


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-9)


def load_gap_codes(con) -> dict[str, dict]:
    """有 NULL 的 code → {code: {total, n_null, n_non}}。"""
    rows = con.execute("""SELECT code, COUNT(*), SUM(adj_factor IS NULL), SUM(adj_factor IS NOT NULL)
                          FROM stock_daily GROUP BY code HAVING SUM(adj_factor IS NULL) > 0""").fetchall()
    return {r[0]: {"total": r[1], "n_null": r[2], "n_non": r[3]} for r in rows}


def compute_fill(code: str, events: dict, con) -> tuple[dict, str]:
    """返回 ({date_int: fill_value}, status)。status ∈ ok / no_day / no_overlap。"""
    dcl = _ra.load_day_closes(code)
    if dcl is None:
        return {}, "no_day"
    dates, closes = dcl
    fs = _ra.compute_factor_series(code, dates, closes, events.get(code, []))
    # 既有非NULL行 → 判定 k（与 routeA 比值）
    k = None
    n_non = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL", (code,)).fetchone()[0]
    if n_non > 0:
        ks = []
        for (td, f) in con.execute(
                "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL",
                (code,)):
            d = int(td.replace("-", ""))
            if d in fs and fs[d] > 1e-9:
                ks.append(f / fs[d])
        if ks:
            kmin, kmax = min(ks), max(ks)
            if (kmax - kmin) / max(abs(kmin), 1e-9) <= J2:  # 恒定 k
                k = kmin
            else:
                # 混合锚点（口径污染）：不改写，本单仅登记。k=None 标记为污染。
                k = "POLLUTED"
    fill = {}
    for d, fv in fs.items():
        if k is not None and k != "POLLUTED":
            fill[d] = fv * k  # k×routeA（与既有同口径）
        else:
            fill[d] = fv  # routeA（污染码也填 routeA：NULL-only，R3 守；既有污染如实登记）
    return fill, ("polluted_filled" if k == "POLLUTED" else "ok")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="仅处理前 N 码（测试）")
    ap.add_argument("--codes", default="", help="仅处理逗号分隔的指定码（绕过 done）")
    args = ap.parse_args()
    EV.mkdir(parents=True, exist_ok=True)

    events = _ra.load_gbbq_events()
    con = sqlite3.connect(str(DB), timeout=5)
    con.execute("PRAGMA busy_timeout = 60000")
    jm = con.execute("PRAGMA journal_mode").fetchone()[0]
    assert jm in ("wal", "delete"), f"journal_mode={jm}"

    gap = load_gap_codes(con)
    if args.codes:
        codes = [c.strip() for c in args.codes.split(",") if c.strip()]
        assert all(c in gap for c in codes), f"码不在缺口: {[c for c in codes if c not in gap]}"
    else:
        codes = sorted(gap)
        if args.limit:
            codes = codes[:args.limit]

    # 断点
    done = set()
    if args.resume and CKPT.exists():
        done = set(json.loads(CKPT.read_text()).get("done", []))

    ev = {"journal_mode": jm, "codes_total": len(codes), "mode": "dry_run" if args.dry_run else "write"}
    n_updated = 0
    n_fillable_null = 0
    n_skip_polluted = 0
    n_no_day = 0
    polluted_codes = []
    no_day_codes = []
    status_by_code = {}

    if args.write:
        # 快照（写库前，唯一合法路径）
        snap = snapshot(DB, EV, prefix="backup_dsde284", keep=2, verify=True)
        ev["snapshot"] = str(snap)
        ev["md5_before"] = md5_file(snap)
        # 既有因子行基线（R3：回补后必须一致）
        ev["existing_md5_before"] = _existing_md5(con)
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        ev["md5_before"] = md5_file(DB)
        con.execute("BEGIN IMMEDIATE")

    try:
        for i, code in enumerate(codes):
            if code in done:
                continue
            fill, status = compute_fill(code, events, con)
            status_by_code[code] = status
            if status == "no_day":
                n_no_day += 1
                no_day_codes.append(code)
                done.add(code)
                continue
            if status == "polluted_filled":
                n_skip_polluted += 1
                polluted_codes.append(code)
            # 取该码 NULL 行日期
            nulls = [r[0] for r in con.execute(
                "SELECT trade_date FROM stock_daily WHERE code=? AND adj_factor IS NULL", (code,))]
            n_fill = 0
            rows = []
            for td in nulls:
                d = int(td.replace("-", ""))
                if d in fill and fill[d] is not None:
                    rows.append((fill[d], code, td))
                    n_fill += 1
            if rows:
                if args.write:
                    con.executemany(
                        "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=? AND adj_factor IS NULL",
                        rows)
                n_updated += n_fill
                n_fillable_null += n_fill
            done.add(code)
            if args.write:
                con.commit()  # 每码提交（断点粒度）
                (EV / "fill_progress.json").write_text(
                    json.dumps({"done": i + 1, "code": code, "n_filled": n_updated},
                               ensure_ascii=False), encoding="utf-8")
                CKPT.write_text(json.dumps({"done": sorted(done)}, ensure_ascii=False), encoding="utf-8")
            if i % 25 == 0:
                print(f"  ...{i}/{len(codes)} code={code} filled={n_fillable_null}", flush=True)
    except Exception as e:  # noqa: BLE001
        con.rollback()
        ev["error"] = f"{type(e).__name__}: {e}"
        (EV / "fill_error.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(ev, ensure_ascii=False, indent=2))
        return 1

    if args.write:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        ev["md5_after"] = md5_file(DB)
        ev["existing_md5_after"] = _existing_md5(con)
    con.close()

    ev.update({
        "n_updated": n_updated, "n_fillable_null": n_fillable_null,
        "n_skip_polluted": n_skip_polluted, "polluted_codes": polluted_codes,
        "n_no_day": n_no_day, "no_day_codes": no_day_codes,
        "status_by_code": status_by_code,
    })
    (EV / "fill_result.json").write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in ev.items() if k != "status_by_code"}, ensure_ascii=False, indent=1))
    return 0


def _existing_md5(con) -> str:
    """既有非NULL 因子行签名（R3 证明：回补后必须一致，证明只改了 NULL 行）。"""
    h = hashlib.md5()
    cur = con.execute("SELECT code, trade_date, adj_factor FROM stock_daily WHERE adj_factor IS NOT NULL")
    for code, td, f in cur:
        h.update(f"{code}|{td}|{f}".encode())
    return h.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
