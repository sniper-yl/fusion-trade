#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-285 · sh.688513 股本回补（share_capital 数据保鲜）— 数据工程

派单 派单-DS-DE-285-sh688513股本回补-数据工程.md（#583 / PM-1094 / R11 预取 DS-QA-230）。
283 结案登记项兑现：dsde122 月度抽查 AUDIT=1 检出 sh.688513 股本差异
（本地 share_capital 最新 2026-09-03 circ=176,532,256 vs 交易所官方 2026-12-04 = 176,274,800，rel=0.146%>0.1%）。

口径唯一（与 dsde122 抽查逐字一致，DS-DE-217/251 唯一源=交易所官方，备源已废止）：
  - 官方源 fetch_sse（config/dsde122/exchange_source.json 的 sse 块）：url/field_shares/unit_multiplier 照抄
  - circulating_shares = A_UNLIMIT_VOL × 10000（万股→股，逐位）
  - total_shares     = TOTAL_DOMESTIC_VOL × 10000（境内上市股份合计=总股本口径）
  - data_date        = TRADE_DATE（yyyymmdd→iso）
  - source_tag       = exchange_official_gbjg（dsde122 SOURCE_TAG_EXCHANGE）

执行方式（派单 §一.2）：**追加最新行 change_date=2026-12-04**（保留历史行、禁改历史行、禁 UPDATE/DELETE）。
R1 禁造数：值全从官方源实取（非插值/倒推）；若官方源不可达 → 如实登记可达性结论，不写库（exit 3）。
R3 官方源返回值==本地最新行（差异已消除/采样口径差）→ 如实登记，不强行改数（exit 4）。

守卫（284/283 教训）：
  - 写库前快照：db_snapshot.snapshot()（唯一合法路径，硬规矩 3）
  - 仅 INSERT 1 行（share_capital sh.688513 change_date=2026-12-04）；历史行零改动
  - 写后 checkpoint(TRUNCATE)；md5 前后对照；对账（before+1=after）
用法：
  python -I scripts/dsde285_backfill_share_capital.py --dry-run   # 只算不写
  python -I scripts/dsde285_backfill_share_capital.py --write     # 快照 + INSERT + 验证
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "dsde285"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "scripts"))
import db_snapshot  # noqa: E402

# dsde122 抽查口径（逐字复用，禁自创/禁第二套口径）
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "ds122", ROOT / "scripts" / "dsde122_monthly_spotcheck.py")
_ds122 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ds122)

CFG_PATH = ROOT / "config" / "dsde122" / "exchange_source.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8"))
SSE = CFG["sse"]

CODE = "sh.688513"
NUM = "688513"
EXPECT_DATE = "2026-12-04"
EXPECT_CIRC = 176_274_800.0  # 派单 §一 官方值（283 AUDIT exchange=176,274,800）
T_TBL = "share_capital"
NEW_CHANGE_REASON = "数据保鲜回补"  # 如实标注数据回补操作；实际股本变动原因未独立核实（见交付件 §六）
NEW_SOURCE_TAG = "exchange_official_gbjg"

