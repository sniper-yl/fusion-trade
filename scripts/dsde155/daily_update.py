# -*- coding: utf-8 -*-
"""DS-DE-155 · R-1 日线每日增量入库模块。

复用既有 ETL 口径（不臆造）：
  - 源：通达信本地 .day（tdx_source.fetch_daily），vendor='tdx_local'、source='post_close'
  - 代码集：权威全 A 股（data/.a_list_cache.txt，sh+sz，MVP 口径）
  - adj_factor 传 None（增量装载不回填复权因子，COALESCE 保留既有值，R1 不造数）
  - 主键 (code, trade_date) 天然幂等
  - 写库走 DS-DE-008 六步：备份→副本验证→主库→前后指纹→差异核对→新锚点

首跑：补齐 stock_daily 自「库内最新 trade_date + 1 天」至「本地最新日期」的缺口。
常态化：每次只取增量区间，重复跑不产生重复行（主键幂等 + upsert COALESCE）。
"""
import os
import sys
import json
import shutil
import hashlib
import sqlite3
import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 仓库根；2026-11-25 迁 Ubuntu 时由硬编码改为 __file__ 推导
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from src.data.sources import tdx_source
from src.data import universe_store as us
from src.data import storage
from scripts import db_snapshot  # DS-DE-277：写库前快照统一助手


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def all_fp(db_path: str) -> dict:
    """全表行数+关键表数据签名指纹（与 de_tdx_daily_incr_1109_1119.py 同口径）"""
    con = sqlite3.connect(db_path, timeout=60)
    con.execute("PRAGMA query_only=1")
    out = {}
    for t in [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]:
        n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if t == "stock_daily":
            sig = con.execute(
                "SELECT COUNT(*)||'|'||COALESCE(MAX(trade_date),'') FROM stock_daily").fetchone()[0]
            out[t] = {"rows": n, "md5": hashlib.md5(sig.encode()).hexdigest(), "data_sig": sig}
        elif t == "data_source_registry":
            parts = ["|".join(str(x or "") for x in r) for r in con.execute(
                "SELECT name,quality_status,notes FROM data_source_registry ORDER BY name")]
            out[t] = {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}
        else:
            out[t] = {"rows": n, "md5": "SKIPPED"}
    con.close()
    return out


