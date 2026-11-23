# -*- coding: utf-8 -*-
"""DS-DE-010 §四.7 验收: A 档源文件数量对账 + 每族随机抽 >=3 文件独立复核(记录数/首末行)。"""
from __future__ import annotations
import hashlib, json, random, struct
from datetime import datetime
from pathlib import Path

T = Path(r"D:/new_tdx")
TD = T / "vipdoc"
OUT = Path(r"D:/文档/WorkBuddy/FusionTrader/data/tdx_parsed")
random.seed(20261109)

FMT = {"A1": struct.Struct("<IIIIIfII"), "A2": struct.Struct("<HHfffffII"), "A3": struct.Struct("<HHIIIIfII")}
SUB = {"A1": "lday", "A2": "minline", "A3": "fzline"}


def md5_of(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def rescan(family):
    counts = {}
    for m in ("sh", "sz", "bj"):
        d = TD / m / SUB[family]
        counts[m] = len(list(d.iterdir())) if d.is_dir() else 0
    return counts


def sample_check(family, n=3):
    man = json.loads((OUT / f"{family}_{SUB[family]}" / "manifest.json").read_text(encoding="utf-8"))
    # 找已记录的文件清单来源: 重扫全量后随机抽
    files = []
    for m in ("sh", "sz", "bj"):
        d = TD / m / SUB[family]
        files += [(m, p) for p in sorted(d.iterdir())]
    picks = random.sample(files, n)
    out = []
    for m, p in picks:
        raw = p.read_bytes()
        st = FMT[family]
        nrows = len(raw) // st.size
        first = st.unpack_from(raw, 0) if nrows else None
        last = st.unpack_from(raw, (nrows - 1) * st.size) if nrows else None
        out.append({"market": m, "file": p.name, "bytes": len(raw),
                    "rows_independent": nrows, "first_record": first, "last_record": last,
                    "md5": md5_of(p)})
    return out


def main():
    rep = {"generated_at": datetime.now().isoformat(timespec="seconds"), "reconcile": {}, "samples": {}}
    for fam in ("A1", "A2", "A3"):
        rescan_counts = rescan(fam)
        man = json.loads((OUT / f"{fam}_{SUB[fam]}" / "manifest.json").read_text(encoding="utf-8"))
        man_counts = {m: v["files"] for m, v in man["by_market"].items()}
        rep["reconcile"][fam] = {
            "source_listed_in_manifest": man["source_files_listed"],
            "rescan_by_market": rescan_counts,
            "manifest_by_market": man_counts,
            "match": all(rescan_counts[m] == man_counts.get(m, 0) for m in rescan_counts)
            and sum(rescan_counts.values()) == man["source_files_listed"],
            "rows_total_manifest": man["rows_total"],
            "files_failed_manifest": man["files_failed"],
        }
        rep["samples"][fam] = sample_check(fam)

    # B1/B3/A4 抽样
    b1 = OUT / "B1_gpcw"
    pps = sorted((b1).glob("gpcw_all.parquet"))
    import pandas as pd
    df = pd.read_parquet(b1 / "gpcw_all.parquet")
    picks = sorted(df["period"].unique())
    random.shuffle(picks)
    picks = picks[:3]
    rep["samples"]["B1"] = [{"period": p,
                             "rows": int((df["period"] == p).sum()),
                             "report_date_min": str(df[df["period"] == p]["report_date"].min()),
                             "report_date_max": str(df[df["period"] == p]["report_date"].max())}
                            for p in picks]
    # 独立复核: 用 reader 重读这 3 期
    from pytdx.reader import HistoryFinancialReader
    r = HistoryFinancialReader()
    rep["samples"]["B1_independent"] = []
    for p in picks:
        fp = TD / "cw" / f"gpcw{p}.dat"
        d2 = r.get_df(str(fp))
        rep["samples"]["B1_independent"].append({"period": p, "rows_independent": int(len(d2)),
                                                "match": int(len(d2)) == int((df["period"] == p).sum())})

    # B3 base.dbf 独立复核: 手工与 pytdx? 无 dbfread → 用 struct 重新数
    p = T / "T0002" / "hq_cache" / "base.dbf"
    raw = p.read_bytes()
    nrec = struct.unpack("<I", raw[4:8])[0]
    hlen = struct.unpack("<H", raw[8:10])[0]
    rlen = struct.unpack("<H", raw[10:12])[0]
    dfb = pd.read_parquet(OUT / "B3_base_dbf" / "base_dbf.parquet")
    rep["samples"]["B3"] = {"records_declared_header": nrec, "rows_parsed_parquet": len(dfb),
                            "match": nrec == len(dfb), "first_row_code": str(dfb["GPDM"].iloc[0]),
                            "last_row_code": str(dfb["GPDM"].iloc[-1])}

    # A4 gbbq 独立复核: GbbqReader 重跑 + category 计数
    from pytdx.reader import GbbqReader
    g = GbbqReader().get_df(str(T / "T0002" / "hq_cache" / "gbbq"))
    gc = pd.read_csv(OUT / "A4_gbbq" / "gbbq.csv")
    rep["samples"]["A4"] = {"rows_reader": int(len(g)), "rows_csv": int(len(gc)),
                            "match": int(len(g)) == int(len(gc)),
                            "cat1_reader": int((g["category"] == 1).sum()),
                            "cat1_csv": int((gc["category"] == 1).sum())}

    (OUT / "verify_sample.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("RECONCILE:")
    for k, v in rep["reconcile"].items():
        print(" ", k, "match=", v["match"], v["rescan_by_market"], "vs", v["manifest_by_market"])
    print("B1 independent:", rep["samples"]["B1_independent"])
    print("B3:", rep["samples"]["B3"])
    print("A4:", rep["samples"]["A4"])
    for fam in ("A1", "A2", "A3"):
        for s in rep["samples"][fam]:
            print(f"  {fam} {s['file']} rows={s['rows_independent']} first_date={s['first_record'][0]} last_date={s['last_record'][0]}")


if __name__ == "__main__":
    main()
