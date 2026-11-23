# -*- coding: utf-8 -*-
"""D 档: 明确非数据 - 列排除清单(路径/文件数/理由), 不解析、不充数。"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

T = Path(r"D:/new_tdx")
OUT = Path(r"D:/文档/WorkBuddy/FusionTrader/data/tdx_parsed")

GROUPS = [
    ("shs.tnf / szs.tnf / bjs.tnf", "*.tnf", "服务器 IP 列表(ASCII '101.42.2...')，网络配置非行情数据"),
    ("T0002/cloud_cfg/*", "T0002/cloud_cfg", "界面 XML/CFG 配置；SL-009 组 4 已判非历史数据文件"),
    ("T0002/cloud_dax/*", "T0002/cloud_dax", "界面公式/皮肤脚本(.sp)，非数据"),
    ("T0002/tmp/*", "T0002/tmp", "浏览器/网页缓存"),
    ("T0002/log/*", "T0002/log", "运行日志"),
    ("T0001/*", "T0001", "客户端用户数据/授权，非行情"),
    ("jspages/", "jspages", "网页资源(HTML/JS/CSS/图片)，非结构化数据"),
    ("chrome/", "chrome", "内嵌浏览器运行时(可执行/库)"),
    ("webs/", "webs", "网页资源；含 webs/gpmeta.dat(实为 HTML)"),
    ("*.dll / *.exe / *.pak", "BIN", "可执行与库文件"),
    ("图片/字体(*.bmp/*.ico/*.png/*.ttf)", "IMG", "界面资源"),
    ("T0002/funcs/*.sp", "T0002/funcs", "公式/功能脚本"),
]


def count(p: Path, mode: str):
    if mode == "BIN":
        pats = ("*.dll", "*.exe", "*.pak", "*.dax", "*.sys", "*.dat.bak")
        n = sum(1 for pat in pats for _ in p.rglob(pat))
        sz = sum(f.stat().st_size for pat in pats for f in p.rglob(pat))
        return n, sz
    if mode == "IMG":
        pats = ("*.bmp", "*.ico", "*.png", "*.jpg", "*.gif", "*.ttf", "*.cur")
        n = sum(1 for pat in pats for _ in p.rglob(pat))
        sz = sum(f.stat().st_size for pat in pats for f in p.rglob(pat))
        return n, sz
    q = T / mode
    if not q.exists():
        return 0, 0
    fs = [x for x in q.rglob("*") if x.is_file()]
    return len(fs), sum(x.stat().st_size for x in fs)


rows = []
for name, mode, why in GROUPS:
    n = sz = 0
    if mode == "*.tnf":
        for m in ("shs.tnf", "szs.tnf", "bjs.tnf"):
            p = T / "T0002" / "hq_cache" / m
            if p.exists():
                n += 1
                sz += p.stat().st_size
    else:
        n, sz = count(T, mode)
    rows.append({"group": name, "files": n, "bytes": sz, "reason": why})

manifest = {
    "family": "D",
    "admission": "n/a",
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "note": "D 档不计入解析成果，不得以文件数充数；若复核认为某族实为数据，须报 PM 裁定后并入 B/C 档",
    "groups": rows,
    "total_files_excluded": sum(r["files"] for r in rows),
}
(OUT / "D_excluded.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
for r in rows:
    print(f"{r['group']:42s} {r['files']:>7,d} {r['bytes']/1e6:>10,.1f}MB  {r['reason'][:40]}")
print("total excluded files:", manifest["total_files_excluded"])
