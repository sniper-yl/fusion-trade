# -*- coding: utf-8 -*-
"""独立复算：48 只「无记录」票去向核验（条款 6 留证）。

对 Q7 §7.2 的 48 只行情票，独立核查：
  (a) universe_snapshot.included 是否为 0（不在白名单内）；
  (b) 本地 gbbq 全历史是否零记录；
  (c) stock_daily 该代码是否全部 adj_factor=NULL（或未入库）。
只读，不写库、不改 src、不跑 gate。
"""
import sqlite3, os
from pytdx.reader.gbbq_reader import GbbqReader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "fusiontrader.db")
GBBQ = "D:/new_tdx/T0002/hq_cache/gbbq"

THE48 = """sh.600070, sh.600083, sh.600190, sh.600193, sh.600200, sh.600225, sh.600355,
sh.600387, sh.600421, sh.600462, sh.600599, sh.600608, sh.600636, sh.600696,
sh.600705, sh.600804, sh.600811, sh.600837, sh.600898, sh.601028, sh.601989,
sh.603003, sh.603056, sh.603388, sh.603963, sh.605081, sh.688287, sz.000004,
sz.000040, sz.000584, sz.000622, sz.000627, sz.000638, sz.000851, sz.002231,
sz.002336, sz.002750, sz.002808, sz.002898, sz.300029, sz.300108, sz.300117,
sz.300208, sz.300280, sz.300344, sz.300379, sz.300391, sz.300630""".replace("\n","").replace(" ","").split(",")

MKT_PRE = {0: "sz.", 1: "sh."}

def main():
    gdf = GbbqReader().get_df(GBBQ)
    # #84 §二 条款6订正：gbbq 的 code 为纯数字 + market 区分沪深，
    # 须按 market+zfill(6) 还原成 sh.xxxxxx / sz.xxxxxx 再比对（原脚本用 'sh.600070' 直比纯数字必然 False）。
    gdf_codes = set()
    if gdf is not None:
        for it in gdf.itertuples(index=False):
            pre = MKT_PRE.get(int(it.market))
            if pre is None:
                continue
            gdf_codes.add(pre + str(int(it.code)).zfill(6))
    rc = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=60)
    inc_codes = set(r[0] for r in rc.execute(
        "SELECT code FROM universe_snapshot WHERE included=1 AND substr(code,1,2) IN ('sh','sz')"))
    rows = []
    for c in THE48:
        in_wl = c in inc_codes
        in_gbbq = c in gdf_codes
        # stock_daily 该代码行数 / 非NULL 数
        r = rc.execute(
            "SELECT count(*), count(adj_factor) FROM stock_daily WHERE code=?", (c,)).fetchone()
        nrows, nnonnull = (r if r else (0, 0))
        rows.append((c, in_wl, in_gbbq, nrows, nnonnull))
    rc.close()
    n_in_wl = sum(1 for x in rows if x[1])
    n_in_gbbq = sum(1 for x in rows if x[2])
    n_with_factor = sum(1 for x in rows if x[4] > 0)
    print("== 48 无记录票独立复算 ==")
    print(f"总数={len(THE48)}  在白名单(included=1)={n_in_wl}  gbbq有记录={n_in_gbbq}  库内adj_factor非NULL={n_with_factor}")
    print("结论: 全部 included=0 且 gbbq零记录 且 库内全NULL ->", 
          "PASS" if (n_in_wl==0 and n_in_gbbq==0 and n_with_factor==0) else "CHECK")
    for c, in_wl, in_gbbq, nrows, nnonnull in rows:
        flag = "OK" if (not in_wl and not in_gbbq and nnonnull==0) else "!!"
        print(f"  {flag} {c}  included=1?{in_wl}  gbbq记录?{in_gbbq}  stock_daily行={nrows} 非NULL={nnonnull}")
    # 落盘
    out = os.path.join(ROOT, "data", "adjfactor_48norecord_verify.csv")
    with open(out, "w", encoding="utf-8") as f:
        f.write("code,included_in_whitelist,gbbq_has_record,stock_daily_rows,adj_factor_nonnull\n")
        for c, in_wl, in_gbbq, nrows, nnonnull in rows:
            f.write(f"{c},{1 if in_wl else 0},{1 if in_gbbq else 0},{nrows},{nnonnull}\n")
    print("落盘:", out)

if __name__ == "__main__":
    main()
