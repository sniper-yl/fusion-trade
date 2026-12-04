#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-265 公共工具：code 映射 / 首写优先落库 / md5 / 日志。
动态源序口径同 DS-DE-264 R7（探测后选源，无固定 primary）。"""
from __future__ import annotations
import datetime
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PROD_DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde265"

# —— code 映射规则（交付时声明）——
# 东财/百度 6 位码 → 主库 sh./sz. 规范；北交所(4/8/9 开头、NQ/BJ)与 HK 跳过登记
SH_PREFIX = ("600", "601", "603", "605", "688", "689")
SZ_PREFIX = ("000", "001", "002", "003", "300", "301", "302")


def map_code(raw: str, exchange: str | None = None) -> str | None:
    """6 位码 → sh.600000 / sz.000001；不适用返回 None（登记不造数）。
    exchange（东财无此列时 None；百度有 SH/SZ/HK/NQ）优先判定。"""
    raw = str(raw).strip()
    if len(raw) != 6 or not raw.isdigit():
        return None
    if exchange:
        ex = str(exchange).upper()
        if ex == "SH" and raw.startswith(SH_PREFIX):
            return f"sh.{raw}"
        if ex == "SZ" and raw.startswith(SZ_PREFIX):
            return f"sz.{raw}"
        return None  # HK/NQ/BJ/交易所不符
    if raw.startswith(SH_PREFIX):
        return f"sh.{raw}"
    if raw.startswith(SZ_PREFIX):
        return f"sz.{raw}"
    return None


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def log(msg: str):
    print("[%s] %s" % (_now(), msg), flush=True)


def db_md5() -> str:
    h = hashlib.md5()
    with open(PROD_DB, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def insert_first_wins(table: str, key_cols: list, rows: list, source_tag: str,
                      cols: list, conn=None) -> dict:
    """首写优先落库：同 (code,trade_date) 已存在且 source 不同 → 跳过登记（R2 禁跨源混写）；
    同源 → 幂等 REPLACE；不存在 → INSERT。返回统计。"""
    own = conn or sqlite3.connect(str(PROD_DB))
    own.execute("PRAGMA busy_timeout=30000")
    ph = ",".join("?" * len(cols))
    sql = f"INSERT INTO {table}({','.join(cols)}) VALUES({ph})"
    ins = skip_diff_src = rep = 0
    skipped = []
    try:
        for r in rows:
            key = tuple(r[k] for k in key_cols)
            q = " AND ".join(f"{k}=?" for k in key_cols)
            ex = own.execute(
                f"SELECT source_tag FROM {table} WHERE {q}", key).fetchone()
            if ex and ex[0] != source_tag:
                skip_diff_src += 1
                skipped.append({"key": key, "exist_source": ex[0]})
                continue
            if ex:
                own.execute(f"DELETE FROM {table} WHERE {q}", key)
                rep += 1
            own.execute(sql, [r.get(c) for c in cols])
            ins += 1
        own.commit()
    except Exception:
        own.rollback()
        raise
    finally:
        if not conn:
            own.close()
    return {"inserted": ins, "replaced_same_src": rep,
            "skipped_diff_source": skip_diff_src, "skipped_sample": skipped[:20]}


def count_rows(table: str) -> int:
    con = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    con.close()
    return n


def write_json(name: str, obj):
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / name).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
