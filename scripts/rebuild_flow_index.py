# -*- coding: utf-8 -*-
import os, re, io
from datetime import datetime

ROOT = "虚拟团队/流转"
OUT = os.path.join(ROOT, "00-流转索引.md")

def classify(name):
    if name.startswith("_"):
        return "元数据"
    p = name.split("-")[0]
    p = re.sub(r"\d.*", "", p)
    return p if p else "其他"

def extract_id(name):
    m = re.search(r"((?:DS|SL|DA)-[A-Z]+-\d+|PM-\d+|SL-\d+|S\d+|P1-\d+|AD-\d+|GD-\d+)", name)
    return m.group(1) if m else "—"

def mdate(path):
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime("%m-%d")
    except Exception:
        return "—"

# 分组：根目录活跃 + 子目录
groups = [("根目录活跃文件", ROOT, False), ("_已结案", os.path.join(ROOT,"_已结案"), True),
          ("_存档", os.path.join(ROOT,"_存档"), True), ("_归档", os.path.join(ROOT,"_归档"), True),
          ("DS-DE-199", os.path.join(ROOT,"DS-DE-199"), True)]

TODAY = datetime.now().strftime("%Y-%m-%d")

lines = []
lines.append("# 流转索引 · 唯一可检索登记表（%s 重建）\n" % TODAY)
lines.append("> **用途**：`虚拟团队/流转/` 全部文件的可检索清单。本索引**只登记文件存在**，不判断任务状态——任务状态唯一源是 `00-任务闭环索引.md` 主表（受控六词）。\n")
lines.append("> **重建说明**：由脚本扫描文件名+mtime 自动生成（原表曾停留在 11-10 的 291 个）。**不读文件内容、不改任何被登记文件**。**禁止手工编辑本索引**（下次重跑会覆盖）——新增/删除/移动任何 `.md` 后，当次结案提交前重跑 `scripts/rebuild_flow_index.py`；用 `python scripts/doc_maintenance_check.py` 只读核对登记数是否过期。调度唯一源 `纲领/08-文档维护机制.md`。\n")
lines.append("> **结构**：根目录（活跃）+ `_已结案`/`_存档`/`_归档`/`DS-DE-199`（分层归档）。移动记录见 `_移动映射.md`。\n")

total = 0
for title, folder, is_sub in groups:
    files = []
    if os.path.isdir(folder):
        if is_sub:
            for f in os.listdir(folder):
                fp = os.path.join(folder, f)
                if os.path.isfile(fp) and f.endswith(".md"):
                    files.append((f, fp))
        else:
            for f in os.listdir(folder):
                fp = os.path.join(folder, f)
                if os.path.isfile(fp) and f.endswith(".md") and f != "00-流转索引.md":
                    files.append((f, fp))
    files.sort()
    total += len(files)
    lines.append("\n## %s（%d 个）\n" % (title, len(files)))
    lines.append("| # | 文件名 | 编号 | 类型 | 日期 |\n|---|---|---|---|---|\n")
    for i, (f, fp) in enumerate(files, 1):
        lines.append("| %d | `%s` | %s | %s | %s |\n" % (i, f, extract_id(f), classify(f), mdate(fp)))

lines.append("\n---\n\n**重建日期**：%s ｜ **登记总数**：%d（根目录活跃 + 归档分层）\n" % (TODAY, total))

io.open(OUT, "w", encoding="utf-8").write("".join(lines))
print("重建完成：%d 个文件 -> %s" % (total, OUT))
