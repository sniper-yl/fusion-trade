# -*- coding: utf-8 -*-
"""DS-DE-037 二次退回补充 · T5 尾部自愈自检（不启动线程池，避免再强杀制造残尾）。

执行：① 记录修复前两文件行数/大小 ② 调用 repair_tail 截断 NUL 残尾并归档
     ③ 调用 load_done_keys 验证不崩 + 统计坏行 ④ 输出 V6 证据。
"""
import contextlib
import importlib.util
import io
import json
import os
import sys

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
spec = importlib.util.spec_from_file_location(
    "de037", os.path.join(ROOT, "scripts", "de037_fetch_seats.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

out = {"as_of": m.now_ts(), "files": {}}
for tag, path, corrupt in [
        ("done.jsonl", m.DONE_LOG, os.path.join(m.OUT_DIR, "done_corrupt_tail_20261113.txt")),
        ("seat_records.jsonl", m.RECORDS, os.path.join(m.OUT_DIR, "seat_records_corrupt_tail_20261113.txt"))]:
    before_size = os.path.getsize(path) if os.path.exists(path) else 0
    # 修复前行数（按 \n 计）
    with open(path, "rb") as f:
        before_lines = f.read().count(b"\n")
    cut, tailn = m.repair_tail(path, corrupt)
    after_size = os.path.getsize(path)
    with open(path, "rb") as f:
        after_lines = f.read().count(b"\n")
    out["files"][tag] = {
        "before_size": before_size, "before_lines": before_lines,
        "corrupt_tail_bytes": tailn, "corrupt_tail_file": corrupt,
        "corrupt_tail_exists": os.path.exists(corrupt) and tailn > 0,
        "truncated_to": cut, "after_size": after_size, "after_lines": after_lines,
    }
    print("[%s] %s: 前 %d 行/%d B -> 残尾 %d B 归档(%s) -> 后 %d 行/%d B"
          % (m.now_ts(), tag, before_lines, before_size, tailn,
             os.path.basename(corrupt), after_lines, after_size), flush=True)

# load_done_keys 不崩 + 统计坏行
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    done = m.load_done_keys()
captured = buf.getvalue()
out["load_done_keys"] = {
    "ok_keys": len(done), "did_not_crash": True,
    "skipped_bad_lines_in_output": ("skipped_bad_lines" in captured),
    "stdout": captured.strip(),
}
print("[V6] load_done_keys 不崩, ok_keys=%d, 输出含 skipped_bad_lines=%s"
      % (len(done), "skipped_bad_lines" in captured), flush=True)

with open(os.path.join(m.OUT_DIR, "t5_repair_evidence.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("-> data/de037/t5_repair_evidence.json")
