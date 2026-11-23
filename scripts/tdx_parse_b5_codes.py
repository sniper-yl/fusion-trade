# -*- coding: utf-8 -*-
"""
DS-DE-010 - B5 代码表 / 导出 / 其他文本族

逐文件给「是数据还是配置」判定 + 理由；是数据的全量解出，是配置的移入 D 档。
判定只基于实测头部与内容形态，不按文件名猜（R1）。

候选：
  T0002/hq_cache/neeqcode.txt    三板/北交所代码表?
  T0002/hq_cache/specgpext.txt   特殊股票扩展?
  T0002/hq_cache/ggqqcode.txt    港股? 代码表?
  T0002/hq_cache/profile.dat     半结构化 profile
  T0002/hq_cache/relation.dat    二进制关系表
  T0002/export/*.txt|*.xls       用户导出
  T0002/hq_cache/*.cfg           配置 vs 数据的边界判定
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

T = Path(r"D:\new_tdx")
HQ = T / "T0002" / "hq_cache"
EXP = T / "T0002" / "export"
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B5_codes")


def md5_of(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def head_sniff(p, n=96):
    raw = p.read_bytes()[:n]
    out = {"bytes": p.stat().st_size, "md5": md5_of(p), "head_hex": raw[:32].hex()}
    try:
        out["head_ascii"] = raw.decode("ascii")
    except Exception:
        out["head_ascii"] = None
    try:
        out["head_gbk"] = raw.decode("gbk", "ignore")
    except Exception:
        out["head_gbk"] = None
    # 是否全文本
    full = p.read_bytes()
    out["is_mostly_text"] = sum(1 for b in full if b in (9, 10, 13) or 32 <= b < 127 or b >= 0x80) / max(1, len(full)) > 0.95
    return out


def read_lines(p):
    raw = p.read_bytes()
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            return raw.decode(enc).replace("\r\r\n", "\n").replace("\r", "\n").split("\n"), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("gbk", "ignore").replace("\r\r\n", "\n").replace("\r", "\n").split("\n"), "gbk-ign"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report, tabs, verdicts = {}, {}, []

    def verdict(path, kind, reason, extra=None):
        v = {"path": str(path), "verdict": kind, "reason": reason}
        if extra:
            v.update(extra)
        verdicts.append(v)
        return v

    # --- 文本代码表 ------------------------------------------------
    for name in ("neeqcode.txt", "specgpext.txt", "ggqqcode.txt"):
        p = HQ / name
        if not p.exists():
            verdict(name, "missing", "文件不存在")
            continue
        info = head_sniff(p)
        lines, enc = read_lines(p)
        lines = [ln for ln in lines if ln.strip()]
        info.update({"encoding": enc, "lines": len(lines), "sample": lines[:5]})
        ncol = pd.Series([ln.count(",") + 1 for ln in lines]).value_counts().head(3).to_dict()
        info["comma_field_dist"] = {int(k): int(v) for k, v in ncol.items()}
        # 拆表
        ncol_top = int(pd.Series([ln.count(",") + 1 for ln in lines]).mode()[0]) if lines else 0
        rows = [ln.split(",") for ln in lines if len(ln.split(",")) == ncol_top]
        df = pd.DataFrame(rows, columns=[f"c{i+1}" for i in range(ncol_top)])
        df.to_csv(OUT / f"{p.stem}.csv", index=False, encoding="utf-8-sig", header=False)
        tabs[p.stem] = df
        verdict(p, "data", f"多行文本、逗号分隔稳定 {ncol_top} 列、可全量拆表",
                {"lines": len(lines), "encoding": enc})
        report[name] = info

    # --- profile.dat / relation.dat --------------------------------
    for name in ("profile.dat", "relation.dat"):
        p = HQ / name
        if not p.exists():
            verdict(name, "missing", "文件不存在")
            continue
        info = head_sniff(p)
        report[name] = info
        # profile.dat: 观察到以 00000001\\0 + GBK 中文开头 → 半结构化记录
        # relation.dat: 前 4B 为 f1030200 类小整数序列
        # 无公开格式 → 先记录形态，能对齐再解
        verdict(p, "pending-probe", "结构未确证，先记录头部形态，待定次数 1/2（闸 3）",
                {"head_hex": info["head_hex"], "head_gbk_repr": repr(info.get("head_gbk"))})

    # --- export ----------------------------------------------------
    if EXP.is_dir():
        for p in sorted(EXP.iterdir()):
            if not p.is_file():
                continue
            info = head_sniff(p, 64)
            if info["bytes"] == 0:
                verdict(p, "empty-file", "0 字节空文件（非解析失败，非配置；列空壳登记）",
                        {"bytes": 0})
                report[f"export/{p.name}"] = info
                continue
            raw_head = p.read_bytes()[:512]
            sep = "\t" if raw_head.count(b"\t") > raw_head.count(b",") else ","
            if p.suffix.lower() in (".txt", ".xls") and b"\x00" not in raw_head[:256]:
                # 实测：export/*.xls 并非 BIFF/OOXML，而是 GBK 纯文本 TSV → 按文本解
                lines, enc = read_lines(p)
                lines = [ln for ln in lines if ln.strip()]
                info.update({"encoding": enc, "lines": len(lines), "sample": lines[:3],
                             "real_format": "text" + ("(tsv)" if sep == "\t" else "(csv)")})
                ncol = int(pd.Series([ln.count(sep) + 1 for ln in lines]).mode()[0]) if lines else 0
                rows = [ln.split(sep) for ln in lines if len(ln.split(sep)) == ncol]
                if rows and ncol > 0:
                    df = pd.DataFrame(rows, columns=[f"c{i+1}" for i in range(ncol)])
                    df.to_csv(OUT / f"export_{p.stem}.csv", index=False,
                              encoding="utf-8-sig")
                    tabs[f"export_{p.stem}"] = df
                    verdict(p, "data",
                            f"扩展名为 {p.suffix} 但实测为 {info['real_format']}，{ncol} 列，"
                            f"全量拆表（首行为表头，未当作列名，避免臆断列义）",
                            {"lines": len(lines), "encoding": enc})
                else:
                    verdict(p, "empty", f"文本但无稳定列（众数列={ncol}）", {"lines": len(lines)})
            elif p.suffix.lower() == ".xls":
                # 老式 xls：多数其实是 HTML 表格伪装
                raw = p.read_bytes()[:512]
                if raw.lstrip().startswith(b"<") or b"<table" in raw.lower():
                    try:
                        dfs = pd.read_html(p.read_text(encoding="gbk", errors="ignore"))
                        if dfs:
                            df = dfs[0]
                            df.to_csv(OUT / f"export_{p.stem}.csv", index=False, encoding="utf-8-sig")
                            tabs[f"export_{p.stem}"] = df
                            verdict(p, "data", "HTML 伪装 .xls，read_html 解出", {"rows": len(df)})
                        else:
                            verdict(p, "empty", "HTML 但无 table")
                    except Exception as e:
                        verdict(p, "failed", f"read_html 失败: {type(e).__name__}: {e}")
                else:
                    try:
                        df = pd.read_excel(p)
                        df.to_csv(OUT / f"export_{p.stem}.csv", index=False, encoding="utf-8-sig")
                        tabs[f"export_{p.stem}"] = df
                        verdict(p, "data", "真实 xls，read_excel 解出", {"rows": len(df)})
                    except Exception as e:
                        verdict(p, "failed", f"read_excel 失败: {type(e).__name__}: {e}")
            else:
                verdict(p, "pending-probe", "其它导出格式，未处理", {"ext": p.suffix})
            report[f"export/{p.name}"] = info

    # --- hq_cache cfg 判定 ------------------------------------------
    cfg_rows = []
    for p in sorted(HQ.glob("*.cfg")):
        lines, enc = read_lines(p)
        lines = [ln for ln in lines if ln.strip()]
        # 配置 vs 数据：含 = 键值对 / 注释 / IP 端口 → 配置；稳定多列 tabular → 数据
        kv = sum(1 for ln in lines if "=" in ln or ":" in ln)
        tcp = sum(1 for ln in lines if any(x in ln for x in ("http", "tcp", "://", "127.0.0.1")))
        is_cfg = kv / max(1, len(lines)) > 0.3 or tcp > 0
        verdict(p, "config" if is_cfg else "data",
                (f"键值/URL 行占 {kv}/{len(lines)}，判客户端配置" if is_cfg
                 else f"无键值特征，按数据文本保留"),
                {"lines": len(lines)})
        cfg_rows.append({"file": p.name, "lines": len(lines), "kv_lines": kv,
                         "url_lines": tcp, "verdict": "config" if is_cfg else "data"})

    pd.DataFrame(verdicts).to_csv(OUT / "file_verdicts.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(cfg_rows).to_csv(OUT / "cfg_verdicts.csv", index=False, encoding="utf-8-sig")

    manifest = {
        "family": "B5",
        "admission": "pending",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "files": report,
        "verdicts_summary": pd.Series([v["verdict"] for v in verdicts]).value_counts().to_dict(),
        "outputs": {f: {"rows": len(df)} for f, df in [(k, v) for k, v in tabs.items()]},
        "note": "profile.dat / relation.dat 结构未确证 → 留白（闸 3 计 1/2），不臆测",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"verdicts": manifest["verdicts_summary"],
                      "outputs": manifest["outputs"]}, ensure_ascii=False, indent=1))
    print(pd.DataFrame(verdicts)[["path", "verdict", "reason"]].to_string(max_colwidth=70))


if __name__ == "__main__":
    main()
