# -*- coding: utf-8 -*-
"""DS-DE-009 · B1 本地 F10/专财全字段普查 + B2 lday 文件数正式复扫（纯只读）

边界：零写库、零改源文件，全部源文件 open('rb') 只读；结果落 data/de009_evidence.json。
B1-1 base.dbf 40 字段逐字段语义判定（手工 DBF 解析，不依赖 dbfread）
B1-2 gpcw<报告期>.dat 结构解析（pytdx HistoryFinancialReader + 手工头部双路），逐期成功/失败
B1-3 三族文件清点（gpcw* / gpsh*·gpsz*·gpbj* / base.dbf）数量 + mtime 范围
B1-4 前视判定与禁用字段清单（在报告里写，证据=本脚本字段/日期列实测）
B2   vipdoc/{sh,sz,bj}/lday/*.day 正式复扫计数（分市场 + 沪深合计 + bj 单列）
"""
import glob
import json
import os
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TDX = r"D:\new_tdx"
OUT = os.path.join(ROOT, "data", "de009_evidence.json")
EV = {"probe_start": time.strftime("%Y-%m-%d %H:%M:%S")}


def dbf_parse_header(path):
    """DBF: 头32B；4:u32 记录数; 8:u16 头长; 10:u16 记录长; 字段描述符每个32B, 名字0..10(截\0),
    类型11, 长度16。返回 (fields, reccount, header_len, reclen)。"""
    with open(path, "rb") as f:
        head = f.read(32)
        reccount = struct.unpack("<I", head[4:8])[0]
        header_len = struct.unpack("<H", head[8:10])[0]
        reclen = struct.unpack("<H", head[10:12])[0]
        nfield = (header_len - 32 - 1) // 32
        fields = []
        for i in range(nfield):
            fd = f.read(32)
            name = fd[0:11].split(b"\0")[0].decode("gbk", "replace")
            ftype = chr(fd[11])
            flen = fd[16]
            fields.append({"name": name, "type": ftype, "len": flen})
    return fields, reccount, header_len, reclen


def dbf_read_records(path, want_fields):
    """读前 N 条记录里指定字段样本（只读，不改动）"""
    fields, reccount, header_len, reclen = dbf_parse_header(path)
    offsets, o = {}, 1  # 首字节为删除标记
    for fd in fields:
        offsets[fd["name"]] = (o, fd["len"])
        o += fd["len"]
    samples = []
    with open(path, "rb") as f:
        f.seek(header_len)
        for i in range(min(reccount, 300)):
            rec = f.read(reclen)
            if not rec or rec[0:1] == b"*":
                continue
            s = {}
            for w in want_fields:
                off, ln = offsets[w]
                s[w] = rec[off:off + ln].decode("gbk", "replace").strip().strip("\0")
            samples.append(s)
            if len(samples) >= 40:
                break
    return fields, reccount, offsets, samples


