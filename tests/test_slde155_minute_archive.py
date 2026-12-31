# -*- coding: utf-8 -*-
"""SL-DE-155 单测：只构造 tmp_path 小库与临时 .lc1/.lc5 文件，禁写生产库。

覆盖：
- 阶段0 precheck 源选择裁定（实时库抽样 → local_lc）
- archive 幂等（连跑2次，行数一致，净增 PK=0，字段一致）
- 单日截面完整度门禁（不完整 → 拒推 sync_state）
- 写库标签零第三套（vendor/source/level_tag 与基线一致）
- 实时库零写
"""
import json
import sqlite3
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import slde155_archive_minute_history as M  # noqa: E402

RECORD_FMT = "<HHfffffII"
RECORD_SIZE = 32


def _enc_date(d: str) -> int:
    y, m, dd = map(int, d.split("-"))
    return ((y - 2004) << 11) | (m * 100 + dd)


def _enc_time(hhmm: str) -> int:
    hh, mm = int(hhmm[:2]), int(hhmm[2:])
    return hh * 60 + mm


def a_share_minutes(freq: str) -> list:
    """真实 A 股分钟序列（含午休）：1m 240 根 0931-1130+1301-1500；5m 48 根 0935-1130+1305-1500。"""
    if freq == "1m":
        return [571 + i for i in range(120)] + [781 + i for i in range(120)]
    return [575 + 5 * i for i in range(24)] + [785 + 5 * i for i in range(24)]


def make_lc(path: Path, freq: str, days: list, bars_per_day: int, code: str):
    """构造二进制 .lc1/.lc5 文件（通达信格式，真实分钟序列）。"""
    buf = bytearray()
    minutes = a_share_minutes(freq)[:bars_per_day]
    for d in days:
        for i, t in enumerate(minutes):
            hhmm = f"{t // 60:02d}{t % 60:02d}"
            o = 10.0
            c = 10.0 + 0.01 * i
            h = max(o, c) + 0.02
            l = min(o, c) - 0.02
            rec = struct.pack(
                RECORD_FMT, _enc_date(d), _enc_time(hhmm), o, h, l, c,
                round(12345.0 + i, 2), int(1000 + i), 0,
            )
            buf.extend(rec)
    path.write_bytes(bytes(buf))


@pytest.fixture
def env(tmp_path, monkeypatch):
    """构造隔离环境：tmp 源目录 + 空历史库 + 抽样实时库。"""
    vip = tmp_path / "vipdoc"
    for mkt in ("sh", "sz", "bj"):
        (vip / mkt / "minline").mkdir(parents=True, exist_ok=True)
        (vip / mkt / "fzline").mkdir(parents=True, exist_ok=True)

    tgt_days = ["2026-11-10", "2026-11-11", "2026-11-12"]
    make_lc(vip / "sh" / "fzline" / "sh000001.lc5", "5m", tgt_days, 48, "sh000001")

    codes = [("sh", "sh600000"), ("sz", "sz000001"), ("bj", "bj920001")]
    for mkt, code in codes:
        make_lc(vip / mkt / "minline" / f"{code}.lc1", "1m", tgt_days, 240, code)
        make_lc(vip / mkt / "fzline" / f"{code}.lc5", "5m", tgt_days, 48, code)

    hist = tmp_path / "hist.db"
    con = sqlite3.connect(hist)
    con.execute(
        "CREATE TABLE min_bar (code TEXT NOT NULL, market TEXT NOT NULL, "
        "freq TEXT NOT NULL CHECK (freq IN ('5m','1m')), trade_date TEXT NOT NULL, "
        "bar_time TEXT NOT NULL, open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, "
        "close REAL NOT NULL, amount REAL NOT NULL, volume INTEGER NOT NULL, "
        "ingested_at TEXT NOT NULL, source_file TEXT, vendor TEXT, source TEXT, level_tag TEXT, "
        "PRIMARY KEY (code, freq, trade_date, bar_time))"
    )
    con.execute("CREATE INDEX idx_min_bar_trade_date ON min_bar(trade_date)")
    con.execute(
        "CREATE TABLE sync_state (freq TEXT PRIMARY KEY, last_synced_date TEXT, "
        "rows INTEGER DEFAULT 0, note TEXT, updated_at TEXT, vendor TEXT, source TEXT, level_tag TEXT)"
    )
    con.execute("INSERT INTO sync_state VALUES('5m','2026-11-09',0,'base','t','','','')")
    con.execute("INSERT INTO sync_state VALUES('1m','2026-11-09',0,'base','t','','','')")
    con.commit()
    con.close()

    rt = tmp_path / "rt.db"
    con = sqlite3.connect(rt)
    con.execute(
        "CREATE TABLE min_bar (code TEXT NOT NULL, market TEXT NOT NULL, "
        "freq TEXT NOT NULL, trade_date TEXT NOT NULL, bar_time TEXT NOT NULL, "
        "open REAL, high REAL, low REAL, close REAL, amount REAL, volume INTEGER, "
        "ingested_at TEXT, source_file TEXT, vendor TEXT, source TEXT, level_tag TEXT)"
    )
    con.execute(
        "CREATE TABLE sync_state (freq TEXT PRIMARY KEY, last_synced_date TEXT, "
        "rows INTEGER, note TEXT, updated_at TEXT, vendor TEXT, source TEXT, level_tag TEXT)"
    )
    con.commit()
    con.close()

    monkeypatch.setattr(M, "VIPDOC", vip)
    monkeypatch.setattr(M, "HISTORY_DB", hist)
    monkeypatch.setattr(M, "REALTIME_DB", rt)
    monkeypatch.setattr(M, "DEFAULT_FROM", "2026-11-10")
    return {"vip": vip, "hist": hist, "rt": rt}


