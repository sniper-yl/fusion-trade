#!/usr/bin/env python
"""阶段1 · 补齐全市场复权因子 —— 数据工程执行驱动（不改生产代码）。

依据：
  - 《派单-阶段1-补齐复权因子-数据工程.md》v2（17:46 修订）
  - 《裁定-阶段1-复权因子1.0边界.md》
  - 台账 #68 Q0/Q4/Q5/Q6 裁定

口径：
  1. 因子数值来源 = baostock query_adjust_factor **全历史**（Q0：本次不换源，
     「后续优先本地」自下个数据工程单生效）。
  2. 零事件举证 = 本地 TDX gbbq。仅取 category=1 且 datetime <= ASOF_CUTOFF
     的记录（Q4/Q6 前视防护，21 条未来除权预案一律排除）。
     - baostock 查成功 + 零事件 + 本地**有**除权记录 → 判定口径矛盾，抛哨兵，
       该票留 NULL 并进失败清单，禁止填 1.0（Q5 / R1）。
     - baostock 查成功 + 零事件 + 本地**无**除权记录 → 按 1.0 边界裁定填 1.0。
  3. 本脚本只在**本进程内**包装 fetch_adj_factor_events，不改任何生产模块文件；
     亦不引入第二套复权计算（R4/R5 单点不受影响）。

用法：
  # 小样探测（不写库）
  python scripts/run_adjfactor_backfill.py --limit 20 --dry-run
  # 全量回填（分批，每批独立会话，抗服务端瞬断）
  python scripts/run_adjfactor_backfill.py
  # 只补失败票
  python scripts/run_adjfactor_backfill.py --codes-file data/adjfactor_failed_codes.txt --no-retry
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data import universe_etl as ue  # noqa: E402
from src.data.bulk_baostock import (  # noqa: E402
    AdjFactorFetchError,
    bao_session,
    fetch_adj_factor_events,
)

GBBQ_PATH = r"D:\new_tdx\T0002\hq_cache\gbbq"
# Q6：本地源仅允许引入 2026-10-30 前数据；Q4：datetime <= 交易日截断
ASOF_CUTOFF = 20261030


def load_local_xdxr_codes():
    """返回 (有窗口内除权除息记录的代码集合, 记录条数)。只读本地文件。"""
    from pytdx.reader.gbbq_reader import GbbqReader

    df = GbbqReader().get_df(GBBQ_PATH)
    hit = df[(df["category"] == 1) & (df["datetime"] <= ASOF_CUTOFF)]
    pref = hit["market"].map({1: "sh", 0: "sz", 2: "bj"})
    codes = set((pref + "." + hit["code"]).tolist())
    return codes, len(hit), len(df)


def probe_baostock(hard_timeout=30):
    """GO/NO-GO 前置探针：独立子进程 + 硬超时。

    baostock.util.socketutil.send_msg 在服务端关闭连接时 recv() 返回 b''，
    其 while True 循环不判断空字节，会无限空转（socket timeout 也救不了）。
    因此必须把探针放进可被外部强杀的子进程，否则主流程会挂死而不上报。
    """
    snippet = (
        "import socket, baostock as bs\n"
        "socket.setdefaulttimeout(8)\n"
        "lg = bs.login()\n"
        "assert lg.error_code == '0', lg.error_msg\n"
        "rs = bs.query_adjust_factor(code='sh.600000', start_date='1990-01-01')\n"
        "n = 0\n"
        "while rs.error_code == '0' and rs.next(): n += 1\n"
        "assert rs.error_code == '0' and n > 0\n"
        "print('PROBE_OK rows=%d' % n)\n"
    )
    try:
        r = subprocess.run(
            [sys.executable, "-u", "-c", snippet],
            capture_output=True, text=True, timeout=hard_timeout,
        )
        return ("PROBE_OK" in r.stdout), (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "probe HANG (baostock send_msg recv-loop, %ds hard timeout)" % hard_timeout
    except Exception as exc:
        return False, "probe error: %s" % exc


def get_universe_codes(db_path):
    conn = sqlite3.connect(db_path, timeout=30)
    codes = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT code FROM universe_snapshot WHERE included=1 ORDER BY code"
        )
    ]
    conn.close()
    return codes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--batch", type=int, default=200)
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 只（须配合 --dry-run）")
    ap.add_argument("--dry-run", action="store_true", help="只探测，不写库")
    ap.add_argument("--codes-file", default=None, help="从文件读取代码清单（失败票重跑）")
    ap.add_argument("--no-retry", action="store_true", help="不对失败票做第二轮重试")
    ap.add_argument("--skip-probe", action="store_true", help="跳过 GO/NO-GO 前置探针（不推荐）")
    ap.add_argument("--out", default="data/adjfactor_backfill_result.json")
    args = ap.parse_args()

    if args.limit and not args.dry_run:
        ap.error("--limit 仅允许配合 --dry-run 使用，避免误写部分数据到生产库")

    if not args.skip_probe:
        ok, detail = probe_baostock()
        print("[GO/NO-GO] %s : %s" % ("PASS" if ok else "STOP", detail), flush=True)
        if not ok:
            print("[STOP] 数据源查询不可用，按派单不得降级填充 1.0 / 不得擅自换源；未启动回填。", flush=True)
            sys.exit(2)

    t_start = time.time()
    xdxr_codes, n_hit, n_all = load_local_xdxr_codes()
    print(
        "[gbbq] 全量 %d 行；窗口内(category=1 & datetime<=%d) %d 行 / %d 只代码"
        % (n_all, ASOF_CUTOFF, n_hit, len(xdxr_codes)),
        flush=True,
    )

    if args.codes_file:
        with open(args.codes_file, "r", encoding="utf-8") as f:
            codes = [ln.strip() for ln in f if ln.strip()]
    else:
        codes = get_universe_codes(args.db)
    if args.limit:
        codes = codes[: args.limit]
    print("[codes] 待处理 %d 只" % len(codes), flush=True)

    probe = {"zero_confirmed": [], "zero_conflict": []}
    orig_fetch = ue.fetch_adj_factor_events

    def guarded_fetch(code):
        ev = orig_fetch(code)
        if ev.empty:
            if code in xdxr_codes:
                probe["zero_conflict"].append(code)
                raise AdjFactorFetchError(
                    code,
                    "zero_event_conflict_with_local_gbbq",
                    "LOCAL_GBBQ",
                    "local gbbq has category=1 xdxr records but baostock returned zero events",
                )
            probe["zero_confirmed"].append(code)
        return ev

    ue.fetch_adj_factor_events = guarded_fetch

    if args.dry_run:
        ok = fail = 0
        with bao_session():
            for c in codes:
                try:
                    ev = guarded_fetch(c)
                    ok += 1
                    if ev.empty:
                        print("  ZERO-EVENT %s" % c, flush=True)
                except AdjFactorFetchError as e:
                    fail += 1
                    print("  FETCH-FAIL %s : %s" % (c, e), flush=True)
        print(
            "[dry-run] ok=%d fail=%d zero_confirmed=%d zero_conflict=%s elapsed=%.1fs"
            % (ok, fail, len(probe["zero_confirmed"]), probe["zero_conflict"], time.time() - t_start),
            flush=True,
        )
        return

    batches = [codes[i : i + args.batch] for i in range(0, len(codes), args.batch)]
    updated = 0
    all_zero, all_failed = [], []
    for bi, batch in enumerate(batches, 1):
        t0 = time.time()
        try:
            r = ue.stage_daily_adjfactor(db_path=args.db, codes=batch, resume=False)
        except Exception as exc:  # 整批会话级失败：整批记为失败，稍后统一重试
            print("[batch %d/%d] SESSION-FAIL %s" % (bi, len(batches), exc), flush=True)
            all_failed.extend((c, "batch_session_error: %s" % exc) for c in batch)
            continue
        updated += r["updated_codes"]
        all_zero.extend(r["zero_event_codes"])
        all_failed.extend(r["failed_codes"])
        print(
            "[batch %d/%d] n=%d updated=%d zero=%d failed=%d elapsed=%.1fs"
            % (
                bi,
                len(batches),
                len(batch),
                r["updated_codes"],
                len(r["zero_event_codes"]),
                len(r["failed_codes"]),
                time.time() - t0,
            ),
            flush=True,
        )
        time.sleep(0.5)

    # 失败票第二轮（换会话重试，专门应对 baostock 瞬断）
    retry_result = None
    retry_codes = sorted({c for c, _ in all_failed})
    if retry_codes and not args.no_retry:
        print("[retry] 第二轮重试 %d 只" % len(retry_codes), flush=True)
        time.sleep(2)
        try:
            r2 = ue.stage_daily_adjfactor(db_path=args.db, codes=retry_codes, resume=False)
            retry_result = {
                "updated": r2["updated_codes"],
                "zero": len(r2["zero_event_codes"]),
                "failed": r2["failed_codes"],
            }
            recovered = {c for c, _ in all_failed} - {c for c, _ in r2["failed_codes"]}
            print(
                "[retry] updated=%d zero=%d still_failed=%d recovered=%d"
                % (
                    r2["updated_codes"],
                    len(r2["zero_event_codes"]),
                    len(r2["failed_codes"]),
                    len(recovered),
                ),
                flush=True,
            )
            all_failed = r2["failed_codes"]
            updated += r2["updated_codes"]
        except Exception as exc:
            print("[retry] SESSION-FAIL %s" % exc, flush=True)
            retry_result = {"error": str(exc)}

    final_failed = sorted({c for c, _ in all_failed})
    failed_txt = os.path.join(ROOT, "data", "adjfactor_failed_codes.txt")
    with open(failed_txt, "w", encoding="utf-8") as f:
        for c in final_failed:
            f.write(c + "\n")

    result = {
        "db": args.db,
        "codes_total": len(codes),
        "batches": len(batches),
        "batch_size": args.batch,
        "asof_cutoff": ASOF_CUTOFF,
        "local_xdxr_codes": len(xdxr_codes),
        "updated_codes": updated,
        "zero_event_codes": sorted(set(all_zero)),
        "zero_event_conflict": probe["zero_conflict"],
        "failed_codes": all_failed,
        "final_failed_count": len(final_failed),
        "failed_list_file": "data/adjfactor_failed_codes.txt",
        "retry": retry_result,
        "elapsed_sec": round(time.time() - t_start, 1),
    }
    out_path = os.path.join(ROOT, args.out)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(
        "[done] updated=%d zero=%d failed=%d result=%s elapsed=%.1fs"
        % (updated, len(set(all_zero)), len(final_failed), args.out, time.time() - t_start),
        flush=True,
    )


if __name__ == "__main__":
    main()
