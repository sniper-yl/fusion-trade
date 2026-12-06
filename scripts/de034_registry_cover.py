# -*- coding: utf-8 -*-
"""DS-DE-034 data_source_registry 覆盖起止回写（架构判定-阶段0-轮次02 §四 遗留②）。

依据：架构判定-阶段0-轮次02-架构.md §四 遗留② + 数据字典.md L118 + DS-DE-008 六步安全通道。

关键区分（不得搞错）：
- baostock（kind=core）：补「声明值」cover_start/cover_end，notes 写明「声明值·未实测」，
  quality_status 维持 declared_unverified 不得升 ok；
- DATA-033~038（kind=candidate）6 行：一律禁止强填 cover_start/cover_end，
  只在 notes 回写「覆盖起止待实测后填」；
- 另 9 行：零改动。

声明值来源（禁造数，PM-083/PM-098 联网核实）：
  baostock.com 首页「数据范围说明」（V0.8.9，2024/05/31）：
  股票日/周/月K线数据，时间范围 1990-12-19 至今。
  API 文档 query_history_k_data_plus：start 为空时取 2015-01-01（漏史陷阱，数据字典 §二）。

六步安全通道（DS-DE-008）：备份 → 副本验证 → 前后逐表指纹 → 回滚预案 → 新锚点 → 24h 回写。
用法：
  python scripts/de034_registry_cover.py snapshot     # 只读：16 行快照 + before 指纹
  python scripts/de034_registry_cover.py backup       # 备份 + 副本验证（不写生产库）
  python scripts/de034_registry_cover.py write        # 写生产库 + after 指纹 + 16 行对照
脚本落 scripts/，不落 src/。
"""
import os
import sys
import json
import shutil
import sqlite3
import hashlib
from datetime import datetime

import db_snapshot  # DS-DE-277：写库前快照统一助手

OUT = "data/de034"
PROD = "data/fusiontrader.db"
TBL = "data_source_registry"

# ---- 本单写入定义 ----
BAOSTOCK = {
    "name": "baostock",
    "cover_start": "1990-12-19",
    "cover_end": "2026-11-12",
    "notes_append": (
        " | DS-DE-034(2026-11-12)声明值登记: 覆盖起止=声明值 1990-12-19~2026-11-12。"
        "官方声明(baostock.com 首页「数据范围说明」V0.8.9): 股票日/周/月K线 1990-12-19 至今; "
        "API query_history_k_data_plus start 缺省 2015-01-01 属漏史陷阱(数据字典§二)。"
        "cover_end=登记日(官方「至今」为滚动概念, 非固定值)。本值未实测(baostock 现挂死, "
        "SL-009 §二组1; DEV-003 待实测), quality_status 维持 declared_unverified 不升 ok。"
    ),
}
# candidate 6 行：禁强填，只 notes 回写
CANDIDATES = ["DATA-033", "DATA-034", "DATA-035", "DATA-036", "DATA-037", "DATA-038"]
CAND_NOTES_APPEND = (
    " | DS-DE-034(2026-11-12): 覆盖起止待实测后填——candidate 无实测覆盖区间, "
    "本单禁强填, cover_start/cover_end 保持 NULL。"
)
TAG = "DS-DE-034"


def now_ts():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def table_fingerprint(db_path):
    """逐表 rows + 内容 md5（流式，避免 fetchall 爆内存）。只读。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    conn.execute("PRAGMA query_only=1")
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute('SELECT * FROM "%s"' % t):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def snap_rows(db_path):
    """16 行全字段快照（只读）。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    conn.execute("PRAGMA query_only=1")
    rows = []
    for r in conn.execute(
            "SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes "
            "FROM %s" % TBL):
        rows.append({"name": r[0], "kind": r[1], "cover_start": r[2],
                     "cover_end": r[3], "frequency": r[4],
                     "quality_status": r[5], "notes": r[6]})
    conn.close()
    return rows


def build_plan(rows):
    """生成写入计划（逐行目标新值），并回报「零改动行数」。"""
    plan = []
    untouched = []
    for r in rows:
        nm = r["name"]
        new = dict(r)
        if nm == BAOSTOCK["name"] and TAG not in (r["notes"] or ""):
            new["cover_start"] = BAOSTOCK["cover_start"]
            new["cover_end"] = BAOSTOCK["cover_end"]
            new["notes"] = (r["notes"] or "") + BAOSTOCK["notes_append"]
            plan.append(("baostock", new))
        elif nm in CANDIDATES and TAG not in (r["notes"] or ""):
            new["notes"] = (r["notes"] or "") + CAND_NOTES_APPEND
            plan.append(("candidate", new))
        else:
            untouched.append(nm)
    return plan, untouched