def load_code_set(a_list_cache: str = "data/.a_list_cache.txt") -> list:
    codes = []
    with open(a_list_cache, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2 and parts[0]:
                codes.append(parts[0])
    return codes


def local_latest_date(codes: list, tdx_dir: str, sample: int = 50) -> str:
    """抽样 N 票的本地 .day 最大 trade_date（避免全量扫描 5,000+ 票）。
    取前 20 票 + 随机 (sample-20) 票，返回最大 trade_date。
    若全部票都无数据 → 返回 None。"""
    import random
    random.seed(42)
    head = codes[:min(20, len(codes))]
    rest = codes[len(head):]
    sample_codes = list(head)
    if rest and sample > len(sample_codes):
        sample_codes += random.sample(rest, min(sample - len(sample_codes), len(rest)))
    os.environ["TDX_DIR"] = tdx_dir
    max_date = None
    no_data_count = 0
    for code in sample_codes:
        try:
            df = tdx_source.fetch_daily(code, start="2000-01-01")
        except Exception:
            no_data_count += 1
            continue
        if df is None or df.empty:
            no_data_count += 1
            continue
        last = df["trade_date"].max()
        if max_date is None or last > max_date:
            max_date = last
    if max_date is None:
        print(f"  [!] 抽样 {len(sample_codes)} 票全无数据（no_data={no_data_count}），本地可能未更新")
    return max_date


def db_latest_date(db_path: str = "data/fusiontrader.db") -> str:
    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    row = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
    con.close()
    return row[0] if row and row[0] else None


def fetch_incremental(codes: list, start: str, end: str, cache_path: Path = None,
                      tdx_dir: str = None) -> tuple:
    """抓取 start~end 区间增量，带本地缓存（避免重跑重复抓取）。
    返回 (rows, no_data_codes)。

    tdx_dir 必须显式传入：2026-11-25 迁至 Ubuntu 时移除了 Windows 默认值
    D:\new_tdx。原因是未传参时静默使用该路径，在 Ubuntu 上表现为
    「今天没有数据」而不是「路径错误」，极难排查。"""
    if not tdx_dir:
        raise ValueError("fetch_incremental 必须显式传入 tdx_dir（生产链路见 run_daily_incremental）")
    if cache_path and cache_path.exists():
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        print(f"  [缓存命中] 读 {len(data['rows'])} 行 / no_data {len(data['no_data'])}（{cache_path.name}）")
        return data["rows"], data["no_data"]

    os.environ["TDX_DIR"] = tdx_dir
    all_rows, no_data = [], []
    for i, code in enumerate(codes):
        try:
            df = tdx_source.fetch_daily(code, start=start, end=end)
        except Exception as e:
            print(f"  [!] {code} 抓取异常: {e}", file=sys.stderr)
            no_data.append(code)
            continue
        if df is None or df.empty:
            no_data.append(code)
            continue
        for _, r in df.iterrows():
            all_rows.append((
                code, r["trade_date"], r.get("open"), r.get("high"), r.get("low"),
                r.get("close"), r.get("volume"), r.get("amount"),
                "tdx_local", "post_close", 0, 0, None,  # adj_factor=None
            ))
        if (i + 1) % 500 == 0:
            print(f"  进度 {i+1}/{len(codes)} 已抓 {len(all_rows)} 行", flush=True)

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({"rows": all_rows, "no_data": no_data},
                                          ensure_ascii=False), encoding="utf-8")
        print(f"  [缓存已写] {cache_path.name}（{len(all_rows)} 行）")
    return all_rows, no_data


