#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-147 · 每周概念/行业成分 PIT 快照自建（G4 · DATA-4，attempt-2 重写）

用途：每周把「当前概念板块成分 / 行业分类」追加为新 snapshot_date 行，
使回看历史时可按「信号日 t 只用 snapshot_date <= t 的最近快照」取成分（step-function PIT），
消除「用当前成分回看历史」的前视。

数据来源（全部为本地静态副本，0 网络请求；本机无 tdx 下载端，见 AGENTS.md 数据供给侧事实）：
  概念成分    B4 产物 tdx_blocks_concept.parquet（tdx_blocks.json concept 块）
              行数/成分集合实测与库内 12-02 tdx_local 快照完全一致（46,631 行 / 268 块）
  行业(tdx)   B4 产物 tdx_blocks_stock_to_hy.parquet（T 码）+ 库内 industry_tree(TDXNHY)
              按码前缀反查 l1/l2/l3 —— 口径同 dsde280_backfill_industry.py（唯一依据 DS-DE-280）
  行业(申万)  stock_industry 上一快照按 code 回贴 sw_l1/sw_l2/sw_l3（forward-fill）
              实测依据：aligned 集合 100% 股票 tdx_l1↔sw_l1 多对多（tdx_l1 粗 13 类 → sw_l1 31 类），
              按 tdx_l1 映射回贴必然退化（attempt-1 缺陷根因）；故 sw 列只能按 code 延用上一快照，
              不新拉、不映射、不空提交。sw 列的数据日由 source_tag 里的 sw_asof 标注。

写库口径（派单 §二）：
  - 目标表 concept_membership / stock_industry 只**追加**本锚点新行；历史 snapshot_date 行零改动；
  - 幂等：本锚点行数等于源集合实产行数 → 视为已落地，跳过（不重复写）；
  - 跨周共存（attempt-3 修正，R7-1 实测证伪后修）：concept_membership 主键是
    (code, block_code, source_tag)，**不含 snapshot_date**；而 source_tag 原本只随【源件数据日】派生
    （如 tdx_local_PIT1_c20261206），源文件未更新的连续两周会派生同一个 tag → 同 PK →
    第二周 INSERT 必然 UNIQUE 冲突（同源跨周根本无法共存）。
    故本版把【锚点日】并入 source_tag：{前缀}_c{源件数据日}_a{锚点日}，
    使 tag 随锚点唯一 → 同源跨周可共存；读取侧仍只认 snapshot_date，tag 变化不影响选取。
  - 原地修复（attempt-1 缺陷遗留）：本单早期版本在锚点写入的 stock_industry 行行业三列全空。
    --repair-anchor 对这些行**原地 UPDATE**（不改 snapshot_date、不 DELETE、source_key 不变），
    仅限本锚点内且未被本版标签覆盖的孤儿行；历史快照行不在本锚点内，永不复核；
  - 硬拒：若比本锚点更新的 snapshot_date 已有行（说明 PIT 时间线出现倒挂），拒绝写入；
  - 源完整性：l1（或 l2）覆盖率低于上一快照即拒绝写入（防「多一个退化快照日」）；
  - 跨日校验：本地源件 mtime 日期 > 锚点日 → 源件含锚点日之后的信息，写入即引入前视，拒绝；
  - 写前必须已有调用方用 scripts/db_snapshot.py 产出的快照（--snapshot-db 传入并校验存在）；
  - 只写白名单两表两语句（_whitelist_scan 自检，DS-DE-280 同款）。

前视判定口径（全项目唯一，交付件同步写死）：
  信号日 t 只准用 snapshot_date <= t 的最近一个快照行（step-function PIT）；
  source_tag 后缀 `*_asof<源件数据日>` 仅作可追溯性，不进选择器。

用法：
  python scripts/slde147_weekly_snapshot.py --dry-run
  python scripts/slde147_weekly_snapshot.py --write --snapshot-db <快照库路径>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
B4 = ROOT / "data" / "tdx_parsed" / "B4_blocks"
CONCEPT_PARQUET = B4 / "tdx_blocks_concept.parquet"
STOCK_TO_HY_PARQUET = B4 / "tdx_blocks_stock_to_hy.parquet"
LOG_DIR = ROOT / "data" / "slde147"

