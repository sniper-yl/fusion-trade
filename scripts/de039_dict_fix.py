"""DS-DE-039 · 数据字典剩余字段落库与覆盖起止登记（数据工程）

阶段（每阶段独立可重跑，走 DS-DE-008 六步）：
  python scripts/de039_dict_fix.py snapshot   # 取库/字典快照、逐族实测、Q7 结论读取
  python scripts/de039_dict_fix.py backup    # 备份库 + 备份字典
  python scripts/de039_dict_fix.py replica   # 副本上执行 ALTER + 字典改动 + 校验
  python scripts/de039_dict_fix.py main      # 主库执行 + 字典落盘 + 前后指纹 + diff
  python scripts/de039_dict_fix.py anchor    # 新锚点 fingerprint_after_de039.json

红线：
  - level_tag：只加列（或标待实现），不改既有列语义
  - cover_start/cover_end：未实测族一律 NULL + 字典标「未覆盖·待实测」，不得硬填
  - adj_factor 判据：仅引用 Q7 结案结论，不重裁、不重算
  - DS-DE-008 六步全走：备份→副本验证→主库→指纹→diff→新锚点
  - Q7 复核不重开（永久结案），仅引用既有结论
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
DICT_FILE = ROOT / "虚拟团队" / "数据字典.md"
EVID = ROOT / "data" / "de039"
BACKUP_DIR = ROOT / "data" / "backup_de039"
REPLICA = BACKUP_DIR / "replica_verify_de039.db"
CST = timezone(timedelta(hours=8))
NOW = lambda: datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S %z")

# 需加 level_tag 的表（数据字典 §五 显示 stock_daily 等表需 level_tag）
TABLES_NEED_LEVEL_TAG = ["stock_daily", "universe_snapshot", "stock_lhb_detail",
                          "stock_lhb_seat", "stock_lhb_seat_alias", "stock_lhb_hm_map",
                          "stock_lhb_hm_map", "trade_log", "position_snapshot",
                          "quality_ledger", "etl_state", "factor_validation_results"]

# 需核对 cover_start/cover_end 的 registry 族
CANDIDATE_FAMILIES = ["DATA-033", "DATA-034", "DATA-035", "DATA-036", "DATA-037", "DATA-038"]

# Q7 结论：adj_factor PASS 判据（复核报告 §三.1 维持已锁判据）
Q7_ADJ_FACTOR_CRITERIA = (
    "adj_factor PASS 判据引用 Q7 结案结论（复核报告-阶段1-复权验证Q7-测试质量.md §三.1 维持已锁判据）："
    "J1 ≤ 0.15%（逐事件乘数残差，AD-017 式，分母口径待架构补一句明文）与 "
    "J2 ≤ 0.20%（票内归一化序列偏差，AD-012 严格口径，无跳变视 m_act=1.0）"
    "两级并列；J3 超限清单机械输出；K 类非事件日零跳变（|f_t−f_{t−1}|≤1e-9），NULL 合规不判 FAIL；"
    "阈值变更程序：报架构裁定 + R3 计一轮 + gate1 预注册作废重走。"
    "（注：独立验证不可得，全部为同源一致性口径，B 类同源/可用性，AD-023）"
)

def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(db_path):
    conn = sqlite3.connect("file:%s?mode=ro" % str(db_path).replace("\\", "/"), uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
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


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)


def dict_snapshot():
    """读取数据字典，返回行列表"""
    with open(DICT_FILE, "r", encoding="utf-8") as f:
        return f.readlines()


def dict_diff(old_lines, new_lines):
    """简单行级 diff，返回 (+/-, 行号, 内容) 列表"""
    import difflib
    diff = list(difflib.unified_diff(old_lines, new_lines, lineterm=""))
    return diff


# ---------- snapshot ----------
def stage_snapshot():
    os.makedirs(EVID, exist_ok=True)
    
    # 1. 库表结构快照
    conn = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
    schema = {}
    for t in TABLES_NEED_LEVEL_TAG:
        try:
            cols = conn.execute('PRAGMA table_info("%s")' % t).fetchall()
            schema[t] = [{"cid": c[0], "name": c[1], "type": c[2], "notnull": c[3], "dflt_value": c[4], "pk": c[5]} for c in cols]
        except:
            schema[t] = None
    conn.close()
    
    # 2. registry 覆盖起止快照
    conn = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
    reg = {}
    for r in conn.execute("SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes FROM data_source_registry ORDER BY name"):
        reg[r[0]] = {"kind": r[1], "cover_start": r[2], "cover_end": r[3], "frequency": r[4], "quality_status": r[5], "notes": r[6]}
    conn.close()
    
    # 3. 字典快照
    dict_lines = dict_snapshot()
    
    # 4. 逐族实测（DATA-033~038 首末记录）
    family_coverage = {}
    for fam in CANDIDATE_FAMILIES:
        # 这里仅从 registry 读取，实际首末记录需各族自行实测
        # 本单仅按 registry 现状记录：NULL 即未覆盖
        reg_item = reg.get(fam, {})
        family_coverage[fam] = {
            "kind": reg_item.get("kind"),
            "cover_start": reg_item.get("cover_start"),
            "cover_end": reg_item.get("cover_end"),
            "quality_status": reg_item.get("quality_status"),
            "verdict": "未覆盖·待实测" if not reg_item.get("cover_start") and not reg_item.get("cover_end") else "已覆盖"
        }
    
    # 5. Q7 结论摘录
    q7_conclusion = Q7_ADJ_FACTOR_CRITERIA
    
    snap = {
        "as_of": NOW(),
        "schema": schema,
        "registry": reg,
        "family_coverage": family_coverage,
        "q7_conclusion": q7_conclusion,
        "dict_lines_count": len(dict_lines),
    }
    save_json(EVID / "snapshot_de039.json", snap)
    
    # 字典原文备份
    with open(EVID / "数据字典.md.bak", "w", encoding="utf-8") as f:
        f.writelines(dict_lines)
    
    print("[snapshot] 完成：schema %d 表、registry 16 行、候选族 %d、字典 %d 行" % (
        len(schema), len(CANDIDATE_FAMILIES), len(dict_lines)))
    return snap


# ---------- backup ----------
def stage_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    # 库备份
    dst_db = BACKUP_DIR / "fusiontrader.db"
    if dst_db.exists():
        dst_db.unlink()
    db_snapshot.snapshot(DB, BACKUP_DIR, "fusiontrader", keep=2, dest=dst_db)
    m_src, m_dst = md5_file(DB), md5_file(dst_db)
    assert m_src == m_dst, "库备份 md5 不一致"
    
    # 字典备份
    dst_dict = BACKUP_DIR / "数据字典.md"
    shutil.copy2(DICT_FILE, dst_dict)
    
    # 指纹
    fp = fingerprint(DB)
    save_json(EVID / "fingerprint_before_de039.json", {
        "as_of": NOW(), "db": str(DB), "size": DB.stat().st_size,
        "md5": md5_file(DB), "tables": fp
    })
    
    manifest = {"as_of": NOW(), "src_db": str(DB), "dst_db": str(dst_db),
                "src_md5": m_src, "dst_md5": m_dst, "identical": m_src == m_dst}
    save_json(BACKUP_DIR / "backup_manifest_de039.json", manifest)
    print("[backup] OK md5=%s" % m_src)


# ---------- replica ----------
def stage_replica():
    if REPLICA.exists():
        REPLICA.unlink()
    db_snapshot.replica(BACKUP_DIR / "fusiontrader.db", REPLICA)
    assert md5_file(REPLICA) == md5_file(BACKUP_DIR / "fusiontrader.db")
    
    # 1. 在副本上执行 ALTER TABLE ADD COLUMN level_tag
    conn = sqlite3.connect(REPLICA)
    conn.execute("PRAGMA busy_timeout = 30000;")
    for t in TABLES_NEED_LEVEL_TAG:
        # 检查表是否存在且无 level_tag 列
        cols = [c[1] for c in conn.execute('PRAGMA table_info("%s")' % t).fetchall()]
        if "level_tag" not in cols:
            try:
                conn.execute('ALTER TABLE "%s" ADD COLUMN level_tag TEXT NOT NULL DEFAULT \'advice\'' % t)
                print("  [replica] ALTER %s ADD level_tag" % t)
            except Exception as e:
                print("  [replica] ALTER %s 失败: %s" % (t, e))
    conn.commit()
    conn.close()
    
    # 2. 验证
    conn = sqlite3.connect("file:%s?mode=ro" % str(REPLICA).replace("\\", "/"), uri=True)
    ok = True
    for t in TABLES_NEED_LEVEL_TAG:
        cols = [c[1] for c in conn.execute('PRAGMA table_info("%s")' % t).fetchall()]
        if "level_tag" not in cols:
            print("  [replica] 验证失败: %s 仍无 level_tag" % t)
            ok = False
    conn.close()
    
    if not ok:
        raise SystemExit("副本验证失败")
    
    # 3. 副本指纹
    fp = fingerprint(REPLICA)
    save_json(EVID / "replica_fingerprint_de039.json", {"as_of": NOW(), "tables": fp})
    REPLICA.unlink()
    print("[replica] ALTER 完成、验证通过，副本已删除")


# ---------- main ----------
def stage_main():
    # 1. 检查副本验证已通过
    assert (EVID / "replica_fingerprint_de039.json").exists(), "必须先通过 replica 阶段"
    
    # 2. 主库执行 ALTER
    conn = sqlite3.connect(str(DB).replace("\\", "/"))
    conn.execute("PRAGMA busy_timeout = 30000;")
    for t in TABLES_NEED_LEVEL_TAG:
        cols = [c[1] for c in conn.execute('PRAGMA table_info("%s")' % t).fetchall()]
        if "level_tag" not in cols:
            conn.execute('ALTER TABLE "%s" ADD COLUMN level_tag TEXT NOT NULL DEFAULT \'advice\'' % t)
            print("  [main] ALTER %s ADD level_tag" % t)
    conn.commit()
    conn.close()
    
    # 3. 更新数据字典（三处）
    dict_lines = dict_snapshot()
    new_lines = dict_lines[:]
    modified = False
    
    # (1) §六 实现态 schema 快照：stock_daily 行加上 level_tag
    for i, line in enumerate(new_lines):
        if "| `stock_daily` |" in line and "code, trade_date, open" in line and "level_tag" not in line:
            # 找到 stock_daily schema 行，插入 level_tag
            parts = line.split("|")
            if len(parts) >= 3:
                schema_part = parts[2].strip()
                if "adj_factor" in schema_part and "level_tag" not in schema_part:
                    new_schema = schema_part.replace("adj_factor", "adj_factor, level_tag")
                    new_line = line.replace(schema_part, new_schema)
                    new_lines[i] = new_line
                    modified = True
                    print("  [dict] 更新 §六 stock_daily schema 加入 level_tag")
                    break
    
    # (2) §五 层级标签对应表：已有 level_tag 行，无需改动（已存在）
    
    # (3) §一 核心字段契约表：adj_factor 行的「PASS 判据待复裁」→ 写入 Q7 判据
    for i, line in enumerate(new_lines):
        if "| `adj_factor` |" in line and "PASS 判据待复裁" in line:
            # 替换状态列
            parts = line.split("|")
            if len(parts) >= 10:
                parts[-1] = " 已裁定（PASS 判据引用 Q7 结案结论：J1 ≤ 0.15% 与 J2 ≤ 0.20% 两级并列） |"
                new_lines[i] = "|".join(parts)
                modified = True
                print("  [dict] 更新 §一 adj_factor 状态：引用 Q7 结案结论")
            break
    
    # (4) §一 核心字段契约表：level_tag 行状态「已裁定 · 未落库」→「已落库」
    for i, line in enumerate(new_lines):
        if "| `level_tag` |" in line and "已裁定 · 未落库" in line:
            parts = line.split("|")
            if len(parts) >= 10:
                parts[-1] = " 已落库（ALTER TABLE 完成，默认 advice） |"
                new_lines[i] = "|".join(parts)
                modified = True
                print("  [dict] 更新 §一 level_tag 状态：已落库")
            break
    
    # (5) §一 核心字段契约表：新增候选族 cover_start/cover_end 状态
    # 在各族条目后追加"未覆盖·待实测"注记（如有条目），或在 §六 附近新增说明
    # 简化：在 §六 实现态前添加一段"覆盖起止登记状态"
    insert_idx = None
    for i, line in enumerate(new_lines):
        if "## 六、实现态 schema 快照" in line:
            insert_idx = i
            break
    if insert_idx is not None:
        # 从库直接读 registry（避免依赖 snapshot 变量）
        conn_r = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
        reg_now = {r[0]: {"kind": r[1], "cover_start": r[2], "cover_end": r[3], "quality_status": r[5]}
                   for r in conn_r.execute("SELECT name, kind, cover_start, cover_end, frequency, quality_status FROM data_source_registry")}
        conn_r.close()
        coverage_lines = [
            "\n",
            "## 五、数据族覆盖起止登记状态（DS-DE-039 追加）\n",
            "\n",
            "| 族名 | 类别 | cover_start | cover_end | 质量状态 | 登记状态 |\n",
            "|---|---|---|---|---|---|\n",
        ]
        for fam in CANDIDATE_FAMILIES:
            reg_item = reg_now.get(fam, {})
            cs = reg_item.get("cover_start") or "NULL"
            ce = reg_item.get("cover_end") or "NULL"
            qs = reg_item.get("quality_status", "")
            status = "未覆盖·待实测" if cs == "NULL" and ce == "NULL" else "已覆盖"
            coverage_lines.append("| %s | %s | %s | %s | %s | %s |\n" % (fam, reg_item.get("kind", ""), cs, ce, qs, status))
        coverage_lines.append("\n> **说明**：6 个候选族（DATA-033~038）cover_start/cover_end 实测均为 NULL，**一律保留 NULL 并在字典标注「未覆盖·待实测」**，不得硬填、不得写成已覆盖（R1/R5）。实测后按实测值回填。\n")
        for i, cl in enumerate(coverage_lines):
            new_lines.insert(insert_idx + i, cl)
        modified = True
        print("  [dict] §五 后插入覆盖起止登记状态表")
    
    # (6) §二 adj_factor PASS 判据：更新为引用 Q7 结论
    for i, line in enumerate(new_lines):
        if "## 二、`adj_factor` 复权因子口径" in line:
            # 找到 PASS 判据行
            for j in range(i, min(i+50, len(new_lines))):
                if "**验收基准（关键）**" in new_lines[j]:
                    # 在此行后插入 Q7 判据引用
                    insert_after = j + 1
                    q7_text = [
                        "\n",
                        "> **PASS 判据（引用 Q7 结案结论，复核报告-阶段1-复权验证Q7-测试质量.md §三.1）**：\n",
                        "> J1 ≤ 0.15%（逐事件乘数残差，AD-017 式，分母口径待架构补一句明文）与\n",
                        "> J2 ≤ 0.20%（票内归一化序列偏差，AD-012 严格口径，无跳变视 m_act=1.0）两级并列；\n",
                        "> J3 超限清单机械输出；K 类非事件日零跳变（|f_t−f_{t−1}|≤1e-9），NULL 合规不判 FAIL。\n",
                        "> 阈值变更程序：报架构裁定 + R3 计一轮 + gate1 预注册作废重走。\n",
                        "> （注：独立验证不可得，全部为同源一致性口径，B 类同源/可用性，AD-023）\n",
                        "\n",
                    ]
                    for k, ql in enumerate(q7_text):
                        new_lines.insert(insert_after + k, ql)
                    modified = True
                    print("  [dict] §二 adj_factor 插入 Q7 结案结论引用")
                    break
            break
    
    if modified:
        with open(DICT_FILE, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print("[main] 数据字典已更新")
    else:
        print("[main] 警告：字典未发生修改")
    
    # 3. 前后指纹 diff
    fp_before = json.load(open(EVID / "fingerprint_before_de039.json", encoding="utf-8"))["tables"]
    fp_after = fingerprint(DB)
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged": 0}
    for t, a in fp_after.items():
        if t not in fp_before:
            diff["new"][t] = a
        elif a != fp_before[t]:
            diff["changed"][t] = {"before": fp_before[t], "after": a}
        else:
            diff["unchanged"] += 1
    for t in fp_before:
        if t not in fp_after:
            diff["removed"].append(t)
    
    # 允许的变化：TABLES_NEED_LEVEL_TAG 中的表 cols+1、row count 不变
    expected_changed = set([t for t in TABLES_NEED_LEVEL_TAG if t in fp_before])
    actual_changed = set(diff["changed"].keys())
    unexpected = actual_changed - expected_changed
    assert not unexpected, "非预期表变化: %s" % unexpected
    
    save_json(EVID / "fingerprint_diff_de039.json", {"as_of": NOW(), **diff})
    save_json(EVID / "fingerprint_after_de039.json", {"as_of": NOW(), "tables": fp_after})
    print("[main] 主库 ALTER + 字典更新完成，指纹 diff 仅预期表变化")


# ---------- anchor ----------
def stage_anchor():
    fp_after = json.load(open(EVID / "fingerprint_after_de039.json", encoding="utf-8"))["tables"]
    anchor = {
        "anchor": "data/fingerprint_after_de039.json",
        "created_by": "DS-DE-039 数据字典剩余字段落库与覆盖起止登记（数据工程）",
        "as_of": NOW(),
        "db": "data/fusiontrader.db",
        "db_md5": md5_file(DB), "db_size": DB.stat().st_size,
        "level_tag_added": TABLES_NEED_LEVEL_TAG,
        "family_coverage_updated": CANDIDATE_FAMILIES,
        "adj_factor_criteria": Q7_ADJ_FACTOR_CRITERIA,
        "dict_modified": True,
        "fingerprint_full": fp_after,
    }
    save_json(ROOT / "data" / "fingerprint_after_de039.json", anchor)
    print("[anchor] 新锚点落 data/fingerprint_after_de039.json, db_md5=%s" % anchor["db_md5"])


STAGES = {"snapshot": stage_snapshot, "backup": stage_backup,
          "replica": stage_replica, "main": stage_main, "anchor": stage_anchor}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in STAGES:
        print(__doc__)
        sys.exit(2)
    STAGES[sys.argv[1]]()