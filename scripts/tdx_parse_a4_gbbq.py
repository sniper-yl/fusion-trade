# -*- coding: utf-8 -*-
"""
DS-DE-010 · A4 除权除息（gbbq）+ base.map 结构探测
SL-DE-131 · 路径可配置化：SRC/OUT 改为 --src/--out 参数 + 环境变量，去 Windows 盘符硬编码

gbbq：pytdx GbbqReader 官方解密逻辑，本脚本直接调用（加密算法不自研），
      产出全量 CSV + 按 category 分组计数 + 起止日期。
base.map：纯文本映射文件（非二进制），按行解析；解不出就留白，不臆测。

路径解析优先级（SL-DE-131 A 项）：
  SRC = --src 参数  >  环境变量 TDX_HQ_CACHE_DIR  >  无默认（缺失即报错退出，fail-closed）
  OUT = --out 参数  >  环境变量 TDX_GBBQ_OUT_DIR  >  <仓库根>/data/tdx_parsed/A4_gbbq（仓库相对，可移植）

Ubuntu 侧示例：
  .venv/bin/python scripts/tdx_parse_a4_gbbq.py \
      --src /home/super/tdx_data/new_tdx/T0002/hq_cache
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
from pytdx.reader import GbbqReader

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "data" / "tdx_parsed" / "A4_gbbq"


def resolve_paths(argv: list[str] | None = None) -> tuple[Path, Path]:
    """--src/--out 参数 > 环境变量 > 默认；SRC 缺失 fail-closed，不猜路径。"""
    ap = argparse.ArgumentParser(description="解析通达信 gbbq（除权除息）为 CSV + manifest")
    ap.add_argument("--src", default=None,
                    help="hq_cache 目录（含 gbbq/base.map）；缺省读环境变量 TDX_HQ_CACHE_DIR")
    ap.add_argument("--out", default=None,
                    help="输出目录（gbbq.csv/manifest.json）；缺省读环境变量 TDX_GBBQ_OUT_DIR，"
                         "再缺省为 <仓库根>/data/tdx_parsed/A4_gbbq")
    args = ap.parse_args(argv)

    src = args.src or os.environ.get("TDX_HQ_CACHE_DIR")
    if not src:
        ap.error("未指定 gbbq 源目录：请用 --src 或环境变量 TDX_HQ_CACHE_DIR"
                 "（如 /home/super/tdx_data/new_tdx/T0002/hq_cache）")
    out = args.out or os.environ.get("TDX_GBBQ_OUT_DIR") or str(DEFAULT_OUT)
    return Path(src), Path(out)


SRC, OUT = resolve_paths()


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gbbq = SRC / "gbbq"
    t0 = datetime.now()

    df = GbbqReader().get_df(str(gbbq))
    # datetime 字段是通达信内部日期整数 YYYYMMDD
    df["date_str"] = df["datetime"].astype(str)
    out_csv = OUT / "gbbq.csv"
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")

    cat_counts = df["category"].value_counts().sort_index()
    cat_map = {
        1: "除权除息（分红送转配股）",
        2: "送配股上市日",
        2: "送配股上市",
        3: "非流通股上市",
        4: "未知(4)",
        5: "未知(5)",
        6: "股本变化",
        7: "未知(7)",
        8: "未知(8)",
        9: "未知(9)",
        10: "未知(10)",
        11: "未知(11)",
        12: "未知(12)",
        13: "未知(13)",
        14: "未知(14)",
        15: "未知(15)",
    }
    market_counts = df["market"].value_counts().sort_index().to_dict()

    # base.map 探测
    bmap = SRC / "base.map"
    bmap_info = {"path": str(bmap), "exists": bmap.exists()}
    if bmap.exists():
        raw = bmap.read_bytes()
        bmap_info.update({
            "bytes": len(raw),
            "md5": md5_of(bmap),
            "head_64_hex": raw[:64].hex(),
            "head_64_repr": repr(raw[:64]),
        })
        # 判断是否可当文本行解析：行分隔 \r\r\n
        try:
            txt = raw.decode("gbk")
            lines = [ln for ln in txt.replace("\r\r\n", "\n").split("\n") if ln.strip()]
            bmap_info["decoded_as"] = "gbk"
            bmap_info["line_count"] = len(lines)
            bmap_info["sample_lines"] = lines[:5]
            # 尝试切分：通达信 base.map 常见格式为 代码+市场+类别+名称
            bmap_info["line_lengths_top5"] = (
                pd.Series([len(ln) for ln in lines]).value_counts().head(5).to_dict()
            )
            (OUT / "base_map_lines.txt").write_text("\n".join(lines), encoding="utf-8")
            bmap_info["verdict"] = "可解为文本行（结构候选：定长/半结构化，未确证字段边界）"
        except Exception as e:  # noqa: BLE001
            bmap_info["verdict"] = f"文本解码失败：{type(e).__name__}: {e}"
            bmap_info["decoded_as"] = None

    manifest = {
        "family": "A4",
        "gbbq": {
            "path": str(gbbq),
            "bytes": gbbq.stat().st_size,
            "md5": md5_of(gbbq),
            "rows": int(len(df)),
            "columns": list(df.columns),
            "date_min": int(df["datetime"].min()),
            "date_max": int(df["datetime"].max()),
            "category_counts": {int(k): int(v) for k, v in cat_counts.items()},
            "category_semantics_note": "category 语义参照通行说法：1=除权除息、2=送配股上市、3=非流通股上市、6=股本变化；其余未确证，标候选",
            "market_counts": {int(k): int(v) for k, v in market_counts.items()},
            "unique_codes": int(df["code"].nunique()),
        },
        "base_map": bmap_info,
        "reader": "pytdx.reader.GbbqReader（官方解密键内置，未自研）",
        "output_file": str(out_csv),
        "output_bytes": out_csv.stat().st_size,
        "admission": "pending",
        "q7_note": "Q7 已结案；本产物仅作数据清单，不得据此重开复权因子验证",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": (datetime.now() - t0).total_seconds(),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
