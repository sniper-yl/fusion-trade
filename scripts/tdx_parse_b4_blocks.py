# -*- coding: utf-8 -*-
"""
DS-DE-010 - B4 板块 / 行业 / 指数基线族

覆盖:
  tdx_blocks.json            JSON (concept / industry / stock_to_hy / zs_map)
  tdxhy.cfg                  '|' 分隔文本 (行业映射)
  tdxzsbase.cfg              '|' 分隔文本 (指数基线)
  infoharbor_block.dat       BlockReader
  spblock.dat                BlockReader
  T0002/blocknew/*.blk       逐文件多法尝试
  T0002/gs_bak/*.blk         同上

原则: 逐文件记录用了哪个方法/成功失败/记录数/原因; 失败不臆造结构 (R1).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
from pytdx.reader import BlockReader

# DS-DE-280 路径参数化（仅路径来源；解析逻辑零改动）：
#   TDX_SRC：通达信原始数据根（Windows 侧 D:\new_tdx；Ubuntu 侧 = ~/tdx_data/new_tdx 同步副本）
#   B4_OUT ：B4_blocks 产物输出目录（仓库内 data/tdx_parsed/B4_blocks）
T = Path(os.environ.get("TDX_SRC", "/home/super/tdx_data/new_tdx"))
OUT = Path(os.environ.get("B4_OUT",
                          str(Path(__file__).resolve().parent.parent
                              / "data" / "tdx_parsed" / "B4_blocks")))
HQ = T / "T0002" / "hq_cache"


def md5_of(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def do_json():
    p = HQ / "tdx_blocks.json"
    if not p.exists():
        return {"status": "missing"}, {}
    raw = p.read_bytes()
    obj = json.loads(raw.decode("utf-8", "ignore"))
    info = {"path": str(p), "bytes": len(raw), "md5": md5_of(p),
            "top_type": type(obj).__name__,
            "keys": list(obj.keys()) if isinstance(obj, dict) else None,
            "tables": {}}
    tabs = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict):
                rows = [{"block": b, "code": c}
                        for b, codes in v.items()
                        for c in (codes if isinstance(codes, list) else [codes])]
                tabs[k] = pd.DataFrame(rows)
                info["tables"][k] = {"blocks": len(v), "rows": len(rows)}
            else:
                info["tables"][k] = {"type": type(v).__name__, "len": len(v) if hasattr(v, "__len__") else None}
    return info, tabs


def do_pipe_cfg():
    """tdxhy.cfg / tdxzsbase.cfg: '|' 分隔文本，逐行计数与样例，字段数分布。"""
    res, tabs = {}, {}
    for name in ("tdxhy.cfg", "tdxzsbase.cfg"):
        p = HQ / name
        if not p.exists():
            res[name] = {"status": "missing"}
            continue
        raw = p.read_bytes()
        txt = raw.decode("gbk", "ignore")
        lines = [ln for ln in txt.replace("\r\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()]
        ncols = pd.Series([ln.count("|") + 1 for ln in lines]).value_counts().to_dict()
        res[name] = {"path": str(p), "bytes": len(raw), "md5": md5_of(p),
                     "lines": len(lines), "field_count_dist": {int(k): int(v) for k, v in ncols.items()},
                     "sample": lines[:5]}
        # 解析成表（列数按众数）
        if lines:
            ncol = int(pd.Series([ln.count("|") + 1 for ln in lines]).mode()[0])
            rows = []
            bad = 0
            for ln in lines:
                parts = ln.split("|")
                if len(parts) != ncol:
                    bad += 1
                    continue
                rows.append(parts)
            cols = [f"c{i+1}" for i in range(ncol)]
            tabs[name] = pd.DataFrame(rows, columns=cols)
            res[name]["parsed_rows"] = len(rows)
            res[name]["irregular_lines"] = bad
            res[name]["columns_note"] = "列名为占位 c1..cN，语义未确证，禁止据此断言字段含义"
    return res, tabs


def do_block_dat():
    """infoharbor_block.dat / spblock.dat 用 BlockReader；失败留白。"""
    res, tabs = {}, {}
    for name in ("infoharbor_block.dat", "spblock.dat"):
        p = HQ / name
        if not p.exists():
            res[name] = {"status": "missing"}
            continue
        entry = {"path": str(p), "bytes": p.stat().st_size, "md5": md5_of(p), "tried": []}
        try:
            df = BlockReader().get_df(str(p))
            entry["method"] = "pytdx.BlockReader"
            entry["rows"] = len(df)
            entry["blocks"] = int(df["blockname"].nunique()) if len(df) else 0
            entry["status"] = "ok"
            tabs[name] = df
        except Exception as e:
            entry["status"] = "failed"
            entry["error"] = type(e).__name__ + ": " + str(e)[:200]
            entry["tried"].append("pytdx.BlockReader")
        res[name] = entry
    return res, tabs


def do_blk_dir(dirname):
    """blocknew / gs_bak 下的 .blk：先 BlockReader，失败再试纯文本行（代码列表）。"""
    d = T / "T0002" / dirname
    res = {"dir": str(d), "files": 0, "ok": 0, "failed": 0, "detail": []}
    tabs = []
    if not d.is_dir():
        res["status"] = "missing"
        return res, tabs
    for p in sorted(d.glob("*.blk")):
        res["files"] += 1
        rec = {"file": p.name, "bytes": p.stat().st_size}
        try:
            df = BlockReader().get_df(str(p))
            rec.update({"method": "pytdx.BlockReader", "status": "ok", "rows": len(df)})
            df.insert(0, "src_file", p.name)
            df.insert(1, "src_dir", dirname)
            tabs.append(df)
            res["ok"] += 1
        except Exception as e1:
            # 备用：按文本行读（通达信 .blk 也常有纯代码行格式）
            try:
                txt = p.read_text(encoding="gbk", errors="ignore")
                codes = [ln.strip() for ln in txt.splitlines() if ln.strip()]
                if codes and all(len(c) <= 8 for c in codes):
                    df = pd.DataFrame({"src_file": p.name, "src_dir": dirname,
                                       "code": codes})
                    rec.update({"method": "text-lines", "status": "ok",
                                "rows": len(codes),
                                "note": "BlockReader 失败后按文本行解析；格式未确证"})
                    tabs.append(df)
                    res["ok"] += 1
                else:
                    rec.update({"method": "text-lines", "status": "failed",
                                "error": "BlockReader 失败且文本行不似代码列表",
                                "blockreader_error": type(e1).__name__ + ": " + str(e1)[:150]})
                    res["failed"] += 1
            except Exception as e2:
                rec.update({"method": "none", "status": "failed",
                            "error": "BlockReader + 文本双失败",
                            "blockreader_error": str(e1)[:150], "text_error": str(e2)[:150]})
                res["failed"] += 1
        res["detail"].append(rec)
    return res, tabs


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"family": "B4", "admission": "pending",
                "generated_at": datetime.now().isoformat(timespec="seconds"), "parts": {}}
    files_out = {}

    info, tabs = do_json()
    manifest["parts"]["tdx_blocks.json"] = info
    for k, df in tabs.items():
        f = OUT / f"tdx_blocks_{k}.parquet"
        df.to_parquet(f, index=False, compression="zstd")
        files_out[f.name] = {"rows": len(df), "bytes": f.stat().st_size, "md5": md5_of(f)}

    res, tabs = do_pipe_cfg()
    manifest["parts"].update(res)
    for k, df in tabs.items():
        f = OUT / f"{k.replace('.cfg', '')}.parquet"
        df.to_parquet(f, index=False, compression="zstd")
        files_out[f.name] = {"rows": len(df), "bytes": f.stat().st_size, "md5": md5_of(f)}

    res, tabs = do_block_dat()
    manifest["parts"].update({k: v for k, v in res.items()})
    for k, df in tabs.items():
        f = OUT / f"{k.replace('.dat', '')}.parquet"
        df.to_parquet(f, index=False, compression="zstd")
        files_out[f.name] = {"rows": len(df), "bytes": f.stat().st_size, "md5": md5_of(f)}

    blk_rows = []
    for dirname in ("blocknew", "gs_bak"):
        r, tabs = do_blk_dir(dirname)
        manifest["parts"][f"T0002/{dirname}"] = {k: v for k, v in r.items() if k != "detail"}
        for rec in r["detail"]:
            rec["dir"] = dirname
            blk_rows.append(rec)
        for df in tabs:
            df["_unused"] = None
        if tabs:
            allb = pd.concat(tabs, ignore_index=True).drop(columns=["_unused"], errors="ignore")
            f = OUT / f"blk_{dirname}.parquet"
            allb.to_parquet(f, index=False, compression="zstd")
            files_out[f.name] = {"rows": len(allb), "bytes": f.stat().st_size, "md5": md5_of(f)}

    if blk_rows:
        pd.DataFrame(blk_rows).to_csv(OUT / "blk_parse_detail.csv", index=False, encoding="utf-8-sig")
        fails = [r for r in blk_rows if r.get("status") != "ok"]
        pd.DataFrame(fails).to_csv(OUT / "failures.csv", index=False, encoding="utf-8-sig")

    manifest["outputs"] = files_out
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, dict) else
                          {kk: vv for kk, vv in v.items() if kk in ("status", "rows", "blocks", "lines", "files", "ok", "failed", "keys", "tables", "field_count_dist", "parsed_rows", "irregular_lines")})
                      for k, v in manifest["parts"].items()}, ensure_ascii=False, indent=1))
    print("outputs:", json.dumps(files_out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
