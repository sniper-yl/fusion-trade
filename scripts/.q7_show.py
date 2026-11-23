# -*- coding: utf-8 -*-
import collections
import io
import json

d = json.load(io.open("data/.q7_recomp.json", encoding="utf-8"))
b = d["B_J1"]
print("J1 n=%d max=%.6f%% ev=%s libprev=%.6f ge0.1=%d ge0.15=%d"
      % (b["n_paired"], b["max_pp"], b["max_ev"], b["max_pp_libprev"],
         b["ge_0p1"], b["ge_0p15"]))
print("top5:")
for r, c, dt in b["top5"]:
    print("  %-12s %s %.9f%%" % (c, dt, r))
print("no_m_actual:", b["no_m_actual"])
c = d["C_J2"]
print("J2 scored=%d zero=%d pos=%d" % (c["n_scored"], c["n_zero"], c["n_positive"]))
print("J2 max %s %.9f%%" % (c["max_code"], c["max_pp"]))
for r, k in c["top3"]:
    print("  %-12s %.9f%%" % (k, r))
print("ge0.15", c["ge_0p15"], "ge0.20", c["ge_0p20"])
dist = collections.Counter(
    (v.get("n_events") if v.get("max_pp") is not None else v.get("reason"))
    for v in c["per_stock"].values())
print("dist:", dict(dist))
for k, v in c["per_stock"].items():
    if v.get("max_pp") is None:
        print("  NA", k, v)
print("E", d["E_branch"])
print("D", json.dumps(d["D_600006"], ensure_ascii=False, indent=1)[:400])
print("F", d["F_db_state"])
