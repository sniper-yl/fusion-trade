# -*- coding: utf-8 -*-
"""
SL-DE-155 · 分钟线历史库补归档与每日归档接线（数据工程）

按 DS-AR-030「收盘后归档进历史库、两库各自保留标记、实时库不删数据」口径：

1. 补归档 2026-11-10 至最新交易日：从本地全量 .lc1/.lc5 源归档到
   data/store_str_minute_history.db 的 min_bar（INSERT OR REPLACE，PK 幂等）。
2. 每日归档接线：--daily 按历史库 sync_state.last_synced_date 补缺口。

源选择裁定（阶段0 precheck 已核实）：
  实时库 min_bar 为抽样残卷（2026-12-30 仅 600 只代码 vs 全市场约 5597 只），
  故数值源必须改用本地全量 .lc1/.lc5（/home/super/tdx_data/new_tdx/vipdoc，
  经 scripts/parse_minute_store.parse_lc_file 解析）。

写库标签（与历史库 11-09 基线一致，禁第三套）：
  vendor='tdx_local'，source='post_close'，level_tag='fact_retention'
  （禁写 'realtime'/'advice' 标签进历史库）。

红线遵守：
  - 历史库只追加/幂等更新区间行，禁重建、禁 VACUUM、禁 DROP。
  - 实时库零写、零 DELETE。
  - 一切只读查询带 trade_date 条件（走 idx_min_bar_trade_date），禁全表 COUNT(*)。
  - 写库前表级快照由 --snapshot 完成（sync_state + min_bar 切片，backup_scope_check PASS）。

用法（必须用 .venv/bin/python，禁裸 python3/python）：
  .venv/bin/python scripts/slde155_archive_minute_history.py --precheck
  .venv/bin/python scripts/slde155_archive_minute_history.py --archive [--from 2026-11-10] [--to 2026-12-30] [--dry-run]
  .venv/bin/python scripts/slde155_archive_minute_history.py --daily [--dry-run]
  .venv/bin/python scripts/slde155_archive_minute_history.py --snapshot
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from parse_minute_store import (  # noqa: E402
    RECORD_FMT,
    RECORD_SIZE,
    decode_date,
    decode_time,
    parse_lc_file,
)


def parse_lc_range(path: Path, freq: str, market: str, code: str, d0: str, d1: str):
    """高效日期范围解析：通达信 .lc1/.lc5 按时间升序，超过 d1 可提前 break。

    与 parse_lc_file 同口径（open>0 过滤、decode 照抄 +2004），仅加日期裁剪。
    返回 (rows, open_zero_count)；rows 元素同 parse_lc_file 13 列。
    """
    import struct

    rows = []
    open_zero = 0
    data = path.read_bytes()
    n = len(data) // RECORD_SIZE
    ingested_at = datetime.now().isoformat(timespec="seconds")
    for i in range(n):
        chunk = data[i * RECORD_SIZE:(i + 1) * RECORD_SIZE]
        d, t, o, h, l, c, amt, vol, extra = struct.unpack(RECORD_FMT, chunk)
        trade_date = decode_date(d)
        if trade_date is None:
            continue
        if trade_date > d1:
            break  # 时间升序，已过目标区间上界
        if trade_date < d0:
            continue
        bar_time = decode_time(t)
        if o is not None and o <= 0:
            open_zero += 1
            continue
        rows.append((code, market, freq, trade_date, bar_time, o, h, l, c,
                     amt, vol, ingested_at, str(path)))
    return rows, open_zero

# ---- 唯一权威路径（AGENTS.md §一）----
HISTORY_DB = PROJECT_ROOT / "data" / "store_str_minute_history.db"
REALTIME_DB = PROJECT_ROOT / "data" / "store_sys_realtime.db"
TDX_BASE = Path(os.environ.get("TDX_DIR", "/home/super/tdx_data/new_tdx"))
VIPDOC = TDX_BASE / "vipdoc"

# ---- 写库标签白名单（与 11-09 基线一致，A5 零第三套）----
VENDOR = "tdx_local"
SOURCE = "post_close"
LEVEL_TAG = "fact_retention"

# ---- 目标区间（派单 §一：补归档 2026-11-10 至最新交易日）----
DEFAULT_FROM = "2026-11-10"
# 历史库 11-09 基线为最大日，11-10 起为断档

# ---- 单日截面完整度门禁（R5：防抽样残卷假闭环）----
# 全市场股票文件数约 5597（1m）/5599（5m），0.6 阈值为宽严适度（抽样 600 只必然被拦）。
CROSS_SECTION_THRESHOLD = 0.60

# 市场/目录映射：.lc1 在 minline/，.lc5 在 fzline/
MARKET_DIRS = {
    "sh": ("minline", "fzline"),
    "sz": ("minline", "fzline"),
    "bj": ("minline", "fzline"),
}


def _is_stock(code: str) -> bool:
    """非指数股票代码（排除指数/基金/转债/权证）。"""
    if code.startswith("sh"):
        return code.startswith("sh6")
    if code.startswith("sz"):
        return code.startswith(("sz00", "sz30"))
    if code.startswith("bj"):
        return True
    return False


def list_stock_files(market: str, sub: str, freq: str) -> list[Path]:
    """列出某市场某子目录的股票 .lc1/.lc5 文件（按代码排序，稳定）。"""
    d = VIPDOC / market / sub
    if not d.exists():
        return []
    ext = ".lc1" if freq == "1m" else ".lc5"
    return sorted(p for p in d.glob(f"*{ext}") if _is_stock(p.stem))


def collect_stock_files(freq: str) -> list[tuple[str, str, Path]]:
    """返回 [(market, code, path)]，按市场、代码排序，含全部非指数股票。"""
    sub = "minline" if freq == "1m" else "fzline"
    out = []
    for market in ("sh", "sz", "bj"):
        for p in list_stock_files(market, sub, freq):
            out.append((market, p.stem, p))
    return out


def get_trading_days() -> list[str]:
    """权威交易日序列：用上证指数 sh000001.lc5（指数每个交易日都有数据）。"""
    p = VIPDOC / "sh" / "fzline" / "sh000001.lc5"
    if not p.exists():
        raise FileNotFoundError(f"交易日历源缺失: {p}")
    rows, _ = parse_lc_range(p, "5m", "sh", "sh000001", "2000-01-01", "9999-12-31")
    return sorted({r[3] for r in rows})


def hist_conn() -> sqlite3.Connection:
    """历史库只读连接（WAL 活库：禁 immutable=1，否则读到检查点中间态会报 malformed）。

    仍为只读：mode=ro + PRAGMA query_only=ON；所有查询按 trade_date 有界，禁全表扫。
    """
    con = sqlite3.connect(f"file:{HISTORY_DB}?mode=ro", uri=True, timeout=120)
    con.execute("PRAGMA query_only=ON")
    return con


def open_hist_write(busy_timeout_ms: int = 120000) -> sqlite3.Connection:
    """写历史库（只追加/幂等更新，禁重建；busy_timeout 防 82G 库长事务竞争）。"""
    con = sqlite3.connect(str(HISTORY_DB), timeout=busy_timeout_ms / 1000.0)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    # 派单 §一.2：默认 busy_timeout >= 120s；R3② 允许 --timeout 传入短超时做锁竞争反例
    con.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
    return con


class ArchiveLock:
    """文件锁防同日重入并行写（派单 §一.2；锁文件 data/minute_archive/archive.lock）。"""

    def __init__(self, lock_path: Path | None = None):
        self.lock_path = lock_path or (
            PROJECT_ROOT / "data" / "minute_archive" / "archive.lock")
        self.fd = None

    def __enter__(self):
        import fcntl
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = open(self.lock_path, "w")
        fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return self

    def __exit__(self, *exc):
        import fcntl
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            self.fd.close()
            self.fd = None


def hist_max_date(con: sqlite3.Connection) -> str | None:
    return con.execute("SELECT MAX(trade_date) FROM min_bar").fetchone()[0]


def hist_sync_state(con: sqlite3.Connection) -> dict:
    d = {}
    for row in con.execute("SELECT freq, last_synced_date, rows, note FROM sync_state"):
        d[row[0]] = {"last_synced_date": row[1], "rows": row[2], "note": row[3]}
    return d


def count_range(con: sqlite3.Connection, d0: str, d1: str, freq: str) -> int:
    """有界 COUNT（走 idx_min_bar_trade_date，禁全表扫）。"""
    return con.execute(
        "SELECT COUNT(*) FROM min_bar WHERE trade_date BETWEEN ? AND ? AND freq=?",
        (d0, d1, freq),
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# 阶段0：只读重叠预查（--precheck）
# ---------------------------------------------------------------------------
def do_precheck(out_dir: str | Path | None = None) -> dict:
    """阶段0 只读重叠预查。

    out_dir：报告落点。默认生产 `data/slde155/`；单测必须传 `tmp_path`
    以隔离 PROJECT_ROOT，严禁写生产证据目录（A8）。
    """
    days = get_trading_days()
    tgt = [d for d in days if d >= DEFAULT_FROM]
    con = hist_conn()
    hist_max = hist_max_date(con)
    # A6 合规：实时库只读 mode=ro + query_only=ON（禁 immutable=1 读活库）
    rt = sqlite3.connect(f"file:{REALTIME_DB}?mode=ro", uri=True, timeout=60)
    rt.execute("PRAGMA query_only=ON")

    # 实时库最新交易日（有界）
    rt_max = rt.execute("SELECT MAX(trade_date) FROM min_bar").fetchone()[0]
    # 实时库最新日覆盖（源选择证据：抽样残卷判定）
    rt_codes = rt.execute(
        "SELECT COUNT(DISTINCT code) FROM min_bar WHERE trade_date=? AND freq='1m'",
        (rt_max,),
    ).fetchone()[0]

    # 历史库各目标日已有（有界，走索引）
    hist_has = {}
    for d in tgt:
        c1 = count_range(con, d, d, "1m")
        c5 = count_range(con, d, d, "5m")
        hist_has[d] = {"1m": c1, "5m": c5}

    # 本地源文件数（全量基准）
    n1m = len(collect_stock_files("1m"))
    n5m = len(collect_stock_files("5m"))

    # 预计写入行数：目标日数 × 常规根数（240/48）× 全市场票数（粗估，不含停牌）
    est_1m = len(tgt) * 240 * n1m
    est_5m = len(tgt) * 48 * n5m

    # 源选择裁定
    full_market = n1m  # 全市场股票文件数
    rt_full = rt_codes >= full_market * 0.8  # 实时库全量判定（≥80% 才可）
    source_choice = "local_lc" if not rt_full else "realtime_db"

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "target_from": DEFAULT_FROM,
        "target_days": tgt,
        "target_count": len(tgt),
        "hist_max_trade_date": hist_max,
        "rt_max_trade_date": rt_max,
        "rt_latest_day_codes": rt_codes,
        "hist_has_per_day": hist_has,
        "overlap_days": [d for d, v in hist_has.items() if v["1m"] > 0 or v["5m"] > 0],
        "local_stock_files_1m": n1m,
        "local_stock_files_5m": n5m,
        "est_rows_1m": est_1m,
        "est_rows_5m": est_5m,
        "est_rows_total": est_1m + est_5m,
        "source_choice": source_choice,
        "source_choice_reason": (
            "实时库 min_bar 为抽样残卷（最新日仅 %d 只代码 vs 全市场约 %d 只），"
            "改用本地全量 .lc1/.lc5" % (rt_codes, full_market)
            if not rt_full
            else "实时库 min_bar 经核实为全市场全量且与本地源一致，按实时库归档"
        ),
        "hist_sync_state": hist_sync_state(con),
        "snapshot_paths": {
            "sync_state": str(PROJECT_ROOT / "data" / "slde155" / "snap_sync_state.db"),
            "min_bar_slice": str(PROJECT_ROOT / "data" / "slde155" / "snap_minbar_slice.db"),
        },
    }
    con.close()
    rt.close()

    d = Path(out_dir) if out_dir else (PROJECT_ROOT / "data" / "slde155")
    out = d / "precheck_overlap.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


# ---------------------------------------------------------------------------
# 归档（--archive / --daily）
# ---------------------------------------------------------------------------
def _bar_rows_valid(rows: list, freq: str, date: str) -> dict:
    """A5 字段口径 + OHLC 断言统计（源自身异常如实报告，不拦截不造数）。"""
    n = len(rows)
    bad_prefix = sum(1 for r in rows if not (r[0].startswith(("sh", "sz", "bj"))))
    bad_ohlc = 0
    for r in rows:
        o, h, l, c = r[5], r[6], r[7], r[8]
        if not (h >= max(o, c) and l <= min(o, c)):
            bad_ohlc += 1
    return {"date": date, "freq": freq, "rows": n, "bad_prefix": bad_prefix, "bad_ohlc": bad_ohlc}


def archive_range(d0: str, d1: str, dry_run: bool, daily_mode: bool, limit_n: int = 0,
                  busy_timeout_ms: int = 120000, require_snapshot: bool = True,
                  snap_dir: str | Path | None = None,
                  cross_section_threshold: float = CROSS_SECTION_THRESHOLD) -> dict:
    days = get_trading_days()
    tgt = [d for d in days if d0 <= d <= d1]
    if not tgt:
        return {"status": "no_target_days", "message": f"{d0}~{d1} 无交易日"}
    print(f"[archive] 目标区间 {d0}~{d1} 交易日数={len(tgt)}")

    # R4③ fail-closed：真实写库前必须有有效写前快照（缺失/quick_check 失败拒写）
    if not dry_run:
        ok_snap, snap_msg = verify_write_snapshot(required=require_snapshot, snap_dir=snap_dir)
        print(f"[archive] 写前快照校验: {'ok' if ok_snap else 'FAIL'} - {snap_msg}")
        if not ok_snap:
            return {"status": "refuse_no_snapshot", "message": snap_msg}

    files_1m = collect_stock_files("1m")
    files_5m = collect_stock_files("5m")
    total_files = len(files_1m) + len(files_5m)
    print(f"[archive] 本地源文件 1m={len(files_1m)} 5m={len(files_5m)}")

    con = open_hist_write(busy_timeout_ms=busy_timeout_ms)
    ingest_at = datetime.now().isoformat(timespec="seconds")

    # 逐日统计（用于门禁与 postcheck）
    day_stats = {d: {"1m": 0, "5m": 0, "1m_rows": 0, "5m_rows": 0} for d in tgt}
    per_file_stats = []  # 对拍/审计用（每票每日行数，抽样）

    processed = 0
    for freq, files in (("1m", files_1m), ("5m", files_5m)):
        for market, code, path in files:
            if limit_n and processed >= limit_n:
                break
            try:
                rows, open_zero = parse_lc_range(path, freq, market, code, d0, d1)
            except Exception as e:
                print(f"  WARN parse {path}: {e}")
                continue
            sel = rows  # parse_lc_range 已按 [d0,d1] 裁剪
            if not sel:
                processed += 1
                continue
            if not dry_run:
                # INSERT OR REPLACE（PK: code,freq,trade_date,bar_time）
                payload = []
                for r in sel:
                    payload.append((
                        r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
                        r[9], r[10], ingest_at, r[12], VENDOR, SOURCE, LEVEL_TAG,
                    ))
                con.executemany(
                    "INSERT OR REPLACE INTO min_bar"
                    "(code,market,freq,trade_date,bar_time,open,high,low,close,"
                    "amount,volume,ingested_at,source_file,vendor,source,level_tag)"
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    payload,
                )
                con.commit()
            # 逐日统计：行数按行计，代码数按票计（一票一日一代码）
            for r in sel:
                day_stats[r[3]][f"{freq}_rows"] += 1
            for d in {r[3] for r in sel}:
                day_stats[d][freq] += 1
            processed += 1
            if processed % 500 == 0:
                print(f"  ... {processed}/{total_files} 文件")
    con.close()

    print(f"[archive] 完成，处理文件={processed}")

    # 单日截面完整度门禁（R5）：代码数不足 → 告警拒推该日
    gate_result = {}
    n1m = len(files_1m)
    n5m = len(files_5m)
    for d in tgt:
        c1 = day_stats[d]["1m"]
        c5 = day_stats[d]["5m"]
        ok1 = c1 >= n1m * cross_section_threshold
        ok5 = c5 >= n5m * cross_section_threshold
        gate_result[d] = {
            "codes_1m": c1, "codes_5m": c5,
            "gate_1m_ok": ok1, "gate_5m_ok": ok5,
            "pass": ok1 and ok5,
        }
        if not (ok1 and ok5):
            print(f"  [GATE] {d} 截面不足: 1m={c1}/{n1m} 5m={c5}/{n5m} → 拒推 sync_state")

    gate_failed_days = [d for d in tgt if not gate_result[d]["pass"]]
    return {
        # R5：门禁失败返回显式异常状态（main 据此非 0 退出，sync_state 停在失败日前一通过日）
        "status": "gate_failed" if gate_failed_days else "ok",
        "gate_failed_days": gate_failed_days,
        "target_days": tgt,
        "day_stats": day_stats,
        "gate": gate_result,
        "processed_files": processed,
    }


def update_sync_state(days: list, gate: dict, freq: str) -> str | None:
    """推 sync_state.last_synced_date 至最后一个门禁通过的交易日。"""
    last_ok = None
    for d in days:
        if gate[d]["pass"]:
            last_ok = d
        else:
            break  # 一旦某日门禁失败，其后不再推（保持保守）
    return last_ok


# ---------------------------------------------------------------------------
# 快照（--snapshot，写库前表级快照）
# ---------------------------------------------------------------------------
def do_snapshot(snap_d0: str = DEFAULT_FROM, snap_d1: str = "9999-12-31",
                out_dir: str | Path | None = None) -> dict:
    """写前表级快照：
    - sync_state：标准表级快照（db_snapshot.py --tables sync_state）
    - min_bar：受影响切片表级快照（独立快照库文件）。重叠=0 → 空结构库
      （只追加区间无旧行被覆盖，切片体积应 < 1MB；禁整表复制 82G）。
    零修改 db_snapshot.py / backup_scope_check.py（派单 §二-B）。
    """
    import subprocess

    d = Path(out_dir) if out_dir else (PROJECT_ROOT / "data" / "slde155")
    d.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 1) sync_state 标准表级快照
    snap_sync = d / f"snap_sync_state_{ts}.db"
    r1 = subprocess.run(
        [str(PROJECT_ROOT / ".venv/bin/python"), "scripts/db_snapshot.py",
         "--db", str(HISTORY_DB), "--tables", "sync_state",
         "--out-dir", str(d), "--prefix", f"snap_sync_state_{ts}"],
        capture_output=True, text=True, cwd=str(PROJECT_ROOT),
    )
    print("snapshot sync_state rc=", r1.returncode)
    print(r1.stdout[-1500:])
    if r1.stderr:
        print(r1.stderr[-800:])

    # 2) min_bar 受影响切片表级快照：按重叠区间复制行（生产重叠=0 → 空结构库；
    #    tmp 重叠>0 → 非空含旧值行，可回滚还原，R2）
    snap_slice = d / f"snap_minbar_slice_{ts}.db"
    if snap_slice.exists():
        snap_slice.unlink()
    con = sqlite3.connect(str(snap_slice))
    src = hist_conn()
    ddl = src.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='min_bar'"
    ).fetchone()[0]
    idxs = src.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='min_bar'"
    ).fetchall()
    con.execute(ddl)
    for (sql,) in idxs:
        if sql:
            con.execute(sql)
    # 复制重叠区间行（仅 d0~d1 目标区间；生产该区间为空 → 0 行）
    rows = src.execute(
        "SELECT code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,"
        "ingested_at,source_file,vendor,source,level_tag FROM min_bar "
        "WHERE trade_date BETWEEN ? AND ? ORDER BY code,bar_time",
        (snap_d0, snap_d1),
    ).fetchall()
    if rows:
        con.executemany(
            "INSERT INTO min_bar(code,market,freq,trade_date,bar_time,open,high,low,close,"
            "amount,volume,ingested_at,source_file,vendor,source,level_tag)"
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    src.close()
    con.commit()
    con.close()
    n_slice = len(rows)
    # 切片快照 manifest（符合 db_snapshot 格式：mode=table + tables + bytes + rows）
    slice_bytes = snap_slice.stat().st_size
    manifest_slice = {
        "mode": "table",
        "tables": ["min_bar"],
        "bytes": slice_bytes,
        "rows": {"min_bar": n_slice},
        "source_db": str(HISTORY_DB),
        "slice": f"{snap_d0}~{snap_d1} (overlap rows={n_slice})",
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    Path(str(snap_slice) + ".manifest.json").write_text(
        json.dumps(manifest_slice, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"snapshot min_bar slice rc=ok bytes={slice_bytes} overlap_rows={n_slice}")

    return {"sync_state": str(snap_sync), "min_bar_slice": str(snap_slice), "ts": ts}


def verify_write_snapshot(required: bool = True, snap_dir: str | Path | None = None) -> tuple[bool, str]:
    """写库前快照校验（R4③ fail-closed）。

    在 snap_dir（默认 data/slde155/）下寻找含 sync_state + min_bar 切片的有效
    写前快照（manifest 存在 + 两库 quick_check=ok）。找不到或 quick_check 失败
    → 返回 (False, 原因)，调用方须拒绝写库。
    required=False 时直接放行（仅测试/冒烟用）。
    """
    if not required:
        return True, "snapshot check skipped (required=False)"
    d = Path(snap_dir) if snap_dir else (PROJECT_ROOT / "data" / "slde155")
    if not d.exists():
        return False, f"写前快照目录不存在: {d}"
    cands = sorted(d.glob("snap_minbar_slice_*.db"))
    if not cands:
        return False, "无 min_bar 切片快照（snap_minbar_slice_*.db 缺失）"
    ok_found = False
    last_err = ""
    for snap in reversed(cands):
        man = Path(str(snap) + ".manifest.json")
        if not man.exists():
            last_err = f"{snap.name} 缺 manifest"
            continue
        # 同批次 sync_state 快照（同 ts 前缀）
        ts = snap.stem.rsplit("_", 1)[-1]
        sync_snaps = list(d.glob(f"snap_sync_state_*_{ts}.db")) + \
            list(d.glob(f"snap_sync_state_{ts}.db"))
        if not sync_snaps:
            last_err = f"{snap.name} 缺同批次 sync_state 快照"
            continue
        try:
            for s in (snap, sync_snaps[-1]):
                con = sqlite3.connect(f"file:{s}?mode=ro", uri=True, timeout=30)
                qc = con.execute("PRAGMA quick_check").fetchone()[0]
                con.close()
                if qc != "ok":
                    raise RuntimeError(f"{s.name} quick_check={qc}")
            ok_found = True
            break
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            continue
    if ok_found:
        return True, "写前快照校验通过"
    return False, f"无有效写前快照: {last_err or '未找到可用快照'}"


def main() -> int:
    ap = argparse.ArgumentParser(description="SL-DE-155 分钟线历史库补归档")
    ap.add_argument("--precheck", action="store_true", help="阶段0 只读重叠预查")
    ap.add_argument("--archive", action="store_true", help="执行补归档")
    ap.add_argument("--daily", action="store_true", help="按 sync_state 补缺口（daily_chain）")
    ap.add_argument("--snapshot", action="store_true", help="写前表级快照")
    ap.add_argument("--from", dest="d0", default=DEFAULT_FROM)
    ap.add_argument("--to", dest="d1", default="9999-12-31")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit-n", dest="limit_n", type=int, default=0,
                    help="只处理前 N 个文件（冒烟验证用）")
    ap.add_argument("--min-coverage", dest="min_coverage", type=float,
                    default=CROSS_SECTION_THRESHOLD,
                    help="单日截面完整度门禁阈值（默认 0.60；低于则拒推 sync_state）")
    ap.add_argument("--timeout-ms", dest="timeout_ms", type=int, default=120000,
                    help="历史库写连接 busy_timeout 毫秒（默认 120000；R3② 可用短超时）")
    args = ap.parse_args()

    if args.precheck:
        rep = do_precheck()
        print(json.dumps(rep, ensure_ascii=False, indent=2)[:3000])
        print(f"[precheck] → data/slde155/precheck_overlap.json")
        return 0

    if args.snapshot:
        do_snapshot(args.d0, args.d1)
        return 0

    if args.archive or args.daily:
        if args.daily:
            # 按历史库 sync_state.last_synced_date 之后补缺口
            con = hist_conn()
            st = hist_sync_state(con)
            con.close()
            last = st.get("1m", {}).get("last_synced_date") or st.get("5m", {}).get("last_synced_date")
            d0 = last
            if d0:
                days = get_trading_days()
                nxt = [d for d in days if d > d0]
                d0 = nxt[0] if nxt else None
            if not d0:
                print("[daily] 无缺口（sync_state 已最新）")
                return 0
            d1 = get_trading_days()[-1]
            print(f"[daily] 补缺口 {d0}~{d1}")
        else:
            d0 = args.d0
            d1 = args.d1
        with ArchiveLock():
            res = archive_range(d0, d1, args.dry_run, args.daily, args.limit_n,
                                busy_timeout_ms=args.timeout_ms,
                                cross_section_threshold=args.min_coverage)
        if res.get("status") not in ("ok", "gate_failed"):
            print(json.dumps(res, ensure_ascii=False))
            return 1
        if not args.dry_run:
            # 更新 sync_state（门禁通过才推；gate_failed 时停在失败日前一通过日）
            con = open_hist_write(args.timeout_ms)
            last_ok_1m = update_sync_state(res["target_days"], res["gate"], "1m")
            last_ok_5m = update_sync_state(res["target_days"], res["gate"], "5m")
            if last_ok_1m:
                con.execute(
                    "INSERT OR REPLACE INTO sync_state(freq,last_synced_date,rows,note,updated_at)"
                    "VALUES('1m',?,?,?,?)",
                    (last_ok_1m, sum(res["day_stats"][d]["1m_rows"] for d in res["target_days"]
                                     if d <= last_ok_1m),
                     f"SL-DE-155 archive {last_ok_1m}", datetime.now().isoformat(timespec="seconds")),
                )
            if last_ok_5m:
                con.execute(
                    "INSERT OR REPLACE INTO sync_state(freq,last_synced_date,rows,note,updated_at)"
                    "VALUES('5m',?,?,?,?)",
                    (last_ok_5m, sum(res["day_stats"][d]["5m_rows"] for d in res["target_days"]
                                     if d <= last_ok_5m),
                     f"SL-DE-155 archive {last_ok_5m}", datetime.now().isoformat(timespec="seconds")),
                )
            con.commit()
            con.close()
        # 落 postcheck 基础数据
        out = PROJECT_ROOT / "data" / "slde155" / "postcheck_archive.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"[archive] postcheck 基础 → {out}")
        if res.get("status") == "gate_failed":
            print(f"[GATE] 门禁失败日={res.get('gate_failed_days')} → fail-closed："
                  f"sync_state 停在失败日前一通过日，退出码非 0")
            return 1
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