def test_precheck_source_choice_local_lc(env, tmp_path):
    """实时库抽样（0 只 vs 全市场 3 只）→ 源选择 local_lc。

    传 out_dir=tmp_path 隔离输出，禁写生产 data/slde155/（A8）。
    """
    rep = M.do_precheck(out_dir=tmp_path)
    assert rep["source_choice"] == "local_lc"
    assert rep["target_count"] == 3
    assert rep["overlap_days"] == []
    assert rep["local_stock_files_1m"] == 3


def test_archive_idempotent(env):
    """连跑2次，行数一致，净增 PK=0，随机抽 PK 字段两次一致。"""
    res1 = M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    assert res1["status"] == "ok"
    con = sqlite3.connect(env["hist"])
    n1 = con.execute(
        "SELECT COUNT(*) FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12'"
    ).fetchone()[0]
    pk1 = con.execute(
        "SELECT code,freq,trade_date,bar_time,open,high,low,close,amount,volume "
        "FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12' ORDER BY code,bar_time LIMIT 10"
    ).fetchall()
    con.close()

    res2 = M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    con = sqlite3.connect(env["hist"])
    n2 = con.execute(
        "SELECT COUNT(*) FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12'"
    ).fetchone()[0]
    pk2 = con.execute(
        "SELECT code,freq,trade_date,bar_time,open,high,low,close,amount,volume "
        "FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12' ORDER BY code,bar_time LIMIT 10"
    ).fetchall()
    con.close()
    assert n1 == n2  # 幂等不增行
    assert pk1 == pk2  # 字段一致


def test_gate_incomplete_rejects_sync(env):
    """单日截面不完整：11-10 仅 1 票有数据（停牌模拟，1/3<0.6）→ gate pass=False。
    文件保留（基准=扫描文件数），只是该日无记录，制造真实停牌语义。"""
    make_lc(env["vip"] / "sz" / "minline" / "sz000001.lc1", "1m",
            ["2026-11-11", "2026-11-12"], 240, "sz000001")
    make_lc(env["vip"] / "bj" / "minline" / "bj920001.lc1", "1m",
            ["2026-11-11", "2026-11-12"], 240, "bj920001")
    res = M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    g = res["gate"]
    assert g["2026-11-10"]["codes_1m"] == 1  # 只剩 sh600000
    assert g["2026-11-10"]["pass"] is False
    assert g["2026-11-11"]["pass"] is True  # 后两日全量
    assert res["status"] == "gate_failed"  # R5 显式异常状态（main 据此非 0 退出）
    assert res["gate_failed_days"] == ["2026-11-10"]


def test_labels_zero_third(env):
    """写库标签与基线一致：vendor=tdx_local source=post_close level_tag=fact_retention。"""
    M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    con = sqlite3.connect(env["hist"])
    tags = con.execute(
        "SELECT DISTINCT vendor, source, level_tag FROM min_bar "
        "WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12'"
    ).fetchall()
    con.close()
    assert tags == [("tdx_local", "post_close", "fact_retention")]


def test_rt_db_untouched(env):
    """实时库零写：归档前后实时库 min_bar 行数不变。"""
    con = sqlite3.connect(env["rt"])
    before = con.execute("SELECT COUNT(*) FROM min_bar").fetchone()[0]
    con.close()
    M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    con = sqlite3.connect(env["rt"])
    after = con.execute("SELECT COUNT(*) FROM min_bar").fetchone()[0]
    con.close()
    assert before == after == 0


