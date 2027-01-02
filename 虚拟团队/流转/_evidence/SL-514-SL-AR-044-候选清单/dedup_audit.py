"""SL-AR-044 reproducible dedup audit against m=731 baseline (read-only)."""
import json
import sys

sys.path.insert(0, ".")
from src.factors.alpha101_registry import REGISTRY as A101
from src.factors.alpha158_registry import EXPRESSIONS as A158
from src.factors.gtja191_registry import gtja191_metas

ROOT = "虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单"
data = json.load(open(f"{ROOT}/candidates.json"))
roster = json.load(open("虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json"))
tried_ids = {f["factor_id"] for f in roster["factors"]}
named = set(data["tried_baseline"]["named_tried"])
tried_ids |= named

formulas = {}
for k, v in A101.items():
    formulas[k] = v.get("formula", "")
for k, v in A158.items():
    formulas[k] = v
for m in gtja191_metas():
    formulas[m["factor_id"]] = m.get("formula", "")

print(f"baseline tried factor_ids={len(tried_ids)} (473 roster + {len(named)} named)")
print(f"library formulas={len(formulas)} (alpha101={len(A101)}, alpha158={len(A158)}, gtja191={len(gtja191_metas())})")
print(f"candidates={len(data['candidates'])} families={len({c['family'] for c in data['candidates']})}")

bad = []
for c in data["candidates"]:
    exact = sorted(tried_ids & {c["id"], c["name"]})
    kw = c["keywords"]
    groups = kw if kw and isinstance(kw[0], list) else [kw]
    hits = [fid for fid, f in formulas.items()
            if any(all(k.lower() in f.lower() for k in g) for g in groups)]
    near_ok = (c["dedup"] == "新") or bool(c["near_anchor"])
    status = "OK" if (not exact and near_ok and c["dedup"] in ("新", "近亲")) else "BAD"
    if status == "BAD":
        bad.append(c["id"])
    print(f"{status} {c['id']:5s} {c['name']:32s} dedup={c['dedup']:2s} exact_tried={exact} "
          f"kw={kw} library_hits={len(hits)} sample={hits[:4]} feasible={c['feasible_60']}")

print(f"\nRESULT: retained={len(data['candidates'])-len(bad)}/{len(data['candidates'])} bad={bad}")
print("QA recompute: .venv/bin/python 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/dedup_audit.py")
if bad:
    sys.exit(1)