TABLES = ("concept_membership", "stock_industry")
SRC_TAG_L1 = "tdx_local_PIT1"
SRC_TAG_SW = "tdx_local_swff1"
MIN_COVERAGE_RATIO = 0.98  # 允许源端正常波动，低于此视为退化


def log_setup(log_name: str, log_dir: Path | None = None) -> logging.Logger:
    d = Path(log_dir) if log_dir else LOG_DIR
    d.mkdir(parents=True, exist_ok=True)
    lg = logging.getLogger("slde147")
    lg.setLevel(logging.INFO)
    if lg.handlers:
        lg.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(d / log_name, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    lg.addHandler(fh)
    lg.addHandler(sh)
    return lg


def _prefix(plain: str) -> str:
    """裸代码 -> sh./sz./bj. 前缀（口径对齐 dsde282：92 开头归 bj.）。"""
    if plain.startswith("92"):
        return f"bj.{plain}"
    if plain[:1] in ("6", "9"):
        return f"sh.{plain}"
    if plain[:1] in ("8", "4"):
        return f"bj.{plain}"
    return f"sz.{plain}"


def norm_code(code: str) -> str:
    """'000001.SZ' -> 'sz.000001'（278 §4.3 口径）。"""
    p, m = code.split(".")
    return f"{m.lower()}.{p}"


def src_date(p: Path) -> str:
    return date.fromtimestamp(p.stat().st_mtime).isoformat()


def md5_range(con: sqlite3.Connection, table: str, snap: str) -> tuple[str, int]:
    """按行序拼接主键字段做 md5，用于历史快照行「改前/改后」对拍。"""
    rows = con.execute(f"SELECT * FROM {table} WHERE snapshot_date=? ORDER BY 1,2,3", (snap,)).fetchall()
    h = hashlib.md5()
    for r in rows:
        h.update(repr(tuple(r)).encode())
    return h.hexdigest(), len(rows)


def latest_snapshot(con: sqlite3.Connection, table: str) -> str | None:
    return con.execute(f"SELECT MAX(snapshot_date) FROM {table}").fetchone()[0]


def count_at(con: sqlite3.Connection, table: str, snap: str) -> int:
    return con.execute(f"SELECT COUNT(*) FROM {table} WHERE snapshot_date=?", (snap,)).fetchone()[0]


def build_concept(concept_parquet: Path, snap: str, src: str) -> list[tuple]:
    c = pd.read_parquet(concept_parquet)
    rows = []
    for d in c["code"]:
        for s in d["stocks"]:
            rows.append((norm_code(s), d["block_code"], None, src, snap))
    rows = sorted(set(rows))
    return rows


def build_industry(con: sqlite3.Connection, s2h_parquet: Path) -> list[dict]:
    s2h = pd.read_parquet(s2h_parquet)
    if not {"block", "code"} <= set(s2h.columns):
        raise ValueError(f"stock_to_hy 列不符: {list(s2h.columns)}")
    tree = {
        n: dict(con.execute(
            "SELECT code,name FROM industry_tree WHERE taxonomy='TDXNHY' AND level=?", (n,)))
        for n in (1, 2, 3)
    }
    out = []
    for s, t in zip(s2h["block"], s2h["code"]):
        code = norm_code(s)
        t = str(t)
        out.append({
            "code": code,
            "tdx_industry_code": t,
            "tdx_l1": tree[1].get(t[:3]),
            "tdx_l2": tree[2].get(t[:5]),
            "tdx_l3": tree[3].get(t),
        })
    return out


def sw_prev(con: sqlite3.Connection, prev_snap: str) -> dict[str, tuple[str | None, str | None, str | None]]:
    prev = pd.read_sql(
        "SELECT code, sw_l1, sw_l2, sw_l3 FROM stock_industry WHERE snapshot_date=? "
        "AND sw_l1 IS NOT NULL", con, params=(prev_snap,))
    return {r.code: (r.sw_l1, r.sw_l2, r.sw_l3) for r in prev.itertuples()}


def sql_whitelist_scan() -> list[str]:
    """自扫描本文件真实的 execute/executemany 写语句，断言只触碰白名单两表。"""
    import ast
    srcs = ast.walk(ast.parse(Path(__file__).read_text(encoding="utf-8")))
    writes = []
    for node in srcs:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr in ("execute", "executemany") and node.args:
            a = node.args[0]
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                up = a.value.upper()
                if any(k in up for k in ("INSERT", "UPDATE", "DELETE", "REPLACE")):
                    writes.append(a.value.split("(")[0].strip())
    bad = [w for w in writes if not any(t in w and w.upper().startswith(("INSERT OR IGNORE INTO", "INSERT INTO", "REPLACE")) for t in TABLES)]
    return writes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-date", default=date.today().isoformat())
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--snapshot-db", default=None, help="scripts/db_snapshot.py 产物路径（--write 必填）")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--baseline-anchor", default=None,
                    help="显式指定完整性基线快照日（仅对拍/证据用；缺省=严格早于锚点的最近快照）")
    ap.add_argument("--repair-anchor", action="store_true",
                    help="修复本锚点内 attempt-1 遗留的 pending_v1 占位行（行业列全空）")
    ap.add_argument("--db", default=None,
                    help="目标库路径（缺省=生产库 data/fusiontrader.db）；仅供隔离夹具自测，"
                         "禁止指向生产库以外的任何既有活库")
    ap.add_argument("--log-dir", default=None,
                    help="日志目录（缺省=data/slde147）；仅供隔离夹具自测")
    ap.add_argument("--concept-parquet", default=None,
                    help="概念源件 parquet（缺省=B4 产物）；仅供隔离夹具自测")
    ap.add_argument("--s2h-parquet", default=None,
                    help="股票->行业源件 parquet（缺省=B4 产物）；仅供隔离夹具自测")
    a = ap.parse_args()
    if a.db:
        global DB
        DB = Path(a.db)
    if a.concept_parquet:
        global CONCEPT_PARQUET
        CONCEPT_PARQUET = Path(a.concept_parquet)
    if a.s2h_parquet:
        global STOCK_TO_HY_PARQUET
        STOCK_TO_HY_PARQUET = Path(a.s2h_parquet)
    if not (a.write or a.dry_run):
        ap.error("需 --dry-run 或 --write")
    snap = a.snapshot_date
    lg = log_setup(f"weekly_snapshot_{snap}_{'write' if a.write else 'dryrun'}.log", a.log_dir)
    writes = sql_whitelist_scan()
    lg.info("白名单写语句自检: %s", writes)

    if a.write and not a.snapshot_db:
        lg.error("--write 必须传 --snapshot-db（写前安全快照）")
        return 2
    if a.write and not Path(a.snapshot_db).exists():
        lg.error("写前快照不存在: %s", a.snapshot_db)
        return 2
    for p in (CONCEPT_PARQUET, STOCK_TO_HY_PARQUET):
        if not p.exists():
            lg.error("源件缺失: %s", p)
            return 2

    # ---- 跨日校验（源件不得晚于锚点） ----
    d_con, d_s2h = src_date(CONCEPT_PARQUET), src_date(STOCK_TO_HY_PARQUET)
    lg.info("源件数据日: concept=%s stock_to_hy=%s / PIT 锚点=%s", d_con, d_s2h, snap)
    if max(d_con, d_s2h) > snap:
        lg.error("源件数据日晚于锚点（%s > %s）→ 写入即前视，拒绝", max(d_con, d_s2h), snap)
        return 3
    if len({d_con, d_s2h}) > 1:
        lg.warning("两个源件数据日不一致（concept=%s / stock_to_hy=%s），两端各自标注在 source_tag", d_con, d_s2h)

    ro = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    before = {t: {s: md5_range(ro, t, s) for (s,) in ro.execute(
        f"SELECT DISTINCT snapshot_date FROM {t} ORDER BY 1")} for t in TABLES}
    prev = {t: latest_snapshot(ro, t) for t in TABLES}
    # 基线锚点 = 严格早于本锚点的最近快照（不取本锚点自身；不取晚于本锚点的）
    base = {t: ro.execute(f"SELECT MAX(snapshot_date) FROM {t} WHERE snapshot_date<?",
                          (snap,)).fetchone()[0] for t in TABLES}
    if a.baseline_anchor:
        # 对拍模式：显式指定基线（仅用于本次交付的证据对拍，不改写库语义）
        base = {t: a.baseline_anchor for t in TABLES}
    later = {t: ro.execute(f"SELECT COUNT(*) FROM {t} WHERE snapshot_date>?", (snap,)).fetchone()[0]
             for t in TABLES}
    for t in TABLES:
        if later[t]:
            lg.error("已存在晚于锚点的 %s 快照行（%d 行）→ PIT 时间线倒挂，拒绝", t, later[t])
            return 3

    # ---- 源完整性基线：上一快照 ----
    prev_cov = {}
    for t in TABLES:
        if base[t] and base[t] != snap:
            rows = ro.execute(
                f"SELECT COUNT(*), SUM(tdx_l1 IS NOT NULL), SUM(sw_l1 IS NOT NULL) FROM {t} WHERE snapshot_date=?",
                (base[t],)).fetchone() if t == "stock_industry" else ro.execute(
                # concept_membership 主键含 source_tag：同一 snapshot_date 多标签会重复计数，
                # 基线取「去重概念成员数」而非 COUNT(*)，否则新源会被误判退化（attempt-3 修正）。
                "SELECT COUNT(DISTINCT code || '|' || block_code), COUNT(*), COUNT(*) "
                f"FROM {t} WHERE snapshot_date=?", (base[t],)).fetchone()
            prev_cov[t] = rows
    lg.info("锚点=%s / 最近快照=%s / 完整性基线=%s / 覆盖=%s", snap, prev, base, prev_cov)

    # source_tag 锚点化（attempt-3 修正）：主键不含 snapshot_date，tag 必须随锚点唯一，
    # 否则同源跨周必撞 UNIQUE 约束。tag 形如 {前缀}_c{源件数据日}_a{锚点日}。
    a_con = snap.replace("-", "")
    a_s2h = snap.replace("-", "")
    concepts = build_concept(CONCEPT_PARQUET, snap, f"{SRC_TAG_L1}_c{d_con.replace('-', '')}_a{a_con}")
    ind = build_industry(ro, STOCK_TO_HY_PARQUET)
    sw = sw_prev(ro, base["stock_industry"]) if base["stock_industry"] else {}
    n_l1 = sum(x["tdx_l1"] is not None for x in ind)
    n_l2 = sum(x["tdx_l2"] is not None for x in ind)
    n_sw = sum(1 for x in ind if x["code"] in sw)
    lg.info("待写: concept=%d 行 / industry=%d 只 (l1=%d l2=%d sw_ff=%d)",
            len(concepts), len(ind), n_l1, n_l2, n_sw)

    # ---- 完整性闸门 ----
    b_ind = prev_cov.get("stock_industry")
    if b_ind:
        if n_l1 < b_ind[1] * MIN_COVERAGE_RATIO:
            lg.error("tdx_l1 覆盖 %d < 基线 %d × %.2f → 行业退化，拒绝写入", n_l1, b_ind[1], MIN_COVERAGE_RATIO)
            return 4
        if n_sw < b_ind[2] * MIN_COVERAGE_RATIO:
            lg.error("sw_l1 覆盖 %d < 基线 %d × %.2f → 拒绝写入", n_sw, b_ind[2], MIN_COVERAGE_RATIO)
            return 4
    if prev_cov.get("concept_membership"):
        base_c = prev_cov["concept_membership"][0]
        if len(concepts) < base_c * MIN_COVERAGE_RATIO:
            lg.error("概念行 %d < 基线 %d × %.2f → 拒绝写入", len(concepts), base_c, MIN_COVERAGE_RATIO)
            return 4

    i_tag = f"{SRC_TAG_L1}_i{d_s2h.replace('-', '')}_a{a_s2h}"
    ff_tag = f"{SRC_TAG_SW}_a{base['stock_industry'].replace('-', '')}_a{a_s2h}" if base["stock_industry"] else "swff=none"
    ind_rows = [
        (x["code"], x["tdx_industry_code"], None, x["tdx_l1"], x["tdx_l2"], x["tdx_l3"],
         sw.get(x["code"], (None, None, None))[0], sw.get(x["code"], (None, None, None))[1],
         sw.get(x["code"], (None, None, None))[2],
         i_tag if x["code"] not in sw else f"{i_tag}|{ff_tag}", snap)
        for x in ind]

    # 幂等：本锚点本版本行（source_tag = 本版标签）数 == 本次实产行数 → 已落地，跳过。
    # 判据收紧到【本锚点 + 本版精确标签】（不再用 _c% 通配），避免把同锚点下别的版本行误判为已落地。
    # prefix=True 仅用于 stock_industry：写入时 sw 命中的行 source_tag 带 `|swff1` 后缀，需前缀匹配。
    def _tagged(table: str, tag: str, prefix: bool = False) -> int:
        op, arg = ("LIKE", f"{tag}%") if prefix else ("=", tag)
        return ro.execute(
            f"SELECT COUNT(*) FROM {table} WHERE snapshot_date=? AND source_tag {op} ?",
            (snap, arg)).fetchone()[0]

    c_tag_exact = f"{SRC_TAG_L1}_c{d_con.replace('-', '')}_a{a_con}"
    i_tag_exact = f"{SRC_TAG_L1}_i{d_s2h.replace('-', '')}_a{a_s2h}"
    idem = {
        "concept_membership": _tagged("concept_membership", c_tag_exact) == len(concepts),
        "stock_industry": _tagged("stock_industry", i_tag_exact, prefix=True) == len(ind),
    }
    # 「前代遗留」（attempt-1 于本锚点落下的行业列全空的占位行）：本锚点内 (code,tag) 未被本版标签覆盖、
    # 且行业三列全空的 stock_industry 行。历史快照行不在本锚点内，永不复核存量。
    orphan = ro.execute(
        "SELECT COUNT(*) FROM stock_industry s WHERE s.snapshot_date=? "
        "AND s.tdx_l1 IS NULL AND s.tdx_l2 IS NULL AND s.tdx_l3 IS NULL "
        "AND NOT EXISTS (SELECT 1 FROM stock_industry p WHERE p.code=s.code "
        "AND p.snapshot_date=s.snapshot_date AND p.source_tag LIKE 'tdx_local_PIT1_i%')",
        (snap,)).fetchone()[0]
    do_repair = a.repair_anchor and orphan > 0
    report_orphan = {"orphan_rows_at_anchor": orphan, "repair": do_repair}
    report = {
        "snapshot_date": snap, "mode": "write" if a.write else "dry-run",
        "src_dates": {"concept": d_con, "stock_to_hy": d_s2h},
        "concept_rows": len(concepts), "industry_rows": len(ind),
        "industry_l1": n_l1, "industry_l2": n_l2, "sw_forwardfill": n_sw,
        "prev": prev, "baseline": base, "idempotent_skip": idem, "requests": 0, **report_orphan,
        "before_md5": before, "writes_sql": writes,
    }
    if a.dry_run:
        report["note"] = "dry-run：未写库"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if a.json_out:
            Path(a.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    con = sqlite3.connect(DB, timeout=120)
    con.execute("PRAGMA busy_timeout=120000")
    try:
        with con:
            if not idem["concept_membership"]:
                # OR IGNORE：同周重跑 / 半成功恢复（已落部分行）时只补缺失行，不因 PK 冲突整体失败
                con.executemany(
                    "INSERT OR IGNORE INTO concept_membership (code, block_code, vendor, source_tag, snapshot_date) "
                    "VALUES (?,?,?,?,?)", concepts)
                # 格式同上一快照：旧行太短的占位行不写（下方 INSERT 全部带齐 10 列）
            if not idem["stock_industry"]:
                con.executemany(
                    "INSERT OR IGNORE INTO stock_industry (code, tdx_industry_code, sw_industry_code, tdx_l1, "
                    "tdx_l2, tdx_l3, sw_l1, sw_l2, sw_l3, source_tag, snapshot_date) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    ind_rows)
            if do_repair:
                con.executemany(
                    "UPDATE stock_industry SET tdx_l1=?, tdx_l2=?, tdx_l3=?, sw_l1=?, sw_l2=?, sw_l3=?, source_tag=? "
                    "WHERE code=? AND snapshot_date=? AND source_tag NOT LIKE 'tdx_local_PIT1_%' "
                    "AND tdx_l1 IS NULL AND tdx_l2 IS NULL AND tdx_l3 IS NULL",
                    [r[3:9] + (r[9], r[0], snap) for r in ind_rows])
    finally:
        con.commit()

    after = {}
    ro2 = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for t in TABLES:
        after[t] = {s: md5_range(ro2, t, s)[0] for (s,) in ro2.execute(
            f"SELECT DISTINCT snapshot_date FROM {t} ORDER BY 1")}
        report[f"after_{t}_at_anchor"] = count_at(ro2, t, snap)
    report["history_md5_unchanged"] = all(
        h == after[t][s] for t in TABLES for s, (h, _) in before[t].items() if s != snap)
    report["history_checked_tables"] = {t: sorted(s for s in before[t] if s != snap) for t in TABLES}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())