def main():
    # ================= B1-1 base.dbf 40 字段 =================
    bp = os.path.join(TDX, "T0002", "hq_cache", "base.dbf")
    flds_all, _rc, _hl, _rl = dbf_parse_header(bp)
    names_all = [f["name"] for f in flds_all]
    want = [w for w in ["GXRQ", "SSDATE", "MODIDATE", "ZGB", "JLY", "CODE", "NAME"]
            if w in names_all]
    if len(want) < 4:  # 保底：前 3 字段 + 日期类
        want = (names_all[:3] + [n for n in names_all
                                 if n in ("GXRQ", "SSDATE", "MODIDATE")])
    fields, reccount, offsets, samples = dbf_read_records(bp, want)
    # 日期语义判定：看 GXRQ 值形态 + 与 SSDATE/MODIDATE 分布对比
    ev_date_cols = [f["name"] for f in fields if f["name"] in
                    ("GXRQ", "SSDATE", "MODIDATE")]
    b1_1 = {"path": bp, "reccount": reccount, "fields": fields,
            "n_fields": len(fields), "date_like_fields": ev_date_cols,
            "samples_first40": samples}
    # GXRQ 值分布（判定其是否可能=公告日：N8 纯数字，看是否≈YYYYMMDD 且是否集中于
    # 财报披露月 1/4/7/8/10 或均匀散布）
    gx = [s.get("GXRQ") for s in samples if s.get("GXRQ")]
    month_hist = {}
    yyyymmdd_ok = 0
    for v in gx:
        digits = "".join(ch for ch in v if ch.isdigit())
        if len(digits) == 8 and digits[:2] in ("19", "20"):
            yyyymmdd_ok += 1
            m = int(digits[4:6])
            month_hist[m] = month_hist.get(m, 0) + 1
    b1_1["GXRQ_analysis"] = {
        "n_samples": len(gx), "yyyymmdd_shape": yyyymmdd_ok,
        "month_hist": month_hist,
        "hint": "月分布若均匀散布=更像数据更新日; 若集中披露月(1,3,4,7,8,10,12)才可能含公告日语义; 最终判定见报告"}
    EV["B1_1_base_dbf"] = b1_1
    print("B1-1 base.dbf 记录=%d 字段=%d 日期类=%s" %
          (reccount, len(fields), ev_date_cols))

    # ================= B1-2 gpcw 报告期文件 =================
    cw_dir = os.path.join(TDX, "vipdoc", "cw")
    gpcw = sorted(glob.glob(os.path.join(cw_dir, "gpcw*.dat")))
    nonempty = [p for p in gpcw if os.path.getsize(p) > 24]  # 24B 头以下视为空
    b1_2 = {"n_files": len(gpcw), "n_nonempty": len(nonempty),
            "period_range": [os.path.basename(gpcw[0])[:13],
                             os.path.basename(gpcw[-1])[:13]] if gpcw else None,
            "reader_attempts": [], "manual_header": None}
    # 手工头 64B：已知公开逆向口径=4B 记录长 + 4B 股票数 + 16B 填充
    if nonempty:
        p0 = nonempty[len(nonempty) // 2]  # 取中间一个确认非空历史期
        with open(p0, "rb") as f:
            h = f.read(64)
        rec_len, n_stock = struct.unpack("<2I", h[8:16])
        b1_2["manual_header"] = {
            "file": os.path.basename(p0), "size": os.path.getsize(p0),
            "head_hex": h[:24].hex(),
            "guess_rec_len_at8_8B": rec_len, "guess_n_stock_at8_12B": n_stock,
            "check": "若 (size-16)/rec_len == n_stock 则该口径成立"}
        # pytdx HistoryFinancialReader
        try:
            from pytdx.reader.history_financial_reader import HistoryFinancialReader
            import io
            df = HistoryFinancialReader().get_df(io.BytesIO(open(p0, "rb").read()))
            if df is None:
                b1_2["reader_attempts"].append(
                    {"file": os.path.basename(p0), "ok": False, "error": "get_df 返回 None"})
            else:
                b1_2["reader_attempts"].append(
                    {"file": os.path.basename(p0), "ok": True, "rows": len(df),
                     "n_cols": len(df.columns), "columns": list(df.columns)[:60],
                     "has_announce_date_col": [c for c in df.columns if
                                               any(k in str(c).lower() for k in
                                                   ("公告", "披露", "date", "rq"))][:20]})
        except Exception as e:
            b1_2["reader_attempts"].append(
                {"file": os.path.basename(p0), "ok": False, "error": str(e)[:200]})
    # 逐期批量 reader 记录（限制：全部非空期逐一记录成功/失败，不抽样——148 期规模可全跑）
    per_period = []
    try:
        from pytdx.reader.history_financial_reader import HistoryFinancialReader
        import io as _io
        for p in gpcw:
            if os.path.getsize(p) <= 24:
                per_period.append({"period": os.path.basename(p)[4:12],
                                   "size": os.path.getsize(p), "status": "empty_skipped"})
                continue
            try:
                df = HistoryFinancialReader().get_df(
                    _io.BytesIO(open(p, "rb").read()))
                if df is None:
                    per_period.append({"period": os.path.basename(p)[4:12],
                                       "size": os.path.getsize(p), "status": "none"})
                else:
                    per_period.append({"period": os.path.basename(p)[4:12],
                                       "size": os.path.getsize(p), "status": "ok",
                                       "rows": len(df), "cols": len(df.columns)})
            except Exception as e:
                per_period.append({"period": os.path.basename(p)[4:12],
                                   "size": os.path.getsize(p), "status": "error",
                                   "error": str(e)[:120]})
    except Exception as e:
        b1_2["batch_skip_reason"] = str(e)[:200]
    okc = sum(1 for x in per_period if x["status"] == "ok")
    b1_2["per_period_summary"] = {
        "total": len(per_period), "ok": okc,
        "none": sum(1 for x in per_period if x["status"] == "none"),
        "error": sum(1 for x in per_period if x["status"] == "error"),
        "empty": sum(1 for x in per_period if x["status"] == "empty_skipped")}
    b1_2["per_period"] = per_period
    EV["B1_2_gpcw"] = b1_2
    print("B1-2 gpcw 文件=%d 非空=%d reader ok=%d none=%d err=%d" %
          (b1_2["n_files"], b1_2["n_nonempty"],
           b1_2["per_period_summary"]["ok"], b1_2["per_period_summary"]["none"],
           b1_2["per_period_summary"]["error"]))

    # ================= B1-3 三族清点（目录/数量/mtime 范围）=================
    def stat_family(files):
        if not files:
            return {"count": 0}
        ts = [os.path.getmtime(f) for f in files]
        sz = sum(os.path.getsize(f) for f in files)
        return {"count": len(files), "bytes": sz,
                "mtime_min": time.strftime("%Y-%m-%d %H:%M", time.localtime(min(ts))),
                "mtime_max": time.strftime("%Y-%m-%d %H:%M", time.localtime(max(ts)))}

    fam = {}
    fam["gpcw_dat"] = stat_family(gpcw)
    fam["gpcw_zip"] = stat_family(glob.glob(os.path.join(cw_dir, "gpcw*.zip")))
    fam["gpcw_txt"] = stat_family(glob.glob(os.path.join(cw_dir, "gpcw.txt")))
    for mk in ("gpsh", "gpsz", "gpbj"):
        fam[mk + "_dat"] = stat_family(glob.glob(os.path.join(cw_dir, mk + "*.dat")))
    fam["base_dbf"] = stat_family([bp])
    fam["cw_total"] = stat_family(glob.glob(os.path.join(cw_dir, "*")))
    EV["B1_3_counts"] = fam
    print("B1-3 gpcw=%d zip=%d gpsh=%d gpsz=%d gpbj=%d base.dbf=%s" %
          (fam["gpcw_dat"]["count"], fam["gpcw_zip"]["count"],
           fam["gpsh_dat"]["count"], fam["gpsz_dat"]["count"],
           fam["gpbj_dat"]["count"], fam["base_dbf"]["count"]))

    # ================= B2 lday 正式复扫 =================
    b2 = {}
    for mk in ("sh", "sz", "bj"):
        files = glob.glob(os.path.join(TDX, "vipdoc", mk, "lday", "*.day"))
        b2[mk] = len(files)
    b2["hs_total"] = b2["sh"] + b2["sz"]
    b2["all_total"] = b2["sh"] + b2["sz"] + b2["bj"]
    b2["reconcile"] = {"registry_notes": 11979, "SL009_sec4": 11981,
                       "user_material": 12338,
                       "note": "三方对账结论见交付报告；引用口径以本复扫+SL-009 §四统一口径为准"}
    EV["B2_lday"] = b2
    print("B2 lday sh=%d sz=%d bj=%d 沪深=%d 全部=%d" %
          (b2["sh"], b2["sz"], b2["bj"], b2["hs_total"], b2["all_total"]))

    # ================= B2+ lc1/lc5 计数同步（A2/A3 对账用，顺带取证）==========
    b2x = {}
    for sub, ext in (("minline", "lc1"), ("fzline", "lc5")):
        row = {}
        for mk in ("sh", "sz", "bj"):
            row[mk] = len(glob.glob(os.path.join(TDX, "vipdoc", mk, sub, "*." + ext)))
        row["hs_total"] = row["sh"] + row["sz"]
        b2x[ext] = row
    EV["B2x_minline_fzline"] = b2x
    print("lc1=%s lc5=%s" % (b2x["lc1"], b2x["lc5"]))

    EV["probe_end"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(EV, f, ensure_ascii=False, indent=1)
    print("落盘", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
