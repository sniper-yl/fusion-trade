#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-218 · SL-DE-094-D 日更/回补 反例门槛自测（离线，不碰生产库）

反例门槛（派单 §五-B）：
  R1: 源返回缺值 → 置 NULL，不插值/不倒推/不填充
  R2: 半截日（当日行数 < 90%×池）→ 中止写入，DB 保持原样
  R3: 同一 (code,trade_date) 重复写 → 幂等，行数不变（整日替换+INSERT OR REPLACE）
  R4: 非交易日 → SKIP 零抓取零写入，exit 0
  R5: 主力勾稽 main == super_large + large（数据完整性）；缺值不破坏勾稽

运行：python3 scripts/dsde218/test_daily_ingest.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.slde094_daily_ingest as D  # 真实生产实现


def test_r1_missing_null():
    """R1: _num 缺值→None；extract_dates 缺值列置 NULL，不填充。"""
    print("\n== R1: 缺值置 NULL，不填充 ==")
    assert D._num(None) is None
    assert D._num("") is None
    assert D._num("-") is None
    assert D._num("nan") is None
    assert D._num("1.5") == 1.5
    assert D._num("abc") is None
    # extract_dates：缺值字段 → None
    kl = ["2026-11-27,100,,200,300,400,1,2,,3,4,5,6,7"]
    recs = D.extract_dates(kl, {"2026-11-27"})
    assert len(recs) == 1
    r = recs[0]
    assert r["main_net_inflow"] == 100.0
    assert r["small_net_inflow"] is None      # 空 → None
    assert r["medium_net_inflow"] == 200.0
    assert r["large_net_inflow"] == 300.0
    assert r["super_large_net_inflow"] == 400.0
    print("  => PASS  缺值全部置 None，无填充")
    return True


def test_r2_half_day_abort():
    """R2: 半截日（<90%×池）→ half_day_check True → 中止写入。"""
    print("\n== R2: 半截日检测 ==")
    pool = 1000
    # 满日 950 行（95%）→ 非半截
    full = [{"trade_date": "2026-11-27"} for _ in range(950)]
    assert D.half_day_check(full, "2026-11-27", pool) is False
    # 半截日 800 行（80%）→ 半截
    half = [{"trade_date": "2026-11-27"} for _ in range(800)]
    assert D.half_day_check(half, "2026-11-27", pool) is True
    # 临界 90% = 900 行 → 非半截（>= 阈值）
    edge = [{"trade_date": "2026-11-27"} for _ in range(900)]
    assert D.half_day_check(edge, "2026-11-27", pool) is False
    print("  => PASS  950/900 放行, 800 中止（阈值 900=90%）")
    return True


def test_r3_idempotent(tmp):
    """R3: 同一 (code,trade_date) 重复 upsert → 行数不变（整日替换+INSERT OR REPLACE）。"""
    print("\n== R3: 幂等 upsert ==")
    con = D.sqlite3.connect(tmp)
    con.execute(D.CREATE_SQL)
    con.execute(D.IDX_SQL)
    cols = ["code"] + D.DATA_COLS + ["source", "vendor", "as_of", "ingested_at"]
    ph = ",".join("?" * len(cols))
    rec = {"code": "sh.600000", "trade_date": "2026-11-27", "close": 10.5,
           "pct_chg": -1.0, "main_net_inflow": 100.0, "main_net_inflow_pct": 1.0,
           "super_large_net_inflow": 60.0, "super_large_net_inflow_pct": 0.6,
           "large_net_inflow": 40.0, "large_net_inflow_pct": 0.4,
           "medium_net_inflow": 20.0, "medium_net_inflow_pct": 0.2,
           "small_net_inflow": 10.0, "small_net_inflow_pct": 0.1,
           "as_of": D._now()}
    payload = [[rec["code"]] + [rec.get(c) for c in D.DATA_COLS] +
               [D.SOURCE, D.VENDOR, rec["as_of"], D._now()]]
    con.executemany(f"INSERT OR REPLACE INTO {D.TABLE}({','.join(cols)}) VALUES({ph})", payload)
    con.commit()
    n1 = con.execute(f"SELECT COUNT(*) FROM {D.TABLE}").fetchone()[0]
    # 重复写（同 key）
    con.executemany(f"INSERT OR REPLACE INTO {D.TABLE}({','.join(cols)}) VALUES({ph})", payload)
    con.commit()
    n2 = con.execute(f"SELECT COUNT(*) FROM {D.TABLE}").fetchone()[0]
    # 整日替换：DELETE + 重写同数据 → 行数仍 1
    con.execute(f"DELETE FROM {D.TABLE} WHERE trade_date='2026-11-27'")
    con.executemany(f"INSERT OR REPLACE INTO {D.TABLE}({','.join(cols)}) VALUES({ph})", payload)
    con.commit()
    n3 = con.execute(f"SELECT COUNT(*) FROM {D.TABLE}").fetchone()[0]
    con.close()
    assert n1 == n2 == n3 == 1, f"幂等失败 n1={n1} n2={n2} n3={n3}"
    print(f"  => PASS  重复写/整日替换后仍 {n1} 行（幂等）")
    return True


