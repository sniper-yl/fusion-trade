# -*- coding: utf-8 -*-
"""SL-DE-150 · 读取侧 step-function PIT 快照选择器（只读）。

背景（派单-SL-DE-150 §零-A）：
  SL-DE-147 落地了「写入侧快照自建」，但读取侧缺 PIT 选择器，存量读取方
  （`web/server.py` 的 `/api/sector?mode=stock`）直接 `SELECT ... WHERE code=?`
  再 `fetchone()`，跨多个 snapshot_date 命中 PK 索引序最早的旧行（如 `bj.920000`
  取到 2026-11-11），概念计数跨快照日重复计数。本模块提供统一的 step-function 选择：
  **信号日 t 只准用 `snapshot_date <= t` 的最近一个快照行**，任何未来快照行（> t）
  一律不得进入结果；t 早于最早快照 → `available=False` 且零行（不取最早行充数、不抛异常）。

设计约束（派单 §三）：
  * 生产库全程**只读**：调用方传入只读 URI 连接；本模块只做 SELECT，绝不写。
  * 不绑定具体表结构以外的假设：`concept_membership` 主键 `(code, block_code, source_tag)`
    不含 snapshot_date；`stock_industry` 主键 `(code, snapshot_date)`。两者都以 `snapshot_date`
    列做 step-function 选取，但「同快照日多行」语义不同，故两个选择函数分别实现。
"""
from __future__ import annotations

import sqlite3
from typing import Any

DEFAULT_ASOF = None  # None → 由调用方传今天；本模块不擅自取「今天」以免测试不确定


def _norm_date(d: str) -> str:
    """归一日期为 `YYYY-MM-DD`。接受 `YYYY-MM-DD` / `YYYYMMDD`。空串按 ValueError。"""
    s = str(d).strip()
    if not s:
        raise ValueError("as_of 不能为空")
    if "-" in s:
        return s
    if len(s) == 8 and s.isdigit():
        return f"{s[0:4]}-{s[4:6]}-{s[6:8]}"
    raise ValueError(f"无法识别日期格式: {d!r}（支持 YYYY-MM-DD / YYYYMMDD）")


def select_concept_membership(
    conn: sqlite3.Connection, code: str, as_of: str, *, block_table: str = "concept_block"
) -> dict[str, Any]:
    """PIT 选取某 code 在 `as_of` 时点的概念成分（step-function）。

    规则：
      1. 先求 `eff = max(snapshot_date) WHERE snapshot_date <= as_of`（本 code 范围内）。
         — 若本 code 在该时点前无任何快照 → `available=False`、`concepts=[]`、`snapshot_date=None`。
      2. 仅返回 `snapshot_date == eff` 的行，并按 **(code, block_code) 去重**：同一快照日内
         同一 (code, block_code) 若有多 source_tag/vendor，只保留 1 行（代表行取 `source_tag`/`vendor`
         字典序最小者，其余作为冲突归档），跨快照日**不重复**、**不含未来行**。
      3. `concept_cnt` 为去重后的行数；另立 `vendor_conflict_cnt`（冲突组数）、
         `source_row_cnt`（去重前线性行数）留档，每条概念行自带 `vendor_conflicts`（该概念
         同一快照日内的 source 行数，>=1）。

    返回：
      {"available": bool, "as_of": str, "snapshot_date": eff|None,
       "concepts": [ {block_code, block_name, vendor, source_tag, snapshot_date,
                      vendor_conflicts}, ... ],
       "concept_cnt": int, "vendor_conflict_cnt": int, "source_row_cnt": int}

    只读：仅执行 SELECT，不写。
    """
    t = _norm_date(as_of)
    eff_row = conn.execute(
        "SELECT MAX(snapshot_date) FROM concept_membership "
        "WHERE code=? AND snapshot_date IS NOT NULL AND snapshot_date<=?",
        (code, t),
    ).fetchone()
    eff = eff_row[0] if eff_row else None
    if eff is None:
        return {
            "available": False,
            "as_of": t,
            "snapshot_date": None,
            "concepts": [],
            "concept_cnt": 0,
            "vendor_conflict_cnt": 0,
            "source_row_cnt": 0,
        }
    rows = conn.execute(
        f"""SELECT m.block_code, b.block_name, m.vendor, m.source_tag, m.snapshot_date
            FROM concept_membership m
            LEFT JOIN {block_table} b ON m.block_code=b.block_code
            WHERE m.code=? AND m.snapshot_date=?
            ORDER BY m.block_code""",
        (code, eff),
    ).fetchall()
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(r[0], []).append(r)
    concepts = []
    vendor_conflict_cnt = 0
    for block_code in sorted(groups):
        rs = groups[block_code]
        # 代表行：按 (source_tag, vendor) 字典序取第一条，确定性输出
        rep = sorted(rs, key=lambda x: ((x[3] or ""), (x[2] or "")))[0]
        n_src = len(rs)
        if n_src > 1:
            vendor_conflict_cnt += 1
        concepts.append(
            {
                "block_code": rep[0],
                "block_name": rep[1],
                "vendor": rep[2],
                "source_tag": rep[3],
                "snapshot_date": rep[4],
                "vendor_conflicts": n_src,
            }
        )
    return {
        "available": True,
        "as_of": t,
        "snapshot_date": eff,
        "concepts": concepts,
        "concept_cnt": len(concepts),
        "vendor_conflict_cnt": vendor_conflict_cnt,
        "source_row_cnt": len(rows),
    }


def select_stock_industry(
    conn: sqlite3.Connection, code: str, as_of: str
) -> dict[str, Any]:
    """PIT 选取某 code 在 `as_of` 时点的行业映射（step-function）。

    规则（与 `stock_industry` 主键 `(code, snapshot_date)` 一致）：
      1. `eff = max(snapshot_date) WHERE code=? AND snapshot_date<=as_of`；
         无 → `available=False`、`industry=None`。
      2. 仅取 `snapshot_date == eff` 的那一行（PK 保证唯一；如异常多行取第一条并在 `multi_rows` 记数）。

    返回：
      {"available": bool, "as_of": str, "snapshot_date": eff|None,
       "industry": {tdx_l1..sw_l3, source_tag, snapshot_date}|None,
       "multi_rows": int}

    只读：仅 SELECT。
    """
    t = _norm_date(as_of)
    eff_row = conn.execute(
        "SELECT MAX(snapshot_date) FROM stock_industry "
        "WHERE code=? AND snapshot_date IS NOT NULL AND snapshot_date<=?",
        (code, t),
    ).fetchone()
    eff = eff_row[0] if eff_row else None
    if eff is None:
        return {
            "available": False,
            "as_of": t,
            "snapshot_date": None,
            "industry": None,
            "multi_rows": 0,
        }
    cols = ("code", "tdx_l1", "tdx_l2", "tdx_l3", "sw_l1", "sw_l2", "sw_l3",
            "source_tag", "snapshot_date")
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT code, tdx_l1, tdx_l2, tdx_l3, sw_l1, sw_l2, sw_l3, source_tag, snapshot_date "
        "FROM stock_industry WHERE code=? AND snapshot_date=? ORDER BY snapshot_date DESC",
        (code, eff),
    ).fetchall()
    if not rows:
        return {
            "available": False,
            "as_of": t,
            "snapshot_date": None,
            "industry": None,
            "multi_rows": 0,
        }
    industry = {k: rows[0][k] for k in cols}
    return {
        "available": True,
        "as_of": t,
        "snapshot_date": eff,
        "industry": industry,
        "multi_rows": len(rows),
    }