# -*- coding: utf-8 -*-
"""
DS-DE-029 · A3_fzline 失真 25 分片隔离（OHLC 数值失真，禁止据此入库）
承接角色：数据工程（独立执行，PM-099 §六）
性质：纯隔离 + R7 备份（不删除、可精确回滚；不写库、不改 src/、不判 gate、不恢复策略线）

流程：
  step0_backup   : R7 写前备份 A3_fzline/（25 parquet + manifest + done_shards + failures）
                   → data/_isolated_a3/backup_<ts>/，生成 rollback.sql
  step1_isolate  : 将 25 个失真 parquet 从 shards/ 移入 data/_isolated_a3/（保持原文件名）
                   shards/ 保留 ISOLATED.md 状态标记
  step2_manifest : manifest.json admission pending→isolated，新增 isolation 子对象
  step3_verify   : 隔离区 25 文件字节一致；shards/ 仅剩 ISOLATED.md；分钟线库 5m 未动
用法：
  python de029_isolate_a3.py            # 完整跑
  python de029_isolate_a3.py --only-report  # 仅重出 report（不重做动作）
"""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime

BASE = r"D:\文档\WorkBuddy\FusionTrader"
A3 = os.path.join(BASE, "data", "tdx_parsed", "A3_fzline")
SHARDS = os.path.join(A3, "shards")
ISOLATED = os.path.join(BASE, "data", "_isolated_a3")
MANIFEST = os.path.join(A3, "manifest.json")
MINUTE_DB = os.path.join(BASE, "data", "store_str_minute_history.db")

REPORT = os.path.join(BASE, "data", "de029", "de029_report.json")
FINGERPRINT = os.path.join(BASE, "data", "de029", "fingerprint_after_de029.json")

# 派单 §五验收要点 1 的逐文件字节（25 个）
EXPECTED_BYTES = {
    "part-00000.parquet": 25338645,
    "part-00001.parquet": 18767814,
    "part-00002.parquet": 16183950,
    "part-00003.parquet": 19738531,
    "part-00004.parquet": 19638591,
    "part-00005.parquet": 19653456,
    "part-00006.parquet": 21377909,
    "part-00007.parquet": 21788952,
    "part-00008.parquet": 22701586,
    "part-00009.parquet": 34784993,
    "part-00010.parquet": 39085716,
    "part-00011.parquet": 38325370,
    "part-00012.parquet": 18891813,
    "part-00013.parquet": 20409461,
    "part-00014.parquet": 20422328,
    "part-00015.parquet": 22354449,
    "part-00016.parquet": 19376881,
    "part-00017.parquet": 19608654,
    "part-00018.parquet": 11683455,
    "part-00019.parquet": 17820163,
    "part-00020.parquet": 21869432,
    "part-00021.parquet": 21905605,
    "part-00022.parquet": 26028716,
    "part-00023.parquet": 26287881,
    "part-00024.parquet": 212267,
}
EXPECTED_TOTAL = 544256618  # manifest output_bytes


def ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def md5_file(path, chunk=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def dir_md5(path, files):
    """对一组文件按 (name, size, md5) 排序后做流式指纹。"""
    entries = []
    for fn in sorted(files):
        p = os.path.join(path, fn)
        entries.append((fn, os.path.getsize(p), md5_file(p)))
    raw = json.dumps(entries, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.md5(raw).hexdigest(), entries


def step0_backup(backup_dir, log):
    """R7 写前备份：完整复制 A3_fzline/ 到 backup_dir。"""
    if os.path.isdir(backup_dir) and os.path.isfile(os.path.join(backup_dir, "manifest.json")):
        # 已备份（断点续跑），跳过
        log.append(f"[step0] backup 已存在，跳过复制：{backup_dir}")
        return {"done": True, "reused": True, "backup_dir": backup_dir}

    os.makedirs(backup_dir, exist_ok=True)
    copied = []
    for fn in os.listdir(A3):
        src = os.path.join(A3, fn)
        dst = os.path.join(backup_dir, fn)
        if os.path.isfile(src):
            shutil.copy2(src, dst)
            copied.append(fn)
        elif os.path.isdir(src):
            shutil.copytree(src, dst)
            copied.append(fn + "/")
    log.append(f"[step0] 备份完成：{len(copied)} 项 → {backup_dir}")
    return {"done": True, "reused": False, "backup_dir": backup_dir, "copied": copied}


def gen_rollback_sql(backup_dir, rollback_sql_path):
    """生成精确回滚说明：把隔离目录 25 个 parquet 移回 shards/。"""
    lines = [
        "-- DS-DE-029 回滚说明（精确还原）",
        f"-- 备份：{backup_dir}",
        "-- 回滚 = 把隔离区 25 个 parquet 移回 data/tdx_parsed/A3_fzline/shards/",
        "-- 注意：隔离≠删除，本单未删除任何文件。",
        "",
        "REM 示例（PowerShell）：",
        "REM Move-Item 'D:\\文档\\WorkBuddy\\FusionTrader\\data\\_isolated_a3\\part-*.parquet' "
        "'D:\\文档\\WorkBuddy\\FusionTrader\\data\\tdx_parsed\\A3_fzline\\shards\\'",
        "",
        "REM 如需还原 manifest 的 admission，恢复备份中的 manifest.json 即可。",
        "",
    ]
    with open(rollback_sql_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return rollback_sql_path


def step1_isolate(backup_dir, log):
    """将 25 个失真 parquet 从 shards/ 移入隔离区 data/_isolated_a3/（保持原文件名）。"""
    result = {"moved": [], "shards_left": []}
    for fn in sorted(EXPECTED_BYTES.keys()):
        src = os.path.join(SHARDS, fn)
        dst = os.path.join(ISOLATED, fn)
        if not os.path.isfile(src):
            if os.path.isfile(dst):
                result["moved"].append({"file": fn, "already": True})
                continue
            result["moved"].append({"file": fn, "missing": True})
            continue
        shutil.move(src, dst)
        result["moved"].append({"file": fn, "already": False})
    # shards/ 剩余内容
    result["shards_left"] = sorted(os.listdir(SHARDS))
    log.append(f"[step1] 隔离完成：moved={len([m for m in result['moved'] if not m.get('already')])} "
               f"already={len([m for m in result['moved'] if m.get('already')])} "
               f"missing={len([m for m in result['moved'] if m.get('missing')])}")
    return result


def write_isolated_md(log):
    """shards/ 保留 ISOLATED.md 状态标记。"""
    content = f"""# ISOLATED · A3_fzline 失真分片

> 状态：**已隔离（isolated）**　|　隔离时间：{datetime.now().isoformat()}

## 失真原因
原解析用错 `record_format`（`<HHIIIIfII`，应 `<HHfffffII`），同字节解出 **OHLC 放大失真**
（真实 10.30/10.42/10.29/10.39 被解成 10 亿级垃圾价）；`amount`/`volume` 可直比，仅 OHLC 四列失真。
依据：`A3_fzline/manifest.json` correction（PM-110 更正，用户 14:2x 授权）+ `05-台账.md` 8420/8426/8476/12136。

## 隔离动作
- 25 个失真 parquet（`part-00000`~`part-00024`，共 544 MB / 190,797,738 行）已移入
  `data/_isolated_a3/`（保持原文件名），`shards/` 不再持有任何 parquet。
- **未删除**（隔离≠删除），可精确回滚：把隔离区 parquet 移回 `shards/` 即可。
- 正确 5m 已由 DS-DE-026 用 `<HHfffffII` 灌入分钟线库（`store_str_minute_history.db`，
  `source=de026_tdx_lc5_hist`），本批是错版冗余，隔离以防误用。

## 去向
隔离区：`data/_isolated_a3/`（25 parquet）；R7 备份：`data/_isolated_a3/backup_*/`（完整复制）。
回滚说明见隔离区 `rollback.sql`。
"""
    iso_path = os.path.join(SHARDS, "ISOLATED.md")
    with open(iso_path, "w", encoding="utf-8") as f:
        f.write(content)
    log.append("[step1] ISOLATED.md 已写入 shards/")
    return iso_path


def step2_manifest(backup_dir, log):
    """manifest.json admission pending→isolated，新增 isolation 子对象（追加写不改历史）。"""
    with open(MANIFEST, "r", encoding="utf-8") as f:
        m = json.load(f)
    old_admission = m.get("admission")
    m["admission"] = "isolated"
    m["isolation"] = {
        "date": datetime.now().isoformat(),
        "by": "DS-DE-029（数据工程独立执行）",
        "target": "data/_isolated_a3/",
        "backup": backup_dir,
        "shards_isolated": 25,
        "files": sorted(EXPECTED_BYTES.keys()),
        "bytes_total": EXPECTED_TOTAL,
        "reason": "OHLC 数值失真（record_format 错 <HHIIIIfII），禁止据此入库；正确 5m 已由 DS-DE-026 入库",
        "deleted": False,
        "rollback": "将隔离区 25 parquet 移回 data/tdx_parsed/A3_fzline/shards/",
        "note": "追加写：admission 由 pending 改 isolated，旧值保留于本字段下方 history；不覆盖 correction",
    }
    if "admission_history" not in m:
        m["admission_history"] = []
    if old_admission != "isolated":
        m["admission_history"].append({
            "value": old_admission,
            "until": datetime.now().isoformat(),
            "note": "DS-DE-029 隔离前状态",
        })
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    log.append(f"[step2] manifest admission {old_admission}→isolated，isolation 子对象已加")
    return {"old_admission": old_admission, "new_admission": m["admission"]}


def sync_state_minute(db_path):
    """分钟线库 sync_state 权威计数（不 COUNT(*)）。"""
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute("SELECT freq, last_synced_date, rows FROM sync_state ORDER BY freq")
        return {freq: {"last_synced_date": d, "rows": r} for freq, d, r in cur.fetchall()}
    finally:
        conn.close()


def step3_verify(log):
    """隔离后状态核验。"""
    v = {}
    # 1. 隔离区 25 文件字节一致
    iso_files = sorted(os.listdir(ISOLATED))
    iso_parquet = [f for f in iso_files if f.endswith(".parquet")]
    v["isolated_parquet_count"] = len(iso_parquet)
    v["isolated_bytes_ok"] = []
    v["isolated_bytes_bad"] = []
    for fn in sorted(EXPECTED_BYTES.keys()):
        p = os.path.join(ISOLATED, fn)
        if os.path.isfile(p) and os.path.getsize(p) == EXPECTED_BYTES[fn]:
            v["isolated_bytes_ok"].append(fn)
        else:
            v["isolated_bytes_bad"].append(
                {"file": fn, "size": os.path.getsize(p) if os.path.isfile(p) else None,
                 "expect": EXPECTED_BYTES[fn]})
    v["all_bytes_match"] = (len(v["isolated_bytes_ok"]) == 25 and not v["isolated_bytes_bad"])
    # 2. shards/ 仅剩 ISOLATED.md
    shards_left = sorted(os.listdir(SHARDS))
    v["shards_left"] = shards_left
    v["shards_only_marker"] = (shards_left == ["ISOLATED.md"])
    # 3. 分钟线库 5m 未动
    v["minute_sync_state"] = sync_state_minute(MINUTE_DB)
    v["minute_5m_ok"] = (v["minute_sync_state"].get("5m", {}).get("rows") == 198917846)
    log.append(f"[step3] 核验：isolated={len(v['isolated_bytes_ok'])}/25 字节一致；"
               f"shards_left={shards_left}; 5m rows={v['minute_sync_state'].get('5m', {}).get('rows')}")
    return v


def build_report(backup_dir, step0, step1, step2, step3, log):
    return {
        "task": "DS-DE-029",
        "title": "A3_fzline 失真 25 分片隔离（OHLC 数值失真，禁止据此入库）",
        "actor": "数据工程（独立执行，PM-099 §六）",
        "generated_at": datetime.now().isoformat(),
        "nature": "纯隔离 + R7 备份（不删除、可精确回滚；不写库、不改 src/）",
        "pre": {
            "source_dir": A3,
            "shards_dir": SHARDS,
            "expected_parquet": 25,
            "expected_bytes_total": EXPECTED_TOTAL,
            "manifest_admission_before": "pending",
        },
        "step0_backup": step0,
        "step1_isolate": step1,
        "step2_manifest": step2,
        "step3_verify": step3,
        "verdict": {
            "isolated_complete": step3.get("all_bytes_match"),
            "shards_only_marker": step3.get("shards_only_marker"),
            "minute_5m_untouched": step3.get("minute_5m_ok"),
            "pass": bool(step3.get("all_bytes_match") and step3.get("shards_only_marker")
                         and step3.get("minute_5m_ok")),
        },
        "log": log,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-report", action="store_true")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(REPORT), exist_ok=True)

    if args.only_report:
        with open(REPORT, "r", encoding="utf-8") as f:
            rep = json.load(f)
        rep["generated_at"] = datetime.now().isoformat()
        rep["log"].append(f"[report] 仅重出报告 @ {datetime.now().isoformat()}")
        with open(REPORT, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print(json.dumps(rep["verdict"], ensure_ascii=False, indent=1))
        return

    backup_dir = os.path.join(ISOLATED, "backup_" + ts())
    os.makedirs(ISOLATED, exist_ok=True)

    log = []
    step0 = step0_backup(backup_dir, log)
    rollback_sql = gen_rollback_sql(backup_dir, os.path.join(ISOLATED, "rollback.sql"))
    log.append(f"[step0] rollback.sql → {rollback_sql}")
    step1 = step1_isolate(backup_dir, log)
    iso_md = write_isolated_md(log)
    step2 = step2_manifest(backup_dir, log)
    step3 = step3_verify(log)

    rep = build_report(backup_dir, step0, step1, step2, step3, log)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep["verdict"], ensure_ascii=False, indent=1))
    print(f"[report] → {REPORT}")


if __name__ == "__main__":
    main()