PROFILE: dict = {"task": "DS-DE-285", "script": Path(__file__).name, "code": CODE}


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_official() -> dict:
    """官方源实取（dsde122 fetch_sse 逐字口径）。返回 parsed 结果 + 原始行。"""
    import urllib.parse
    url = SSE["url"] + "?" + urllib.parse.urlencode(
        {"sqlId": SSE["fixed_params"]["sqlId"], SSE["code_param"]: NUM})
    r = _ds122._http_json(url, SSE["referer"], CFG["timeout_sec"], CFG["retry"])
    if not r.get("ok"):
        return {"ok": False, "reason": "endpoint_error", "err": r.get("err"), "url": url}
    j = r["json"]
    rows = j.get("result") or []
    if len(rows) > 1:  # 与 fetch_sse 逐字一致：仅多行时才按 code 过滤（单行响应无 COMPANY_CODE 字段）
        rows = [x for x in rows if str(x.get(SSE["field_code"])) == NUM]
    if not rows:
        return {"ok": False, "reason": "code_not_found", "url": url,
                "raw_snippet": json.dumps(j.get("sqlId"), ensure_ascii=False)}
    row = rows[0]
    res = _ds122._parse_exchange_row(row, SSE, url, json.dumps(row, ensure_ascii=False)[:400])
    res["data_date"] = _ds122._norm_date(row.get(SSE["field_date"]), SSE["date_format"])
    res["raw_row"] = row
    res["url"] = url
    res["raw_body"] = r["raw"]
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    PROFILE["mode"] = "dry_run" if args.dry_run else "write"

    # ---- 官方源实取 ----
    off = fetch_official()
    if not off.get("ok"):
        print(f"[R3/官方源] 不可达或解析失败：{off.get('reason')} {off.get('err','')}", file=sys.stderr)
        (OUT / "official_unreachable.json").write_text(
            json.dumps(off, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return 3  # R3：如实登记可达性结论，不写库
    circ = off["float_shares"]
    date = off["data_date"]
    raw = off["raw_row"]
    total = float(str(raw.get("TOTAL_DOMESTIC_VOL", "0").replace(",", ""))) * SSE["unit_multiplier"]
    PROFILE["official"] = {
        "url": off["url"], "ok": True, "float_shares": circ, "data_date": date,
        "raw_value": off.get("raw_value"), "unit": off.get("unit"),
        "total_shares": total, "TOTAL_DOMESTIC_VOL": raw.get("TOTAL_DOMESTIC_VOL"),
        "A_LIMIT_VOL": raw.get("A_LIMIT_VOL"),
    }
    (OUT / "official_response.json").write_text(
        json.dumps({"url": off["url"], "parsed": PROFILE["official"], "raw_row": raw,
                    "raw_body": off.get("raw_body", "")}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")

    # ---- 可达性/差异判定 ----
    if not off.get("ok", False):
        return 3
    if date != EXPECT_DATE:
        print(f"[断言] data_date={date} != 期望 {EXPECT_DATE}", file=sys.stderr)
        return 5
    if abs(circ - EXPECT_CIRC) > 1e-6:
        print(f"[断言] 官方 circ={circ} != 派单基线 {EXPECT_CIRC}", file=sys.stderr)
        return 5

    # ---- 本地现状 ----
    con = sqlite3.connect(DB, timeout=30)
    con.execute("PRAGMA busy_timeout = 60000")
    jm = con.execute("PRAGMA journal_mode").fetchone()[0]
    assert jm in ("wal", "delete"), f"journal_mode={jm}"
    rows = con.execute(
        f"SELECT change_date,total_shares,circulating_shares FROM {T_TBL} WHERE code=? ORDER BY change_date",
        (CODE,)).fetchall()
    latest_date, latest_total, latest_circ = rows[-1]
    n_total = con.execute(f"SELECT COUNT(*) FROM {T_TBL}").fetchone()[0]
    existing_dup = con.execute(
        f"SELECT COUNT(*) FROM {T_TBL} WHERE code=? AND change_date=?", (CODE, EXPECT_DATE)).fetchone()[0]
    PROFILE["before"] = {
        "rows": n_total, "latest_date": latest_date, "latest_circ": latest_circ,
        "latest_total": latest_total, "n_code_rows": len(rows), "dup_expected": existing_dup,
    }
    print(f"[本地] {CODE} 最新 {latest_date} circ={latest_circ} total={latest_total}；"
          f"表 {n_total} 行；期望日期已存在 {existing_dup} 行")

    # ---- 差异已消除判定（R3：官方==本地最新 → 不强行改数）----
    if abs(circ - latest_circ) < 1e-6:
        print(f"[R3] 官方值 {circ} == 本地最新 {latest_circ}（差异已消除/采样口径差），如实登记，不写库")
        (OUT / "no_change_needed.json").write_text(
            json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return 4

    # ---- 冲突断言：期望日期不得已存在（只增不复用）----
    assert existing_dup == 0, f"change_date={EXPECT_DATE} 已存在 {existing_dup} 行，只增不复用"

    new_row = (CODE, EXPECT_DATE, total, circ, NEW_CHANGE_REASON, NEW_SOURCE_TAG)
    PROFILE["new_row"] = {"code": CODE, "change_date": EXPECT_DATE, "total_shares": total,
                          "circulating_shares": circ, "change_reason": NEW_CHANGE_REASON,
                          "source_tag": NEW_SOURCE_TAG}
    print(f"[回补行] {new_row}")
    if args.dry_run:
        (OUT / "evidence_dry_run.json").write_text(
            json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print("[dry-run] 未写库；结果见 evidence_dry_run.json")
        con.close()
        return 0

    # ---- 写库前安全快照（唯一助手）----
    snap = db_snapshot.snapshot(DB, str(OUT), "backup_dsde285", keep=2)
    PROFILE["snapshot"] = str(snap)
    md5_before = md5_of(DB)
    print(f"[快照] {Path(snap).name}")

    # ---- 追加 INSERT（仅 1 行，零 UPDATE/DELETE）----
    before_tables = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    con.execute("BEGIN IMMEDIATE")
    con.execute(
        f"INSERT INTO {T_TBL} (code,change_date,total_shares,circulating_shares,change_reason,source_tag)"
        " VALUES (?,?,?,?,?,?)", new_row)
    con.commit()
    after_tables = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    ck_passive = con.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    ck_trunc = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    n_after = con.execute(f"SELECT COUNT(*) FROM {T_TBL}").fetchone()[0]
    md5_after = md5_of(DB)
    con.close()

    # ---- 断言 + 对账 ----
    assert after_tables == before_tables, f"表数 {before_tables}→{after_tables}"
    assert n_after == n_total + 1, f"对账 {n_total}+1 != {n_after}"
    assert md5_before != md5_after, "md5 未变（写库未生效）"
    PROFILE["after_write"] = {
        "rows_after": n_after, "inserted": 1,
        "checkpoint_passive": list(ck_passive), "checkpoint_truncate": list(ck_trunc),
        "table_count": {"before": before_tables, "after": after_tables},
    }
    PROFILE["md5"] = {"before": md5_before, "after": md5_after, "changed": True}
    print(f"[对账] {T_TBL} {n_total}+1={n_after} OK；md5 {md5_before[:16]}→{md5_after[:16]}；"
          f"checkpoint TRUNCATE={list(ck_trunc)}")
    (OUT / "evidence_profile.json").write_text(
        json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"[done] profile -> {OUT/'evidence_profile.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