def run_daily_incremental(cfg: dict, out_dir: Path, ts: str,
                          force_start: str = None, force_end: str = None) -> dict:
    """执行 R-1 日线每日增量入库（六步）。
    cfg = YAML 中 daily 段。
    force_start/force_end 指定时跳过自动算增量区间（首跑补缺口用）。
    """
    daily_cfg = cfg["daily"]
    db_path = daily_cfg["db"]["db_path"]
    target = daily_cfg["db"]["target_table"]
    a_list_cache = daily_cfg["code_set"]["a_list_cache"]
    # 优先读环境变量 TDX_DIR（Ubuntu 上由 ~/.bashrc / systemd 提供），回退到 YAML
    tdx_dir = os.environ.get("TDX_DIR") or daily_cfg["source"]["tdx_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== DS-DE-155 R-1 日线每日增量入库 ({ts}) ===")
    codes = load_code_set(a_list_cache)
    print(f"  代码集 {len(codes)} 票（{a_list_cache}）")

    # 算增量区间
    db_latest = db_latest_date(db_path)
    local_latest = local_latest_date(codes, tdx_dir)
    if force_start:
        start = force_start
    else:
        # 库内最新 + 1 天（按字符串日期比较，假设 YYYY-MM-DD 格式）
        if db_latest:
            dt = datetime.date.fromisoformat(db_latest) + datetime.timedelta(days=1)
            start = dt.isoformat()
        else:
            start = "2000-01-01"
    if force_end:
        end = force_end
    else:
        end = local_latest or start
    print(f"  增量区间 {start} ~ {end}（库内最新={db_latest}，本地抽样最新={local_latest}）")
    if not local_latest and not force_end:
        print("  本地产物抽样全无数据（通达信本地未更新或 .day 缺失），跳过写库（R4 检测会提示）")
        return {"status": "skipped", "reason": "local_no_data",
                "db_latest": db_latest, "local_latest": local_latest}
    if end < start:
        print("  无需更新（本地未领先库内），跳过")
        return {"status": "skipped", "reason": "no_new_data",
                "db_latest": db_latest, "local_latest": local_latest}

    # ---- 1 备份 ----（DS-DE-277：backup API 在线一致快照 + keep=2 生成时轮转）
    print("[1/6] 备份...")
    backup = db_snapshot.snapshot(db_path, out_dir, "backup", keep=2)
    print(f"  {backup.name} ({backup.stat().st_size/1024/1024:.1f} MB) md5={md5_file(backup)}")

    # ---- 抓取增量 ----
    print(f"[抓取] 通达信本地 .day {start}~{end}...")
    cache = out_dir / f"rows_cache_{start.replace('-','')}_{end.replace('-','')}.json"
    rows, no_data = fetch_incremental(codes, start, end, cache_path=cache, tdx_dir=tdx_dir)
    n_codes = len({r[0] for r in rows})
    n_dates = len({r[1] for r in rows})
    print(f"  抓取 {len(rows)} 行 / {n_codes} 票 / {n_dates} 交易日；无数据票 {len(no_data)}")
    if not rows:
        print("  无数据可入库，退出（不动库）")
        return {"status": "skipped", "reason": "no_rows",
                "db_latest": db_latest, "local_latest": local_latest, "no_data_count": len(no_data)}

    # 校验日期范围（防误导其他日期）
    bad = [r for r in rows if not (start <= r[1] <= end)]
    assert not bad, f"有 {len(bad)} 行日期越界 {start}~{end}"

    # 0 值占位复检（R1：禁把 0 值当真实收盘导入）
    zero = [r for r in rows if not (r[5] and r[5] > 0 and r[6] and r[6] > 0)]
    assert not zero, f"有 {len(zero)} 行 close/volume 非正（0 值占位，R1 禁导入，停）"
    print(f"  区间校验 pass；0 值占位复检 pass（{len(rows)} 行全 close>0/volume>0）")

    # ---- 2 副本验证 ----（DS-DE-277：副本统一走 db_snapshot.replica，源=已闭合一致性备份）
    print("[2/6] 副本验证...")
    replica = out_dir / f"replica_{ts}.db"
    db_snapshot.replica(backup, replica)
    # 大库（14M+ 行）VACUUM 会因磁盘/内存压力报 "disk image is malformed"；
    # 改用 wal_checkpoint 合并 WAL（copy2 复制的副本 WAL 未合并，需 checkpoint 使数据可见），
    # 避免 upsert 内部多连接锁冲突。VACUUM 非必需（只为紧凑，验证不依赖）。
    vc = sqlite3.connect(str(replica), timeout=60)
    vc.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    vc.close()
    before_cnt = storage.count_rows(str(replica))
    before_max = sqlite3.connect(f"file:{replica}?mode=ro", uri=True, timeout=60).execute(
        "SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    us.upsert_daily_ohlcv(rows, str(replica))
    after_cnt = storage.count_rows(str(replica))
    print(f"  副本: {before_cnt} -> {after_cnt}（+{after_cnt-before_cnt}）；原 MAX(date)={before_max}")
    assert after_cnt >= before_cnt, "副本行数减少，异常"

    # ---- 3 主库写入 ----
    print("[3/6] 主库写入...")
    fp_b = all_fp(db_path)
    (out_dir / f"fp_before_{ts}.json").write_text(
        json.dumps(fp_b, ensure_ascii=False, indent=2), encoding="utf-8")
    main_before = storage.count_rows(db_path)
    us.upsert_daily_ohlcv(rows, db_path)
    main_after = storage.count_rows(db_path)
    print(f"  主库: {main_before} -> {main_after}（+{main_after-main_before}）")

    # ---- 4 后指纹 ----
    fp_a = all_fp(db_path)
    (out_dir / f"fp_after_{ts}.json").write_text(
        json.dumps(fp_a, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 5 差异核对 ----
    changed = [t for t in set(fp_a) | set(fp_b)
               if fp_a.get(t, {}).get("md5") != fp_b.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != target]
    diff = {"changed": changed, "n_changed": len(changed),
            "unexpected": unexpected, "pass": len(unexpected) == 0}
    (out_dir / f"fp_diff_{ts}.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  变化表 {changed}（仅 {target} pass={len(unexpected)==0}）")
    if not diff["pass"]:
        raise RuntimeError(f"fp_diff unexpected 非空: {unexpected}（停，不写锚点）")

    # ---- 6 新锚点 + 核验 ----
    anchor = {"as_of": datetime.datetime.now().isoformat(timespec="seconds"),
              "basis": f"DS-DE-155 R-1 日线每日增量 {start}~{end}",
              "tables": fp_a,
              "note": f"stock_daily MAX(trade_date) 应推进至 {end}；"
                      f"旧锚点因本次写库失效，以本锚点为准（AR-063 新判据）"}
    anchor_p = out_dir / f"fingerprint_after_{ts}.json"
    anchor_p.write_text(json.dumps(anchor, ensure_ascii=False, indent=2), encoding="utf-8")

    # 写后核验
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
    maxd = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    n_new = con.execute(
        f"SELECT COUNT(*) FROM stock_daily WHERE trade_date>? AND trade_date<=?",
        (db_latest or "1900-01-01", end)).fetchone()[0] if db_latest else \
        con.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date<=?", (end,)).fetchone()[0]
    by_date = con.execute(
        f"SELECT trade_date,COUNT(*) FROM stock_daily WHERE trade_date>? AND trade_date<=? "
        f"GROUP BY trade_date ORDER BY trade_date",
        (db_latest or "1900-01-01", end)).fetchall()
    adj_null = con.execute(
        f"SELECT COUNT(*) FROM stock_daily WHERE trade_date>?",
        (db_latest or "1900-01-01",)).fetchone()[0]
    src_pc = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date>? AND source='post_close' AND vendor='tdx_local'",
        (db_latest or "1900-01-01",)).fetchone()[0]
    con.close()
    print(f"\n=== 写后核验 ===")
    print(f"  MAX(trade_date) = {maxd}（应 ≥{end}）")
    print(f"  新增区间行 = {n_new}；source=post_close&vendor=tdx_local = {src_pc}")
    print(f"  逐交易日行数：")
    for d, c in by_date:
        print(f"    {d}: {c}")
    print(f"  无数据票 {len(no_data)} 只（本地无该票 .day，如实登记）")
    (out_dir / f"no_data_codes_{ts}.json").write_text(
        json.dumps({"count": len(no_data), "codes": no_data[:400]}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    # 【DS-DE-237】到达戳：整条数据链的起点信号。
    #   只在六步全部成功（含写后核验）后执行到此处；skipped 分支（local_no_data/no_new_data/
    #   no_rows，L191/195/213）提前 return 不会到这里。写 data/_ready/<MAX(trade_date)>.done，
    #   内容含入库时间戳 + 本次推进区间，供后续派生/体检/告警编排器读取。
    #   同交易日重跑覆盖写同一路径（幂等，不报错）。
    _ready_dir = ROOT / "data" / "_ready"
    _ready_dir.mkdir(parents=True, exist_ok=True)
    _done_p = _ready_dir / f"{maxd}.done"
    _done_payload = {
        "written_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "trade_date": maxd,
        "range": [start, end],
        "rows_inserted": len(rows),
        "run_ts": ts,
        "anchor": str(anchor_p),
    }
    _done_p.write_text(json.dumps(_done_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  [DS-DE-237] 到达戳 {_done_p}")

    return {"status": "ok", "range": [start, end], "rows_inserted": len(rows),
            "no_data_count": len(no_data), "db_latest_before": db_latest,
            "max_after": maxd, "fp_diff": diff, "anchor": str(anchor_p)}
