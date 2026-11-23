"""DS-DE-037 退回补充 · T4 观察窗监控（只读，不写任何业务文件）。

每 60s 记录一次：
  - seat_raw/seat_records.jsonl 行数（取数真实产出）
  - done.jsonl 总行数 + rows>0 的 key 数（修正后应有 >0）
  - de037_fetch_seats.py 进程是否存活
观察约 32 分钟（覆盖重启后首个 15min 触发点及其后持续产出）。
"""
import os, time, json, subprocess, datetime

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
REC = os.path.join(ROOT, "data/de037/seat_raw/seat_records.jsonl")
DONE = os.path.join(ROOT, "data/de037/done.jsonl")
LOG = os.path.join(ROOT, "data/de037/observe_30min.log")
CST = datetime.timezone(datetime.timedelta(hours=8))


def proc_running():
    try:
        import psutil
        for p in psutil.process_iter(["cmdline"]):
            try:
                if "de037_fetch_seats.py" in " ".join(p.info["cmdline"] or []):
                    return "yes"
            except Exception:
                pass
        return "no"
    except Exception:
        return "n/a"


def snapshot():
    recs = 0
    if os.path.exists(REC):
        with open(REC, encoding="utf-8", errors="ignore") as f:
            recs = sum(1 for _ in f)
    done_lines = 0
    rows0 = 0
    if os.path.exists(DONE):
        with open(DONE, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                done_lines += 1
                if r.get("rows", 0) > 0:
                    rows0 += 1
    return recs, done_lines, rows0, proc_running()


def main():
    first = None
    with open(LOG, "w", encoding="utf-8") as log:
        log.write("observe_start=%s\n" % datetime.datetime.now(CST).strftime("%H:%M:%S"))
        for i in range(32):  # 32 * 60s ≈ 32 min
            ts = datetime.datetime.now(CST).strftime("%H:%M:%S")
            recs, done_lines, rows0, proc = snapshot()
            log.write("%s recs=%d done=%d rows0=%d proc=%s\n" % (ts, recs, done_lines, rows0, proc))
            log.flush()
            if first is None and rows0 > 0:
                first = ts
                log.write("FIRST_ROWS0_AT %s\n" % ts)
                log.flush()
            time.sleep(60)
        log.write("OBSERVE_DONE first_rows0=%s\n" % first)


if __name__ == "__main__":
    main()