def test_r2_overlap_snapshot_rollback(env, tmp_path):
    """R2 重叠覆盖与快照可回滚：预置旧值行 → 切片快照非空含旧值 → 归档覆盖 →
    切片快照恢复后旧值逐行还原。"""
    import subprocess
    con = sqlite3.connect(env["hist"])
    con.execute(
        "INSERT INTO min_bar VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("sh600000", "sh", "1m", "2026-11-10", "0931", 9.99, 10.01, 9.98, 10.00,
         12000.0, 1000, "t", "x", "tdx_local", "post_close", "fact_retention"))
    con.commit()
    con.close()

    # 写前切片快照：非空且含旧值行
    snaps = M.do_snapshot("2026-11-10", "2026-11-12", out_dir=tmp_path)
    sc = sqlite3.connect(snaps["min_bar_slice"])
    old_rows = sc.execute(
        "SELECT open FROM min_bar WHERE code='sh600000' AND bar_time='0931'").fetchall()
    sc.close()
    assert old_rows == [(9.99,)]  # 切片快照含旧值行

    # backup_scope_check PASS（写库单）
    r = subprocess.run(
        [str(M.PROJECT_ROOT / ".venv/bin/python"), "scripts/backup_scope_check.py",
         "--snapshot", snaps["min_bar_slice"], "--declared", "min_bar", "--write-op"],
        capture_output=True, text=True, cwd=str(M.PROJECT_ROOT))
    assert r.returncode == 0

    # 归档：REPLACE 覆盖旧值为源值（10.0）
    M.archive_range("2026-11-10", "2026-11-12", dry_run=False, daily_mode=False, require_snapshot=False)
    con = sqlite3.connect(env["hist"])
    new_open = con.execute(
        "SELECT open FROM min_bar WHERE code='sh600000' AND trade_date='2026-11-10' "
        "AND bar_time='0931'").fetchone()[0]
    assert new_open == 10.0  # 已覆盖为源值

    # 从切片快照恢复：旧值逐行还原
    sc = sqlite3.connect(snaps["min_bar_slice"])
    sc.backup(con)
    sc.close()
    restored = con.execute(
        "SELECT open FROM min_bar WHERE code='sh600000' AND trade_date='2026-11-10' "
        "AND bar_time='0931'").fetchone()[0]
    con.close()
    assert restored == 9.99  # 恢复为旧值


def test_r3_realtime_readonly(env):
    """R3①：实时库 mode=ro + PRAGMA query_only=ON 下写操作必须抛错，源库零变化。"""
    rt = env["rt"]
    con = sqlite3.connect(f"file:{rt}?mode=ro", uri=True, timeout=30)
    con.execute("PRAGMA query_only=ON")
    for sql in ("DELETE FROM min_bar WHERE 1=0", "CREATE TABLE x(y INTEGER)"):
        try:
            con.execute(sql)
            raise AssertionError(f"未拒绝写操作: {sql}")
        except sqlite3.OperationalError:
            pass
    # 源库零变化：只读连接读不到写，且表仍存在
    assert con.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='x'"
    ).fetchone()[0] == 0
    con.close()


def test_r3_write_lock_timeout(env):
    """R3②：另一连接对历史库 BEGIN EXCLUSIVE 持锁，归档以短超时运行须明确失败
    （OperationalError / 非 ok），不得静默成功。"""
    con = sqlite3.connect(env["hist"], timeout=30)
    con.execute("BEGIN EXCLUSIVE")
    try:
        try:
            res = M.archive_range(
                "2026-11-10", "2026-11-12", dry_run=False, daily_mode=False,
                require_snapshot=False, busy_timeout_ms=200)
            assert res.get("status") != "ok", "持锁下竟归档成功"
        except sqlite3.OperationalError as e:
            assert "locked" in str(e).lower() or "busy" in str(e).lower(), str(e)
    finally:
        con.rollback()
        con.close()


def test_r4_snapshot_fail_closed(env, tmp_path):
    """R4③：无有效写前快照（空目录）时 archive_range 必须 fail-closed 拒写，
    历史库目标区间零行。"""
    empty_snap = tmp_path / "empty_snap"
    empty_snap.mkdir()
    res = M.archive_range(
        "2026-11-10", "2026-11-12", dry_run=False, daily_mode=False,
        require_snapshot=True, snap_dir=empty_snap)
    assert res["status"] == "refuse_no_snapshot", res
    con = sqlite3.connect(env["hist"])
    n = con.execute(
        "SELECT COUNT(*) FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-11-12'"
    ).fetchone()[0]
    con.close()
    assert n == 0, "fail-closed 下仍写入了行"