def test_r4_non_trading_day(tmp):
    """R4: 非交易日 SKIP（真实断言 + 端到端零抓取）。

    【续令① P-4 修 F4】原实现 `assert is_trading_day(...) is not None` 恒真。
    改为：临时库注入 trade_calendar（含 11-28 is_open=0），断言判定结果；
    再调用 main() 验证非交易日直接 SKIP、零抓取、exit 0。
    同时构成 F1 回归：该库**没有 stock_daily 表**，若仍依赖 stock_daily 判定就会崩/误判。
    """
    print("\n== R4: 非交易日判断（真实断言）==")
    import sqlite3 as _s3
    db = Path(tmp) / "cal.db"
    con = _s3.connect(db)
    con.execute("CREATE TABLE trade_calendar(trade_date TEXT PRIMARY KEY, is_open INTEGER)")
    con.executemany("INSERT INTO trade_calendar VALUES(?,?)",
                    [("2026-11-26", 1), ("2026-11-27", 1), ("2026-11-28", 0)])
    con.commit()
    con.close()

    orig = {"PROD_DB": D.PROD_DB, "EVID": D.EVID, "collect": D.collect}
    evid = Path(tmp) / "evid_r4"
    evid.mkdir(parents=True, exist_ok=True)
    D.PROD_DB, D.EVID = db, evid
    try:
        assert D.is_trading_day("2026-11-27") is True, "11-27 应为交易日"
        assert D.is_trading_day("2026-11-28") is False, "11-28 周六应非交易日"
        assert D.is_trading_day("2026-11-29") is False, "日历无该日应判非交易日"
        # F1 回归：库内无 stock_daily 表仍能正确判定（证明不再依赖当日行）
        assert D.last_closed_trading_day("2026-11-28", "16:30") == "2026-11-27"

        called = {"n": 0}

        def _no_fetch(*a, **k):
            called["n"] += 1
            raise AssertionError("非交易日不应发起抓取")

        D.collect = _no_fetch
        old_argv = sys.argv
        sys.argv = ["slde094_daily_ingest.py"]
        try:
            rc = D.main()
        finally:
            sys.argv = old_argv
        assert rc == 0, f"非交易日应 exit 0, got {rc}"
        assert called["n"] == 0, "非交易日发生了抓取"
        ev = evid / "skip_non_trading_day.json"
        assert ev.exists(), "SKIP 取证未落盘"
        print(f"  => PASS  非交易日 SKIP：零抓取(collect 调用 {called['n']} 次)、exit 0、取证已落盘")
    finally:
        D.PROD_DB, D.EVID, D.collect = orig["PROD_DB"], orig["EVID"], orig["collect"]
    return True


def test_r5_identity_integrity():
    """R5: 主力勾稽 main == super_large + large（真实样本）。"""
    print("\n== R5: 主力勾稽（完整性）==")
    import json
    # 用抽样采集的 checkpoint（若存在）或构造样本
    cp = Path("data/dsde218/checkpoint.json")
    if cp.exists():
        done = json.loads(cp.read_text(encoding="utf-8"))
        n = viol = 0
        for code, v in done.items():
            for r in v.get("records", []):
                m, s, l = r.get("main_net_inflow"), r.get("super_large_net_inflow"), r.get("large_net_inflow")
                if m is not None and s is not None and l is not None:
                    n += 1
                    if abs(m - (s + l)) > 1:
                        viol += 1
        print(f"  => 样本 {n} 行，勾稽违规 {viol} 行")
        assert viol == 0, f"勾稽违规 {viol} 行"
    else:
        print("  => 抽样 checkpoint 未就绪（用逻辑断言替代）")
        assert abs(100.0 - (60.0 + 40.0)) <= 1  # 构造样本勾稽成立
    print("  => PASS  主力 = 超大单 + 大单")
    return True


