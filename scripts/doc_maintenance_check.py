#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文档维护自检（只读，绝不修改任何文件）。

对齐唯一源：虚拟团队/纲领/08-文档维护机制.md。

检查四类维护动作是否“还活着”：
  1. 流转索引是否过期（登记数 vs 实际文件数）——机械可判，最可靠
  2. 归档积压（已结案但仍留在根目录的量级）——粗筛，只给规模不自动搬
  3. 台账新鲜度（末回合距今几天）
  4. 备份与 git 同步新鲜度（最近备份时间、本地工作区是否干净、是否落后远端）

设计原则（与纲领一致）：
  - 只读：本脚本不写、不移动、不删除任何文件，也不改数据库。
  - 不替人判断：归档只给规模和入口，搬不搬由人按 _归档/README 三条件裁定。
  - 诚实标注不可靠项：文件 mtime 曾被批量注记重写（PM-225），故归档不用 mtime 当硬判据。

用法：
    python scripts/doc_maintenance_check.py            # 人话报告
    python scripts/doc_maintenance_check.py --with-remote  # 追加 ssh 核对 Ubuntu HEAD（需连通）
"""
import argparse
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOW = ROOT / "虚拟团队" / "流转"
INDEX = FLOW / "00-流转索引.md"
LEDGER = ROOT / "虚拟团队" / "05-台账.md"
CLOSED_INDEX = FLOW / "00-任务闭环索引.md"
DATA = ROOT / "data"

TODAY = date.today()
LEDGER_FRESH_DAYS = 3      # 台账：建议 3 天内有回合
BACKUP_FRESH_DAYS = 7      # 备份：建议 7 天内有过备份动作
REMOTE_HOST = "super@172.18.56.80"
REMOTE_DIR = "/home/super/workbuddy/fusion-trade"

OK, WARN, INFO, FAIL = "OK", "WARN", "INFO", "FAIL"
ICON = {OK: "✅", WARN: "⚠️ ", INFO: "ℹ️ ", FAIL: "❌"}


def _git(args):
    try:
        r = subprocess.run(["git", "-C", str(ROOT)] + args,
                           capture_output=True, text=True, timeout=20)
        return (r.stdout or "").strip(), r.returncode
    except Exception as e:  # noqa: BLE001 - 自检脚本，异常也要给人话
        return "git 调用失败：%s" % e, 1


def _md_count(folder):
    if not folder.is_dir():
        return 0
    return sum(1 for f in folder.iterdir() if f.is_file() and f.suffix == ".md")


def check_index():
    """流转索引登记数 vs 实际 md 数。逐分组核对，机械可判。"""
    groups = [
        ("根目录活跃文件", FLOW, False),   # 索引标题即此名，须逐字匹配
        ("_已结案", FLOW / "_已结案", True),
        ("_存档", FLOW / "_存档", True),
        ("_归档", FLOW / "_归档", True),
        ("DS-DE-199", FLOW / "DS-DE-199", True),
    ]
    if not INDEX.is_file():
        return FAIL, "流转索引文件不存在：%s" % INDEX, "跑 python scripts/rebuild_flow_index.py 重建"
    text = INDEX.read_text(encoding="utf-8", errors="replace")
    diffs = []
    for title, folder, _ in groups:
        m = re.search(r"##\s+%s（(\d+)\s*个）" % re.escape(title), text)
        registered = int(m.group(1)) if m else None
        actual = _md_count(folder)
        if title == "根目录活跃文件":
            actual = max(0, actual - 1)  # 减去 00-流转索引.md 自身
        if registered is None:
            diffs.append("%s：索引未登记该分组" % title)
        elif registered != actual:
            diffs.append("%s：登记 %d / 实际 %d（差 %+d）" %
                         (title, registered, actual, actual - registered))
    if diffs:
        return WARN, "索引跟不上实际文件——" + "；".join(diffs), \
            "跑 python scripts/rebuild_flow_index.py 重跑（只扫文件名+mtime，不动内容）"
    return OK, "五组登记数与实际文件数一致（根目录 + 4 个归档分层）", ""


def check_archive():
    """归档积压量级：主表结案行数 vs 根目录活跃文件数。粗筛，不自动搬。"""
    root_active = max(0, _md_count(FLOW) - 1)
    closed = 0
    if CLOSED_INDEX.is_file():
        text = CLOSED_INDEX.read_text(encoding="utf-8", errors="replace")
        # 主表行形如 | **392** | **DS-DE-151** | ✅ ... 结案 ... | ... |
        for line in text.splitlines():
            if not line.startswith("|"):
                continue
            if re.search(r"结案|已闭环|PASS|复核放行", line):
                closed += 1
    if root_active <= 40 and closed <= root_active:
        return OK, "根目录活跃 %d 份、主表结案 %d 条，归档压力不明显" % (root_active, closed), ""
    action = ("按 虚拟团队/流转/_归档/README_归档规则.md 三条件（已结案+满30天+零在途引用）分批人工搬入；"
              "搬后登记 _移动映射.md 并重跑流转索引。mtime 曾被批量重写，不作硬判据。")
    return WARN, \
        "根目录活跃 %d 份，主表结案/闭环记录 %d 条——大量已结案文件可能仍留在根目录" % (
            root_active, closed), \
        action


def _tail_text(path, n=120):
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        return "".join(lines[-n:])
    except Exception:  # noqa: BLE001
        return ""


def check_ledger():
    if not LEDGER.is_file():
        return FAIL, "台账不存在：%s" % LEDGER, "恢复台账或从 git 取回"
    tail = _tail_text(LEDGER, 120)
    dates = re.findall(r"20\d{2}-\d{2}-\d{2}", tail)
    if not dates:
        return WARN, "台账末尾 120 行未见日期，无法判断新鲜度", "人工看一眼台账末尾是否写到最近回合"
    last = dates[-1]
    try:
        d = datetime.strptime(last, "%Y-%m-%d").date()
    except ValueError:
        return WARN, "台账末尾日期格式异常：%s" % last, ""
    age = (TODAY - d).days
    if age < 0:
        return WARN, "台账末尾日期 %s 在未来（可能时区/笔误）" % last, ""
    if age <= LEDGER_FRESH_DAYS:
        return OK, "台账末回合 %s（%d 天前），新鲜" % (last, age), ""
    return WARN, "台账末回合 %s（%d 天前），有 %d 天没记新回合" % (last, age, age), \
        "各角色回合末往 05-台账.md 追加一行；PM 每回合同步摘指针"


def check_backup_and_git(with_remote):
    notes = []
    status = OK
    # 备份新鲜度：只扫 data/ 顶层 backup*，不递归（data/ 约 128G）
    latest = None
    latest_name = ""
    if DATA.is_dir():
        for ent in DATA.iterdir():
            if "backup" in ent.name.lower():
                try:
                    mt = datetime.fromtimestamp(ent.stat().st_mtime).date()
                    if latest is None or mt > latest:
                        latest, latest_name = mt, ent.name
                except OSError:
                    pass
    if latest is None:
        notes.append("data/ 下未见 backup* 痕迹")
        status = WARN
    else:
        age = (TODAY - latest).days
        if age <= BACKUP_FRESH_DAYS:
            notes.append("最近备份痕迹 %s（%s，%d 天前）" % (latest, latest_name, age))
        else:
            notes.append("最近备份痕迹 %s（%s，%d 天前）" % (latest, latest_name, age))
            status = WARN
    # git 本地状态
    head, rc = _git(["rev-parse", "--short", "HEAD"])
    if rc == 0:
        notes.append("本地 HEAD %s" % head)
    port, rc = _git(["status", "--porcelain"])
    if rc == 0:
        if port.strip():
            notes.append("本地工作区有 %d 处未提交改动" % len(port.splitlines()))
            if status == OK:
                status = WARN
        else:
            notes.append("本地工作区干净")
    sb, rc = _git(["status", "-sb"])
    if rc == 0 and ("ahead" in sb or "behind" in sb):
        notes.append("与 Gitee 有差异：%s" % sb.splitlines()[0])
        if status == OK:
            status = WARN
    # 可选：ssh 核对 Ubuntu
    if with_remote:
        try:
            r = subprocess.run(
                ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", REMOTE_HOST,
                 "cd %s && git rev-parse --short HEAD && git status --porcelain | head -3" % REMOTE_DIR],
                capture_output=True, text=True, timeout=20)
            out = (r.stdout or "").strip()
            if r.returncode == 0 and out:
                notes.append("Ubuntu HEAD/状态：%s" % out.replace("\n", " / "))
            else:
                notes.append("Ubuntu 核对失败（ssh 不通或目录异常）：%s" %
                             (r.stderr or "").strip()[:80])
                if status == OK:
                    status = INFO
        except Exception as e:  # noqa: BLE001
            notes.append("Ubuntu 核对异常：%s" % e)
    action = ""
    if status != OK:
        action = "写库前/里程碑后做一致性快照（sqlite backup API，勿复制 3.8G 整库到仓库）；" \
                 "结案按 05-公共条款 §二 pull→add→commit→push；三处 HEAD 用 ssh 抽查"
    return status, "；".join(notes), action


def main():
    ap = argparse.ArgumentParser(description="文档维护自检（只读）")
    ap.add_argument("--with-remote", action="store_true", help="追加 ssh 核对 Ubuntu HEAD")
    args = ap.parse_args()

    results = [
        ("1. 流转索引（文件清单）", check_index()),
        ("2. 归档积压", check_archive()),
        ("3. 台账新鲜度", check_ledger()),
        ("4. 备份与 git 同步", check_backup_and_git(args.with_remote)),
    ]

    print("=" * 62)
    print(" FusionTrader · 文档维护自检（只读，不改动任何文件）")
    print(" 时间：%s ｜ 仓库：%s" % (datetime.now().strftime("%Y-%m-%d %H:%M"), ROOT))
    print("=" * 62)
    for title, (st, msg, action) in results:
        print("\n【%s】%s" % (title, ICON[st] + " " + st))
        print("  结论：%s" % msg)
        if action:
            print("  动作：%s" % action)
    n_need = sum(1 for _, (st, _, _) in results if st in (WARN, FAIL))
    print("\n" + "-" * 62)
    print("总计：%d 项需处理 / %d 项正常" % (n_need, 4 - n_need))
    print("唯一源：虚拟团队/纲领/08-文档维护机制.md ｜ 判据细节见各处指针，本脚本只提醒不做判断")
    return 0


if __name__ == "__main__":
    sys.exit(main())