def apply_plan(conn, plan):
    """在给定连接上执行写入（幂等：notes 已含 TAG 则跳过）。

    关键：notes 直接赋「完整新值」（build_plan 已基于原 notes 追加本单标记），
    不得再用 'notes || ?' 拼接——否则会把已含原内容的完整值再拼一遍造成重复。
    """
    n = 0
    for kind, row in plan:
        if kind == "baostock":
            sql = ("UPDATE %s SET cover_start = ?, cover_end = ?, notes = ? "
                   "WHERE name = ?" % TBL)
            args = [row["cover_start"], row["cover_end"], row["notes"], row["name"]]
        else:  # candidate：只 notes，cover 不动（保持 NULL，禁强填）
            sql = "UPDATE %s SET notes = ? WHERE name = ?" % TBL
            args = [row["notes"], row["name"]]
        cur = conn.execute(sql, args)
        if cur.rowcount:
            n += 1
    return n


def do_snapshot():
    os.makedirs(OUT, exist_ok=True)
    rows = snap_rows(PROD)
    with open(os.path.join(OUT, "registry_rows_before_de034.json"), "w",
                encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "rows": rows}, f, ensure_ascii=False, indent=1)
    print("[snapshot] 16 行快照 rows=%d -> %s" % (len(rows), OUT))
    fp = table_fingerprint(PROD)
    with open(os.path.join(OUT, "fingerprint_before_de034.json"), "w",
                encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "db": PROD, "tables": fp}, f,
                  ensure_ascii=False, indent=1)
    print("[snapshot] before 指纹 表数=%d -> fingerprint_before_de034.json" % len(fp))


def do_backup():
    os.makedirs(OUT, exist_ok=True)
    rows = snap_rows(PROD)
    plan, untouched = build_plan(rows)
    print("[plan] 写入计划 %d 行 / 零改动 %d 行: %s" % (len(plan), len(untouched), untouched))
    for k, row in plan:
        print("   [%s] %s cover=%s~%s" % (k, row["name"], row["cover_start"], row["cover_end"]))

    # 备份（纯净副本＝回滚锚点，本脚本禁止在其上写入）
    bdir = os.path.join(OUT, "backup_%s" % stamp())
    os.makedirs(bdir, exist_ok=True)
    bpath = os.path.join(bdir, "fusiontrader.db")
    if not os.path.exists(bpath):
        print("[backup] 复制 %s -> %s ..." % (PROD, bpath))
        db_snapshot.snapshot(PROD, bdir, "fusiontrader", keep=2, dest=bpath)
    bsize = os.path.getsize(bpath)
    bmd5 = md5_file(bpath)
    print("[backup] 纯净备份完成 size=%d md5=%s" % (bsize, bmd5))

    # 副本验证：另复制一份「验证副本」执行写入，备份本体保持纯净（回滚锚点）
    vdir = os.path.join(OUT, "copy_verify_%s" % stamp())
    os.makedirs(vdir, exist_ok=True)
    vpath = os.path.join(vdir, "fusiontrader.db")
    if not os.path.exists(vpath):
        print("[verify-copy] 从纯净备份另复制验证副本 -> %s ..." % vpath)
        db_snapshot.replica(bpath, vpath)
    print("[verify-copy] 在验证副本上执行写入并验证（备份与生产库均不改动）...")
    vconn = sqlite3.connect(vpath, timeout=120)
    vconn.execute("BEGIN")
    apply_plan(vconn, plan)
    vconn.commit()
    vrows = snap_rows(vpath)
    vconn.close()
    vb = [r for r in vrows if r["name"] == "baostock"][0]
    vcand = [r for r in vrows if r["name"] in CANDIDATES]
    vuntouched = [r for r in vrows if r["name"] not in CANDIDATES
                  and r["name"] != "baostock"]
    assert len(vrows) == 16, "副本行数异常"
    assert vb["cover_start"] == BAOSTOCK["cover_start"], "副本 baostock cover_start 不符"
    assert vb["cover_end"] == BAOSTOCK["cover_end"], "副本 baostock cover_end 不符"
    assert vb["quality_status"] == "declared_unverified", "副本 baostock quality_status 被改！"
    for c in vcand:
        assert c["cover_start"] is None and c["cover_end"] is None, \
            "candidate %s 被强填 cover！" % c["name"]
        assert TAG in c["notes"], "candidate %s notes 未回写" % c["name"]
    # 9 行零改动（与快照比对）
    for t in vuntouched:
        o = [r for r in rows if r["name"] == t["name"]][0]
        assert t == o, "本应零改动的 %s 发生变化！" % t["name"]
    print("[verify-copy] 副本验证通过：baostock=%s~%s status=%s；candidate 6 行 cover 仍 NULL；"
          "9 行零改动" % (vb["cover_start"], vb["cover_end"], vb["quality_status"]))

    with open(os.path.join(OUT, "backup_manifest_de034.json"), "w",
              encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "source": PROD,
                   "backup_path": bpath, "backup_size": bsize, "backup_md5": bmd5,
                   "verify_copy_path": vpath,
                   "plan_rows": len(plan), "untouched_rows": len(untouched),
                   "note": "backup_path 为纯净回滚锚点（本脚本不写入）；"
                           "verify_copy_path 为已执行写入的验证副本，仅供比对",
                   "rollback": "cp %s %s 即可整体回滚" % (bpath, PROD)},
                  f, ensure_ascii=False, indent=1)
    print("[verify-copy] manifest -> backup_manifest_de034.json（备份=纯净回滚锚点）")


