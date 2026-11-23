#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-066 执行脚本：更正 DS-DE-022 两处轻微缺陷（F-1/F-2）。
- F-1：disposition_78.json 34条已补入行中13条 agree_sources==['cninfo_pdf'] 的，补入 'lday_corroboration'、
      independent_sources_agree 改为 2、新增 corroboration_endpoint='end_date'。
- F-2：交付件 §一 1,871 → 1,868，行末追加更正注记（R7 追加写不删原文）。
- 留痕：data/de066/ 备份 + 前后对比 + 差异报告 + 运行日志。
- 零越界：不改生产库、不改 registry、不判准入/gate、不触样本外。
"""
import json
import os
import shutil
import datetime
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISP = os.path.join(ROOT, "data", "de022", "disposition_78.json")
DELIV = os.path.join(ROOT, "虚拟团队", "流转", "交付-DS-DE-022-stock_st_period缺口补源-数据工程.md")
OUT_DIR = os.path.join(ROOT, "data", "de066")
LOG = os.path.join(OUT_DIR, "run_de066.log")

def ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

_log_fh = None

def log(msg):
    global _log_fh
    line = "[%s] %s" % (ts(), msg)
    print(line)
    if _log_fh:
        _log_fh.write(line + "\n")
        _log_fh.flush()


def open_log():
    global _log_fh
    os.makedirs(OUT_DIR, exist_ok=True)
    _log_fh = open(LOG, "a", encoding="utf-8")
    _log_fh.write("=" * 72 + "\n")
    _log_fh.write("DS-DE-066 执行 @ %s\n" % ts())
    _log_fh.write("=" * 72 + "\n")
    _log_fh.flush()


def close_log():
    global _log_fh
    if _log_fh:
        _log_fh.close()
        _log_fh = None


def main():
    open_log()
    log("=== DS-DE-066 开始（DE-022 F-1/F-2 更正） ===")

    # ---------- 留痕 1：备份 ----------
    backup = os.path.join(OUT_DIR, "disposition_78_before_de066.json")
    shutil.copy2(DISP, backup)
    log("留痕：备份 disposition_78.json → %s（%d 字节）" % (backup, os.path.getsize(backup)))

    deliv_before = os.path.join(OUT_DIR, "交付件_de022_before_de066.md")
    shutil.copy2(DELIV, deliv_before)
    log("留痕：备份交付件 → %s（%d 字节）" % (deliv_before, os.path.getsize(deliv_before)))

    # ---------- 读原始 ----------
    with open(DISP, encoding="utf-8") as f:
        d_before = json.load(f)
    items = d_before["items"]
    inserted_idx = [i for i, r in enumerate(items) if r.get("inserted_row")]
    cninfo_only_inserted = [i for i in inserted_idx if items[i].get("agree_sources") == ["cninfo_pdf"]]
    log("已补入 %d 条，其中 cninfo_pdf-only %d 条（索引 %s）" %
        (len(inserted_idx), len(cninfo_only_inserted), cninfo_only_inserted))

    assert len(cninfo_only_inserted) == 13, "预期 13 条 cninfo_pdf-only 已补入行，实测 %d" % len(cninfo_only_inserted)

    # ---------- F-1：修改 13 条 ----------
    for i in cninfo_only_inserted:
        r = items[i]
        r["agree_sources"] = ["cninfo_pdf", "lday_corroboration"]
        r["independent_sources_agree"] = 2
        r["corroboration_endpoint"] = "end_date"
    log("F-1：13 条 agree_sources 已补入 'lday_corroboration'，independent_sources_agree→2，新增 corroboration_endpoint='end_date'")

    # ---------- 留痕 2：修改后 JSON 对比 ----------
    after_path = os.path.join(OUT_DIR, "disposition_78_after_de066.json")
    with open(after_path, "w", encoding="utf-8") as f:
        json.dump(d_before, f, ensure_ascii=False, indent=1)
    log("留痕：修改后 JSON 落 %s" % after_path)

    diff_path = os.path.join(OUT_DIR, "de066_diff_report.json")
    diffs = []
    for i in cninfo_only_inserted:
        b = json.load(open(backup, encoding="utf-8"))["items"][i]
        a = d_before["items"][i]
        diffs.append({
            "index": i, "code": a.get("code"), "n": a.get("n"),
            "before_agree_sources": b.get("agree_sources"),
            "after_agree_sources": a.get("agree_sources"),
            "before_indep": b.get("independent_sources_agree"),
            "after_indep": a.get("independent_sources_agree"),
            "after_corroboration_endpoint": a.get("corroboration_endpoint"),
        })
    with open(diff_path, "w", encoding="utf-8") as f:
        json.dump({"total_modified": len(diffs), "items": diffs}, f, ensure_ascii=False, indent=2)
    log("留痕：差异报告落 %s（%d 条变更）" % (diff_path, len(diffs)))

    # ---------- 写回主 JSON（R7：只追加字段，不删原文） ----------
    with open(DISP, "w", encoding="utf-8") as f:
        json.dump(d_before, f, ensure_ascii=False, indent=1)
    log("F-1 已写回主 JSON %s" % DISP)

    # ---------- F-2：交付件 1,871 → 1,868 ----------
    with open(DELIV, encoding="utf-8") as f:
        lines = f.readlines()
    assert len(lines) >= 34, "交付件行数不足 34"
    assert "1,871" in lines[33], "第 34 行未找到 1,871，原文可能已变，需人工核实"
    old_line = lines[33]
    lines[33] = old_line.replace("1,871", "1,868")
    lines[33] = lines[33].rstrip("\n") + "\n> 📌 更正注记（PM-242，2026-11-16）：原统计 1,871 条误差 3 条，实测 1,868 条（`profile_parsed.json` 实测 st_name_records=1,868），已更正\n"
    with open(DELIV, "w", encoding="utf-8") as f:
        f.writelines(lines)
    log("F-2：交付件 §一第 34 行 1,871 → 1,868，行末追加更正注记")

    # ---------- 验收自检 ----------
    with open(DISP, encoding="utf-8") as f:
        d_verify = json.load(f)
    v_idx = [i for i, r in enumerate(d_verify["items"]) if r.get("inserted_row") and r.get("agree_sources") == ["cninfo_pdf", "lday_corroboration"]]
    log("验收 F-1：%d 条已补入行 agree_sources 含 'lday_corroboration'" % len(v_idx))
    all_ok = all(d_verify["items"][i].get("independent_sources_agree") == 2 and d_verify["items"][i].get("corroboration_endpoint") == "end_date" for i in v_idx)
    log("验收 F-1：13 条 independent_sources_agree=2 且 corroboration_endpoint='end_date' → %s" % ("PASS" if all_ok else "FAIL"))
    assert len(v_idx) == 13, "F-1 验收失败：预期 13 条，实测 %d" % len(v_idx)
    assert all_ok, "F-1 验收失败：字段值不符"

    with open(DELIV, encoding="utf-8") as f:
        deliv_text = f.read()
    has_1868 = "1,868 条 ST 名称" in deliv_text
    has_note = "更正注记（PM-242，2026-11-16）" in deliv_text
    log("验收 F-2：交付件含 '1,868 条 ST 名称' → %s；含更正注记 → %s" % (has_1868, has_note))
    assert has_1868 and has_note, "F-2 验收失败"

    log("=== DS-DE-066 完成：F-1 13 条 + F-2 1 处，全部 PASS ===")
    close_log()
    return 0


if __name__ == "__main__":
    sys.exit(main())
