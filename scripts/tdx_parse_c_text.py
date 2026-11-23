# -*- coding: utf-8 -*-
"""C-2: C 档判定为「可解(文本)」的族按 B 档标准全量解析; zip 族列成员清单。"""
from __future__ import annotations
import hashlib, json, zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
import pandas as pd

T = Path(r"D:/new_tdx")
HQ = T / "T0002" / "hq_cache"
SIG = T / "T0002" / "signals"
OUT = Path(r"D:/文档/WorkBuddy/FusionTrader/data/tdx_parsed/C_probe")
TEXTCOLS = OUT / "C2_text"
TEXTCOLS.mkdir(parents=True, exist_ok=True)


def md5_of(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_lines(p):
    raw = p.read_bytes()
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            txt = None
    if txt is None:
        txt = raw.decode("gbk", "ignore")
    return [ln for ln in txt.replace("\r\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()], enc


def parse_tabular(p, sep, tag):
    lines, enc = read_lines(p)
    if not lines:
        return {"file": p.name, "status": "empty", "lines": 0}
    dist = Counter(ln.count(sep) + 1 for ln in lines)
    ncol = dist.most_common(1)[0][0]
    rows = [ln.split(sep) for ln in lines if len(ln.split(sep)) == ncol]
    bad = len(lines) - len(rows)
    df = pd.DataFrame(rows, columns=[f"c{i+1}" for i in range(ncol)])
    f = TEXTCOLS / f"{tag}_{p.stem}.parquet"
    df.to_parquet(f, index=False, compression="zstd")
    return {"file": p.name, "status": "ok", "lines": len(lines), "ncol": ncol,
            "rows": len(df), "irregular": bad, "encoding": enc,
            "field_dist": {str(k): int(v) for k, v in dist.most_common(4)},
            "output": f.name, "bytes": f.stat().st_size, "md5": md5_of(f),
            "sample": lines[:3], "note": "首行是否表头未断言，列名 c1..cN 为占位（R1）"}


def main():
    results = {"generated_at": datetime.now().isoformat(timespec="seconds"), "text": [], "zip": []}

    # 竖线文本族
    for p, sep, tag in [
        (HQ / "tipinfo.dat", "|", "B1"),
        (HQ / "tdxstat.cfg", "|", "B1"),
        (HQ / "tdxstat2.cfg", "|", "B1"),
        (HQ / "gbbq.map", "|", "MAP"),
        (HQ / "base.map", "|", "MAP"),
        (T / "T0002" / "hq_cache" / "code2name.ini", ",", "CODE"),
        (HQ / "code2name_hk.ini", ",", "CODE"),
        (HQ / "code2name_qq.ini", ",", "CODE"),
        (HQ / "code2qhidx.ini", ",", "CODE"),
        (HQ / "code2targ.ini", ",", "CODE"),
    ]:
        if p.exists():
            results["text"].append(parse_tabular(p, sep, tag))
        else:
            results["text"].append({"file": p.name, "status": "missing"})

    # signals 族全量（17 文件 ~209MB 竖线文本）
    sig_files = sorted(SIG.glob("signals_sys_*.dat"))
    sig = {"family": "signals_sys", "files": len(sig_files), "ok": 0, "failed": 0, "rows": 0, "detail": []}
    for p in sig_files:
        if p.stat().st_size == 0:
            sig["detail"].append({"file": p.name, "status": "empty", "bytes": 0})
            continue
        try:
            r = parse_tabular(p, "|", "SIG")
            if r.get("status") == "ok":
                sig["ok"] += 1
                sig["rows"] += r["rows"]
            else:
                sig["failed"] += 1
            r["bytes_src"] = p.stat().st_size
            sig["detail"].append(r)
        except Exception as e:
            sig["failed"] += 1
            sig["detail"].append({"file": p.name, "status": "error",
                                  "error": type(e).__name__ + ": " + str(e)[:200]})
    # 合并单表
    frames = []
    for r in sig["detail"]:
        if r.get("status") == "ok":
            df = pd.read_parquet(TEXTCOLS / r["output"])
            df.insert(0, "src_file", r["file"])
            frames.append(df)
    if frames:
        allsig = pd.concat(frames, ignore_index=True)
        allsig.to_parquet(TEXTCOLS / "signals_all.parquet", index=False, compression="zstd")
        sig["rows_total"] = int(len(allsig))
        sig["ncol"] = int(allsig.shape[1]) - 1
    results["signals"] = sig

    # zip 族清单
    for p in [HQ / "zhb.zip"] + sorted((T / "BlockMap").glob("*.dat"))[:0] + \
             [T / "BlockMap" / "BlockMapRes.dat", T / "BlockMap" / "BlockMapXML.dat",
              T / "BlockMap" / "TdxZLSelStock.dat"]:
        if not p.exists() or not zipfile.is_zipfile(p):
            continue
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
            results["zip"].append({
                "file": str(p.relative_to(T)), "members": len(names),
                "uncompressed_total": sum(i.file_size for i in z.infolist()),
                "sample": [{"name": i.filename, "size": i.file_size} for i in z.infolist()[:8]],
                "status": "listed",  # 成员清单 = 本单对压缩容器的交付; 解包展开须另单裁定
                "note": "成员可解(标准 zip)；本单只列清单不展开，避免产物膨胀与范围外推",
            })
    zips = sorted((T / "vipdoc" / "cw").glob("gpcw*.zip"))
    results["zip"].append({"file": "vipdoc/cw/gpcw*.zip", "members": len(zips),
                           "status": "listed",
                           "note": "与同名 .dat 配对的压缩壳，内容为 B1 已解的同族数据，不解重复产出"})

    (OUT / "c2_text_parse.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("text:", [(r.get("file"), r.get("status"), r.get("rows")) for r in results["text"]])
    print("signals: ok=%s failed=%s rows=%s ncol=%s" % (
        sig["ok"], sig["failed"], sig.get("rows_total"), sig.get("ncol")))
    print("zip:", [(z["file"], z["members"]) for z in results["zip"]])
    fails = [d for d in sig["detail"] if d.get("status") not in ("ok",)]
    if fails:
        pd.DataFrame(fails).to_csv(OUT / "C2_failures.csv", index=False, encoding="utf-8-sig")
        print("failures:", len(fails))
    else:
        pd.DataFrame(columns=["file", "status"]).to_csv(OUT / "C2_failures.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
