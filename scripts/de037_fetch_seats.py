"""DS-DE-037 · 龙虎榜席位明细取数（断点续抓 · 线程池并发 · 限速 · 不碰生产库）。

取数接口: akshare stock_lhb_stock_detail_em(symbol=code, date=YYYYMMDD, flag='买入'/'卖出')
调用粒度: 主表 stock_lhb_detail 的 (code, trade_date) 二元组 × 2 方向 = 441,098 次
并发:    线程池 WORKERS=5 (IO 密集, 线程并发即可达成吞吐; 多进程在本环境 spawn 被沙箱拒)
限速:    线程级信号量 + 每 worker sleep, 总吞吐 ≈ 5 / 0.3 ≈ 16.6 call/s ≈ 7.4h
产物:    data/de037/seat_raw/seat_records.jsonl (线程锁追加)
进度:    data/de037/done.jsonl (每二元组完成追加) + progress_seat.json (定期聚合)
失败:    data/de037/err_pending.jsonl (逐条记, 禁静默跳过; 阈值 5%)

本阶段不写生产库。抓完由 de037_ingest_seats.py 走 DS-DE-008 六步灌 stock_lhb_seat。
运行: python scripts/de037_fetch_seats.py
"""
import json
import os
import sys
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone, timedelta

warnings.filterwarnings("ignore")

# DS-DE-044 旁路守卫：期望产出下限 + 退出断言 + 失败告警（崩溃路径由 atexit 兜底）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from task_guard import guard_start, guard_snapshot  # noqa: E402

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
PROD_DB = os.path.join(ROOT, "data", "fusiontrader.db")
OUT_DIR = os.path.join(ROOT, "data", "de037")
RAW_DIR = os.path.join(OUT_DIR, "seat_raw")
PROGRESS = os.path.join(OUT_DIR, "progress_seat.json")
ERR_LOG = os.path.join(OUT_DIR, "err_pending.jsonl")
DONE_LOG = os.path.join(OUT_DIR, "done.jsonl")
RECORDS = os.path.join(RAW_DIR, "seat_records.jsonl")
WORKERS = 5
SLEEP = 0.3
RETRY = 2
CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")

_lock = threading.Lock()
_TSET = None
_TDATES = None
_STATS = {"calls": 0, "rows": 0, "done": 0, "err": 0}


def get_binary_tuples():
    import sqlite3
    conn = sqlite3.connect("file:%s?mode=ro" % PROD_DB.replace("\\", "/"), uri=True)
    rows = conn.execute(
        "SELECT DISTINCT code, trade_date FROM stock_lhb_detail ORDER BY trade_date, code").fetchall()
    conn.close()
    return [(r[0], r[1]) for r in rows]


def get_trade_dates():
    import sqlite3
    conn = sqlite3.connect("file:%s?mode=ro" % PROD_DB.replace("\\", "/"), uri=True)
    ds = [r[0] for r in conn.execute("SELECT trade_date FROM trade_calendar ORDER BY trade_date")]
    conn.close()
    return ds


def init_worker():
    global _TSET, _TDATES
    _TDATES = get_trade_dates()
    _TSET = {d: i for i, d in enumerate(_TDATES)}


def next_as_of(trade_date):
    idx = _TSET.get(trade_date)
    if idx is not None and idx + 1 < len(_TDATES):
        return _TDATES[idx + 1]
    y, m, d = map(int, trade_date.split("-"))
    return date.fromordinal(date(y, m, d).toordinal() + 1).isoformat()


def derive_seat_type(seat_name):
    if seat_name == "机构专用":
        return "institution"
    for kw in ("证券", "营业部", "分公司", "总部"):
        if kw in seat_name:
            return "brokerage"
    return "other"


def _num(v):
    s = str(v)
    if v is None or s == "nan" or s == "None":
        return None
    try:
        return float(v)
    except Exception:
        return None


