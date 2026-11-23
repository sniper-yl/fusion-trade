"""DS-DE-037 退回补充 · T6 30 分钟观察窗证据采集（只读，不干预任务）。

启用计划任务后，等待首次触发 + 观察 30 分钟：
  - 每 60s 采样 done.jsonl(ok数/err数)、seat_records.jsonl 行数
  - 统计计划任务日志 fetch_seats.log 中 traceback 出现次数（启动后新增）
  - 计划任务 LastTaskResult
落 data/de037/observe_t6_evidence.json。运行约 32 分钟后退出。
"""
import json
import os
import time
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")
OUT_DIR = r"D:/文档/WorkBuddy/FusionTrader/data/de037"
DONE = os.path.join(OUT_DIR, "done.jsonl")
REC = os.path.join(OUT_DIR, "seat_raw", "seat_records.jsonl")
LOG = os.path.join(OUT_DIR, "fetch_seats.log")
EV = os.path.join(OUT_DIR, "observe_t6_evidence.json")

# 首次触发 01:47:17；等待到 01:48 再开始正式观察，观察 30 分钟（到 ~02:18）
WAIT_UNTIL = datetime.now(CST).replace(hour=1, minute=48, second=0, microsecond=0)
if datetime.now(CST) < WAIT_UNTIL:
    time.sleep((WAIT_UNTIL - datetime.now(CST)).total_seconds())


def count_jsonl(path):
    ok = err = bad = 0
    rows = 0
    if not os.path.exists(path):
        return ok, err, bad, rows
    with open(path, "rb") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                r = json.loads(s)
            except Exception:
                bad += 1
                continue
            if path == DONE:
                if r.get("status") == "ok":
                    ok += 1
                    rows += r.get("rows", 0)
                else:
                    err += 1
            else:
                ok += 1
    return ok, err, bad, rows


def count_traceback():
    if not os.path.exists(LOG):
        return 0
    with open(LOG, "rb") as f:
        return f.read().count(b"Traceback")


samples = []
tb_base = count_traceback()
t_end = time.time() + 30 * 60
while time.time() < t_end:
    dok, derr, dbad, drows = count_jsonl(DONE)
    rok, _, rbad, _ = count_jsonl(REC)
    tb = count_traceback()
    samples.append({
        "ts": now_ts(), "done_ok": dok, "done_err": derr, "done_bad": dbad,
        "rows": drows, "records": rok, "records_bad": rbad,
        "traceback_total": tb, "traceback_new": tb - tb_base,
    })
    time.sleep(60)

dok, derr, dbad, drows = count_jsonl(DONE)
rok, _, rbad, _ = count_jsonl(REC)
first, last = samples[0], samples[-1]
summary = {
    "observe_start": first["ts"], "observe_end": last["ts"],
    "done_ok_first": first["done_ok"], "done_ok_last": last["done_ok"],
    "done_ok_increased": last["done_ok"] > first["done_ok"],
    "rows_first": first["rows"], "rows_last": last["rows"],
    "rows_increased": last["rows"] > first["rows"],
    "records_first": first["records"], "records_last": last["records"],
    "records_increased": last["records"] > first["records"],
    "done_bad_total": last["done_bad"], "records_bad_total": last["records_bad"],
    "traceback_new_during_window": last["traceback_new"],
    "final_done_ok": dok, "final_done_err": derr, "final_rows": drows,
    "final_records": rok,
}
out = {"summary": summary, "samples": samples}
with open(EV, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("[T6] observation written:", now_ts())
print(json.dumps(summary, ensure_ascii=False, indent=2))