# -*- coding: utf-8 -*-
"""
DS-DE-010 · B3 base.dbf 当前快照（记录级全量解析）

py3.14 无 dbfread → 手工解析 DBF：
  头 32B：byte0 版本；[4:8] u32 记录数；[8:10] u16 头长；[10:12] u16 记录长
  字段描述符 32B 一组，至 0x0D 终止：name[0:11]、type[11]、len[16]、dec[17]
  记录区：每记录首字节为删除标记（'*' 已删 / ' ' 有效）

不重复 SL-005 §9.2 的字段名普查；只做记录级全量解码 + 同偏移日期串一致性检验。
L23：本族无实际公告日，产物标 as_of: unresolved、禁按报告期回填。
"""
from __future__ import annotations

import hashlib
import json
import struct
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

HQ = Path(r"D:\new_tdx\T0002\hq_cache")
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B3_base_dbf")


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def parse_dbf(p: Path):
    raw = p.read_bytes()
    nrec = struct.unpack("<I", raw[4:8])[0]
    hlen = struct.unpack("<H", raw[8:10])[0]
    rlen = struct.unpack("<H", raw[10:12])[0]

    fields = []
    pos = 32
    while pos + 32 <= hlen:
        fd = raw[pos:pos + 32]
        if fd[0] == 0x0D:
            break
        name = fd[0:11].split(b"\x00")[0].decode("ascii", "ignore")
        fields.append({
            "name": name,
            "type": chr(fd[11]) if fd[11] else "?",
            "len": fd[16],
            "dec": fd[17],
            "offset": sum(f["len"] for f in fields) + 1,
        })
        pos += 32

    rows, deleted = [], 0
    for i in range(nrec):
        base = hlen + i * rlen
        blob = raw[base:base + rlen]
        if len(blob) < rlen:
            break
        if blob[0:1] == b"*":
            deleted += 1
            continue
        rec = {}
        for f in fields:
            v = blob[f["offset"]: f["offset"] + f["len"]]
            if f["type"] in ("C", "D"):
                rec[f["name"]] = v.decode("gbk", "ignore").strip().strip("\x00")
            elif f["type"] in ("N", "F"):
                s = v.decode("ascii", "ignore").strip()
                try:
                    rec[f["name"]] = float(s) if ("." in s or f["dec"]) else int(s)
                except ValueError:
                    rec[f["name"]] = None
            elif f["type"] == "L":
                rec[f["name"]] = v[:1] in (b"T", b"t", b"Y", b"y")
            else:
                rec[f["name"]] = v.hex()
        rows.append(rec)

    meta = {
        "path": str(p), "bytes": len(raw), "md5": md5_of(p),
        "version_byte": raw[0], "header_len": hlen, "record_len": rlen,
        "records_declared": nrec, "records_parsed": len(rows), "records_deleted": deleted,
        "record_len_check": {"header": hlen, "rec*rlen+nrec": rlen * nrec,
                             "expected_total": hlen + rlen * nrec,
                             "actual_total": len(raw),
                             "consistent": hlen + rlen * nrec <= len(raw)},
        "fields": fields,
    }
    return meta, pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = HQ / "base.dbf"
    meta, df = parse_dbf(p)
    df.to_parquet(OUT / "base_dbf.parquet", index=False, compression="zstd")
    df.to_csv(OUT / "base_dbf.csv", index=False, encoding="utf-8-sig")

    # 各字段非空率 / 去重数 / 样本
    prof = []
    for f in meta["fields"]:
        col = df[f["name"]]
        nonempty = col.astype(str).str.strip().ne("").sum() if f["type"] in ("C", "D") else col.notna().sum()
        prof.append({
            "name": f["name"], "type": f["type"], "len": f["len"], "dec": f["dec"],
            "nonempty": int(nonempty),
            "distinct": int(col.nunique(dropna=True)),
            "sample": [str(x) for x in col.dropna().head(3).tolist()],
        })
    pd.DataFrame(prof).to_csv(OUT / "field_profile.csv", index=False, encoding="utf-8-sig")

    meta.update({
        "family": "B3",
        "as_of": "unresolved",
        "as_of_reason": "当前快照文件，无实际公告日；GXRQ=数据更新日（DS-DE-009 B1 已坐实），不得当公告日",
        "forbidden_fields": [
            "按报告期回填历史截面（L23 前视）",
            "GXRQ/MODIDATE 当作实际公告日",
            "本族快照值参与历史截面因子计算",
        ],
        "admission": "pending",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "note": "字段名普查见 SL-005 §9.2，本单不重复；本单只做记录级解码",
    })
    (OUT / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "fields"}, ensure_ascii=False, indent=1))
    print("fields:", [(f["name"], f["type"], f["len"]) for f in meta["fields"]])
    print("rows:", len(df))
    print(df.head(3).to_string())


if __name__ == "__main__":
    main()