def fetch_records(code, trade_date):
    """抓 (code,trade_date) 两方向 -> list[record]。无席位数据(接口 None)视为空结果非错误。"""
    import akshare as ak
    yyyymmdd = trade_date.replace("-", "")
    recs = []
    for flag in ("买入", "卖出"):
        direction_recs = []
        no_data = False
        last_err = None
        for attempt in range(RETRY + 1):
            try:
                # T1 (DS-DE-037 退回补充): 东财接口要求纯 6 位代码，剥掉 baostock 前缀 (sz./sh.)
                symbol = code.split('.')[-1]
                df = ak.stock_lhb_stock_detail_em(symbol=symbol, date=yyyymmdd, flag=flag)
                if df is None or len(df) == 0:
                    direction_recs = []
                    no_data = True
                    break
                direction = "buy" if flag == "买入" else "sell"
                as_of = next_as_of(trade_date)
                for _, r in df.iterrows():
                    seat_name = str(r["交易营业部名称"])
                    direction_recs.append({
                        "code": code, "trade_date": trade_date, "direction": direction,
                        "vendor_seq": _num(r["序号"]) and int(r["序号"]) or None,
                        "reason": str(r["类型"]),
                        "seat_name": seat_name,
                        "seat_type": derive_seat_type(seat_name),
                        "buy_amt": _num(r["买入金额"]),
                        "buy_ratio": _num(r["买入金额-占总成交比例"]),
                        "sell_amt": _num(r["卖出金额"]),
                        "sell_ratio": _num(r["卖出金额-占总成交比例"]),
                        "net_amt": _num(r["净额"]) or 0.0,
                        "as_of": as_of, "source": "post_close",
                        "source_tag": "single_source_official",
                    })
                no_data = False
                break
            except Exception as e:
                # T2 (DS-DE-037 退回补充): TypeError 一律走重试/报错路径，不得映射为 no_data。
                # no_data 仅允许由上方 `df is None or len(df)==0` 判定；其余异常重试后向上抛出。
                last_err = repr(e)[:200]
                direction_recs = []
                time.sleep(1.0)
        if not no_data and not direction_recs and last_err:
            raise RuntimeError("flag=%s %s" % (flag, last_err))
        recs.extend(direction_recs)
        time.sleep(SLEEP)
    from collections import defaultdict
    groups = defaultdict(list)
    for rec in recs:
        groups[(rec["reason"], rec["direction"])].append(rec)
    for (reason, direction), rows in groups.items():
        rows.sort(key=lambda x: x["vendor_seq"] if x["vendor_seq"] is not None else 999)
        for rank_i, rec in enumerate(rows, start=1):
            rec["rank"] = rank_i
    return recs


def process_tuple(code, trade_date):
    key = "%s|%s" % (code, trade_date)
    try:
        recs = fetch_records(code, trade_date)
        with _lock:
            with open(RECORDS, "a", encoding="utf-8") as f:
                for rec in recs:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            _STATS["calls"] += 2
            _STATS["rows"] += len(recs)
            _STATS["done"] += 1
            with open(DONE_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"key": key, "status": "ok", "rows": len(recs),
                                    "ts": now_ts()}, ensure_ascii=False) + "\n")
        return ("ok", len(recs), None)
    except Exception as e:
        with _lock:
            _STATS["err"] += 1
            with open(ERR_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"code": code, "trade_date": trade_date,
                                    "err": str(e)[:200], "ts": now_ts()}, ensure_ascii=False) + "\n")
            with open(DONE_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"key": key, "status": "err", "rows": 0,
                                    "ts": now_ts()}, ensure_ascii=False) + "\n")
        return ("err", 0, str(e)[:200])


def repair_tail(path, corrupt_out):
    """T5 尾部自愈：进程被强杀可能在文件尾部留下 NUL 填充残尾。

    定位最后一个换行；若其后仍有内容（非空白），把残尾另存 corrupt_out（禁删，R7），
    再把原文件截断到最后一个换行（含）。返回 (截断后字节数, 残尾字节数)。
    文件不存在或尾部干净返回 (0, 0)。
    """
    if not os.path.exists(path):
        return (0, 0)
    with open(path, "rb") as f:
        data = f.read()
    last_nl = data.rfind(b"\n")
    tail = data[last_nl + 1:]
    # 正常 jsonl 应以换行结尾，换行之后不应有任何字节；
    # 强杀留下的 NUL 填充残尾（全 \x00）会让 json.loads 崩溃，必须截断归档。
    if not tail:
        return (0, 0)
    with open(corrupt_out, "wb") as f:
        f.write(tail)
    with open(path, "r+b") as f:
        f.truncate(last_nl + 1)
    return (last_nl + 1, len(tail))