def do_write():
    os.makedirs(OUT, exist_ok=True)
    bman = os.path.join(OUT, "backup_manifest_de034.json")
    assert os.path.exists(bman), "缺少备份 manifest，先跑 backup"
    bpath = json.load(open(bman, encoding="utf-8"))["backup_path"]
    assert os.path.exists(bpath), "备份不存在：%s" % bpath

    before = snap_rows(PROD)
    plan, untouched = build_plan(before)
    assert plan, "写入计划为空（幂等跳过或已执行）"

    conn = sqlite3.connect(PROD, timeout=300)
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("BEGIN")
    applied = apply_plan(conn, plan)
    conn.commit()
    conn.close()

    # 落库后核验
    after = snap_rows(PROD)
    nrow = len(after)
    b = [r for r in after if r["name"] == BAOSTOCK["name"]][0]
    assert b["cover_start"] == BAOSTOCK["cover_start"], "生产库 baostock cover_start 不符"
    assert b["cover_end"] == BAOSTOCK["cover_end"], "生产库 baostock cover_end 不符"
    assert b["quality_status"] == "declared_unverified", "生产库 baostock quality_status 被升！"
    for c in [r for r in after if r["name"] in CANDIDATES]:
        assert c["cover_start"] is None and c["cover_end"] is None, \
            "生产库 candidate %s 被强填！" % c["name"]
    print("[write] applied=%d 生产库核验通过：baostock=%s~%s status=%s" %
          (applied, b["cover_start"], b["cover_end"], b["quality_status"]))

    # 逐行对照
    diff = []
    for ob, oa in zip(before, after):
        changed = []
        for k in ("cover_start", "cover_end", "quality_status", "notes"):
            if ob[k] != oa[k]:
                changed.append(k)
        diff.append({"name": oa["name"], "kind": oa["kind"],
                     "changed_fields": changed,
                     "before": ob, "after": oa})
    with open(os.path.join(OUT, "registry_rows_after_de034.json"), "w",
              encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "rows": after}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "registry_diff_de034.json"), "w",
              encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "total_rows": nrow,
                   "changed_rows": sum(1 for d in diff if d["changed_fields"]),
                   "untouched_rows": sum(1 for d in diff if not d["changed_fields"]),
                   "diff": diff}, f, ensure_ascii=False, indent=1)
    print("[write] 16 行对照：改动 %d 行 / 零改动 %d 行" %
          (sum(1 for d in diff if d["changed_fields"]),
           sum(1 for d in diff if not d["changed_fields"])))

    # after 指纹
    fp = table_fingerprint(PROD)
    with open(os.path.join(OUT, "fingerprint_after_de034.json"), "w",
              encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "db": PROD, "tables": fp}, f,
                  ensure_ascii=False, indent=1)
    print("[write] after 指纹 -> fingerprint_after_de034.json")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "snapshot"
    if cmd == "snapshot":
        do_snapshot()
    elif cmd == "backup":
        do_backup()
    elif cmd == "write":
        sys.exit(do_write())
    else:
        print("用法: python scripts/de034_registry_cover.py {snapshot|backup|write}")
        sys.exit(2)