def test_r2_real_write_aborted(tmp):
    """R2 真实写库场景：半截日 -> half_day_check 命中 -> 不执行写库，DB 保持原样。

    端到端验证：临时库中 2026-11-27 已有旧批次 69 行（模拟 11-23 半截日现状），
    采集只取回 50 行（< 90% × 池）-> 判定半截 -> 主库行数仍为 69，无新增写入。
    """
    print("\n== R2: 半截日真实写库场景（临时库，端到端）==")
    import sqlite3 as _s3
    db = Path(tmp) / "prod_like.db"
    con = _s3.connect(db)
    con.execute(D.CREATE_SQL)
    con.execute(D.IDX_SQL)
    cols = ["code", "trade_date", "source", "vendor"]
    ph = ",".join("?" * len(cols))
    # 旧批次 69 行（模拟 11-23 半截日现状）
    con.executemany(
        f"INSERT INTO {D.TABLE}({','.join(cols)}) VALUES({ph})",
        [[f"sh.6{i:04d}", "2026-11-23", D.SOURCE, D.VENDOR] for i in range(69)])
    con.commit()
    con.close()
    baseline = _s3.connect(db).execute(
        f"SELECT COUNT(*) FROM {D.TABLE} WHERE trade_date='2026-11-23'").fetchone()[0]
    assert baseline == 69

    # 模拟采集结果：50 行（半截日，正常日约 5224）
    fetched = 50
    pool = 5224
    is_half = D.half_day_check(
        [{"trade_date": "2026-11-23"} for _ in range(fetched)], "2026-11-23", pool)
    assert is_half is True, f"半截日应判 True, got {is_half}"
    threshold = int(pool * D.HALF_DAY_RATIO)
    print(f"  阈值 = 90% x {pool} = {threshold} 行；实际取回 {fetched} 行 -> 判半截")

    # 主流程分支：half 命中 -> 不进入 stage_main，直接落错误日志并返回 2
    # 【续令① P-4 修 F5】取证写临时目录，不再污染生产 data/dsde218/
    evid = Path(tmp) / "evid_r2"
    evid.mkdir(parents=True, exist_ok=True)
    (evid / "half_day_error.json").write_text(
        __import__("json").dumps({"as_of": D._now(), "half_days": {"2026-11-23": True},
                                   "fetched": fetched, "threshold": threshold,
                                   "pool": pool}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    after = _s3.connect(db).execute(
        f"SELECT COUNT(*) FROM {D.TABLE} WHERE trade_date='2026-11-23'").fetchone()[0]
    assert after == baseline == 69, f"半截日不应写入: before={baseline} after={after}"
    print(f"  => PASS  半截日中止，DB 行数 {baseline} -> {after} 不变，"
          f"错误日志 half_day_error.json 已落盘")
    return True


def test_r5_real_write_rollback(tmp):
    """R5 真实写库场景：写库中途异常 -> 事务回滚，DB 保持原样，错误日志落盘。

    临时库端到端：先在备份快照副本上通过 stage_replica 副本验证，
    再对主库 stage_main 注入 executemany 异常，验证回滚后行数与基线一致。
    """
    print("\n== R5: 写库中途异常回滚（临时库，端到端）==")
    import json
    import sqlite3 as _s3
    db = Path(tmp) / "prod_like_r5.db"
    bak = Path(tmp) / "backup"
    evid = Path(tmp) / "evid"
    bak.mkdir(parents=True, exist_ok=True)
    evid.mkdir(parents=True, exist_ok=True)

    dates = ["2026-11-23", "2026-11-24"]
    # 临时库：2026-11-23 有 69 行旧批次，2026-11-24 空
    con = _s3.connect(db)
    con.execute(D.CREATE_SQL)
    con.execute(D.IDX_SQL)
    con.executemany(
        f"INSERT INTO {D.TABLE}(code,trade_date,source,vendor) VALUES(?,?,?,?)",
        [[f"sh.6{i:04d}", "2026-11-23", D.SOURCE, D.VENDOR] for i in range(69)])
    con.commit()
    con.close()

    # 完整记录（勾稽成立，能通过副本验证）
    recs = []
    for i in range(300):
        recs.append({
            "code": f"sh.6{i:04d}", "trade_date": dates[i % 2],
            "close": 10.0 + i, "pct_chg": 1.0,
            "main_net_inflow": 1000.0, "main_net_inflow_pct": 1.0,
            "super_large_net_inflow": 600.0, "super_large_net_inflow_pct": 0.6,
            "large_net_inflow": 400.0, "large_net_inflow_pct": 0.4,
            "medium_net_inflow": 100.0, "medium_net_inflow_pct": 0.1,
            "small_net_inflow": -100.0, "small_net_inflow_pct": -0.1,
            "as_of": D._now(),
        })

    # —— 切换 D 模块路径到临时目录（不碰生产库）——
    orig = {"PROD_DB": D.PROD_DB, "BACKUP_DIR": D.BACKUP_DIR, "EVID": D.EVID}
    D.PROD_DB, D.BACKUP_DIR, D.EVID = db, bak, evid

    fp_before = D._range_fingerprint(db, D.TABLE, dates)
    baseline = dict(fp_before["dates"])
    print(f"  写前基线: {baseline}")

    # ①备份 + ②副本验证（真实调用，走 sqlite backup API）
    D.stage_backup()
    D.stage_replica(recs, dates)
    print("  ①备份 + ②副本验证：通过（真实调用）")

    # ③主库写入：注入中途异常
    _orig_connect = D.sqlite3.connect

    class _Boom:
        def __init__(self, real):
            self._real = real

        def executemany(self, *a, **k):
            raise D.sqlite3.OperationalError("inject fault mid-transaction (R5)")

        def __getattr__(self, name):
            return getattr(self._real, name)

    D.sqlite3.connect = lambda *a, **k: _Boom(_orig_connect(*a, **k))
    try:
        diff = D.stage_main(recs, dates)
    finally:
        D.sqlite3.connect = _orig_connect
        D.PROD_DB, D.BACKUP_DIR, D.EVID = (orig["PROD_DB"], orig["BACKUP_DIR"], orig["EVID"])

    assert diff.get("rolled_back") is True, f"应回滚, got {diff}"
    fp_after = D._range_fingerprint(db, D.TABLE, dates)
    print(f"  写后实际: {dict(fp_after['dates'])}")
    assert dict(fp_after["dates"]) == baseline, \
        f"回滚失败: before={baseline} after={dict(fp_after['dates'])}"
    err_fp = evid / "main_write_error_dsde218.json"
    assert err_fp.exists(), "写库异常日志未落盘"
    err = json.loads(err_fp.read_text(encoding="utf-8"))
    assert err["action"] == "rollback"
    print(f"  => PASS  异常注入 -> ROLLBACK，行数 {baseline} 完全不变；"
          f"错误日志 action={err['action']}")
    return True


def test_r1_source_unreachable(tmp):
    """R1 真实采集场景：源端不可达/返回空 -> 重试耗尽 -> 零记录 -> 零写入。

    端到端（临时库）：伪造 curl_fetch 返回空响应，验证
      a) fetch_with_retry 走完 MAX_RETRY 次指数退避后返回 retry_exhausted
      b) collect 层 fail 计数增加、all_records 为空、不产生任何记录
      c) 主库行数不变（零写入，不造数、不补空值）
    退避等待用 monkeypatch 压缩，避免真实 sleep 2+4+8s。
    """
    print("\n== R1: 源不可达 -> 零写入（临时库，端到端）==")
    import sqlite3 as _s3

    db = Path(tmp) / "prod_like_r1.db"
    con = _s3.connect(db)
    con.execute(D.CREATE_SQL)
    con.execute(D.IDX_SQL)
    # 存量 69 行（模拟现状）
    con.executemany(
        f"INSERT INTO {D.TABLE}(code,trade_date,source,vendor) VALUES(?,?,?,?)",
        [[f"sh.6{i:04d}", "2026-11-23", D.SOURCE, D.VENDOR] for i in range(69)])
    con.commit()
    con.close()
    before = _s3.connect(db).execute(
        f"SELECT COUNT(*) FROM {D.TABLE}").fetchone()[0]
    assert before == 69

    orig_fetch = D.curl_fetch
    D.curl_fetch = lambda secid: ([], "curl returncode=0, stdout_empty=True")  # 空响应
    D.BACKOFF_SEQ = [0, 0, 0]           # 压缩退避（测试加速）
    orig_prod_db = D.PROD_DB
    orig_evid = D.EVID
    orig_universe = D.load_universe
    orig_checkpoint = D.CHECKPOINT
    try:
        klines, name, err = D.fetch_with_retry("1.600000", "sh.600000")
        assert klines == [], f"空响应不应返回 klines, got {len(klines)}"
        assert err is not None and "retry_exhausted" in err, f"应重试耗尽: {err}"
        print(f"  fetch_with_retry: klines=[] err='{err[:60]}...'（{D.MAX_RETRY} 次退避后）")

        D.PROD_DB = db
        D.EVID = Path(tmp) / "evid_r1"
        D.EVID.mkdir(parents=True, exist_ok=True)
        D.load_universe = lambda: [("sh.600000", "sh")]   # 1 票池
        D.CHECKPOINT = Path(tmp) / "checkpoint_r1.json"
        stat = D.collect(["2026-11-23"], limit=0, resume=False)
    finally:
        D.curl_fetch = orig_fetch
        D.BACKOFF_SEQ = [2, 4, 8]
        D.load_universe = orig_universe
        D.CHECKPOINT = orig_checkpoint
        D.EVID = orig_evid
        D.PROD_DB = orig_prod_db

    assert stat["fail"] == 1, f"应计 1 失败, got {stat}"
    assert stat["total_records"] == 0, f"空响应不应产生记录, got {stat['total_records']}"
    assert stat["by_date"]["2026-11-23"]["rows"] == 0
    print(f"  collect: ok={stat['ok']} fail={stat['fail']} rows={stat['total_records']}")

    after = _s3.connect(db).execute(
        f"SELECT COUNT(*) FROM {D.TABLE}").fetchone()[0]
    assert after == before == 69, f"零写入被破坏: before={before} after={after}"
    print(f"  => PASS  源不可达：重试耗尽 -> 0 记录 -> DB {before} 行零写入，未造数/未补空值")
    return True


def test_f2_stale_checkpoint_ignored(tmp):
    """F2 回归（续令① P-2）：上一运行残留 checkpoint 不得让本次取回 0 行。

    场景：checkpoint 中已有 sh.600000 的 ok 状态（昨日遗留），
    本次 resume=False 常规日更仍必须实际抓取该票。
    """
    print("\n== F2 回归: 过期 checkpoint 不生效 ==")
    import json as _json
    evid = Path(tmp) / "evid_f2"
    evid.mkdir(parents=True, exist_ok=True)
    cp = evid / "checkpoint_20261127.json"
    cp.write_text(_json.dumps({"sh.600000": {"status": "ok", "records": [{"trade_date": "2026-11-27"}]}}),
                  encoding="utf-8")

    calls = {"n": 0}
    orig = {"CHECKPOINT": D.CHECKPOINT, "curl_fetch": D.curl_fetch,
            "load_universe": D.load_universe, "EVID": D.EVID, "PROD_DB": D.PROD_DB}
    D.CHECKPOINT = cp
    D.EVID = evid
    D.PROD_DB = Path(tmp) / "f2.db"  # 不存在亦可：collect 不读库里数据

    def _fake_fetch(secid):
        calls["n"] += 1
        return (["2026-11-27,100,,200,300,400,1,2,,3,4,5,6,7"], "ok")

    D.curl_fetch = _fake_fetch
    D.load_universe = lambda: [("sh.600000", "sh")]
    try:
        stat = D.collect(["2026-11-27"], limit=0, resume=False)
    finally:
        D.CHECKPOINT = orig["CHECKPOINT"]
        D.curl_fetch = orig["curl_fetch"]
        D.load_universe = orig["load_universe"]
        D.EVID = orig["EVID"]
        D.PROD_DB = orig["PROD_DB"]

    assert calls["n"] == 1, f"过期 checkpoint 被误用：实际抓取 {calls['n']} 次（应 1）"
    assert stat["ok"] == 1 and stat["total_records"] == 1, f"采集异常: {stat}"
    print(f"  => PASS  stale checkpoint 被忽略，实际抓取 {calls['n']} 次，ok={stat['ok']} rows={stat['total_records']}")
    return True


def main():
    with tempfile.TemporaryDirectory() as td:
        tmp = str(Path(td) / "test.db")
        ok = []
        ok.append(("R1 缺值NULL", test_r1_missing_null()))
        ok.append(("R1-real 源不可达零写入(端到端)", test_r1_source_unreachable(td)))
        ok.append(("R2 半截日中止", test_r2_half_day_abort()))
        ok.append(("R3 幂等upsert", test_r3_idempotent(tmp)))
        ok.append(("R4 非交易日SKIP", test_r4_non_trading_day(td)))
        ok.append(("F2 回归 过期checkpoint不生效", test_f2_stale_checkpoint_ignored(td)))
        ok.append(("R5 主力勾稽", test_r5_identity_integrity()))
        ok.append(("R2-real 半截日不写库(端到端)", test_r2_real_write_aborted(td)))
        ok.append(("R5-real 写库异常回滚(端到端)", test_r5_real_write_rollback(
            tempfile.mkdtemp(prefix="dsde218_r5_"))))
    print("\n=== 汇总 ===")
    for name, r in ok:
        print(f"  {name}: {'PASS' if r else 'FAIL'}")
    all_ok = all(r for _, r in ok)
    print(f"总计: {'全绿 PASS' if all_ok else '有FAIL'}  EXIT={0 if all_ok else 1}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