def aggregate(total):
    done = set()
    n_rows = 0
    n_err = 0
    bad = 0
    if os.path.exists(DONE_LOG):
        with open(DONE_LOG, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    bad += 1  # 坏行跳过并计数，不静默
                    continue
                if r.get("status") == "ok":
                    if r["key"] not in done:
                        done.add(r["key"])
                        n_rows += r["rows"]
                else:
                    n_err += 1
    if bad:
        print("[%s] aggregate 跳过坏行 skipped_bad_lines=%d" % (now_ts(), bad), flush=True)
    prog = {"as_of": now_ts(), "total_tuples": total, "done": len(done),
            "rows": n_rows, "err": n_err, "calls_est": len(done) * 2,
            "pct": round(100.0 * len(done) / max(total, 1), 3)}
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(prog, f, ensure_ascii=False, indent=2)
    return prog


def load_done_keys():
    done = set()
    bad = 0
    if os.path.exists(DONE_LOG):
        with open(DONE_LOG, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        r = json.loads(line)
                    except Exception:
                        bad += 1  # 坏行跳过并计数，不静默
                        continue
                    if r.get("status") == "ok":
                        done.add(r["key"])
    if bad:
        print("[%s] load_done_keys 跳过坏行 skipped_bad_lines=%d" % (now_ts(), bad), flush=True)
    return done


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    # T5 尾部自愈：启动先修复强杀留下的 NUL 残尾（残尾另存归档，禁删）
    for _p, _tag in [(DONE_LOG, "done_corrupt_tail_20261113.txt"),
                     (RECORDS, "seat_records_corrupt_tail_20261113.txt")]:
        _cut, _tailn = repair_tail(_p, os.path.join(OUT_DIR, _tag))
        if _tailn:
            print("[%s] 尾部修复 %s: 截断至 %d 字节, 残尾 %d 字节已另存 %s"
                  % (now_ts(), os.path.basename(_p), _cut, _tailn, _tag), flush=True)
    tuples = get_binary_tuples()
    done = load_done_keys()
    pending = [t for t in tuples if "%s|%s" % (t[0], t[1]) not in done]
    init_worker()
    # DS-DE-044 守卫：本次运行期望产出下限（rows 增量）。取启动时基线 + 待抓量的一半作下限，
    # 崩溃/零产出时实际 < 下限 -> 告警 + 非零退出（atexit 兜底）。不改动抓取主流程。
    _base_rows = aggregate(len(tuples)).get("rows", 0)
    _expected_min = _base_rows + max(1, len(pending) // 2)
    guard_start("DE037", progress_json=os.path.join(OUT_DIR, "progress_seat.json"),
                metric="rows", expected_min=_expected_min)
    print("[%s] 总=%d 已完成=%d 待抓=%d 调用预估=%d" %
          (now_ts(), len(tuples), len(done), len(pending), len(pending) * 2), flush=True)
    if not pending:
        aggregate(len(tuples))
        print("全部已完成。")
        return
    t0 = time.time()
    last_print = len(done)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = [ex.submit(process_tuple, c, t) for (c, t) in pending]
        # 主线程定期打印进度
        import concurrent.futures
        done_cnt = len(done)
        for fut in concurrent.futures.as_completed(futures):
            done_cnt += 1
            if done_cnt - last_print >= 500:
                p = aggregate(len(tuples))
                guard_snapshot("DE037")  # DS-DE-044：刷新实际产出缓存
                elapsed = time.time() - t0
                rate = (done_cnt - len(done)) / elapsed
                remain = len(tuples) - done_cnt
                eta_h = remain / rate / 3600 if rate > 0 else 0
                print("[%s] done=%d/%d (%.2f%%) rows=%d err=%d ETA=%.1fh" %
                      (now_ts(), p["done"], p["total_tuples"], p["pct"],
                       p["rows"], p["err"], eta_h), flush=True)
                last_print = done_cnt
    p = aggregate(len(tuples))
    guard_snapshot("DE037")  # DS-DE-044：结束前刷新
    print("[%s] 取数完成: %s" % (now_ts(), json.dumps(p, ensure_ascii=False)), flush=True)


if __name__ == "__main__":
    main()
