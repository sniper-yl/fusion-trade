"""SL-QA-164 independent probe: 7 SQL filters + G1 + caveat + registry, on isolated tmp DB."""
import os, sys, tempfile, traceback
sys.path.insert(0, sys.argv[1])  # worktree root
import pandas as pd
from src.data import storage
from src.selection import engine
from src.signals import generator

DB = None

def fresh(caveat="calibrated_ok", registry=("rsi_14",)):
    global DB
    d = tempfile.mkdtemp(prefix="qa164-")
    DB = os.path.join(d, "fixture.db")
    storage.init_schema(DB)
    import sqlite3
    c = sqlite3.connect(DB)
    for n in registry:
        c.execute("INSERT INTO custom_factor_registry(name,expr,ts,holding_period) VALUES(?,?,?,?)",
                  (n, "expr", "2026-12-30T00:00:00", "h5"))
    c.execute("INSERT INTO factor_pool_scale(ts,builtin_count,custom_count,total_count,caveat) VALUES(?,?,?,?,?)",
              ("2026-12-30T00:00:00", 23, 0, 23, caveat))
    c.commit(); c.close()
    return DB

def add_val(**kw):
    import sqlite3
    row = dict(ts="2026-12-30T00:00:00", code="CROSS_SECTION", factor="rsi_14",
               ic=0.031, rankic=0.032, passed=0, is_latest=1,
               evaluation_method="CALIBRATED_CROSS_SECTIONAL", level_tag="advice",
               holding_period="h5", window_end="2026-12-30")
    row.update(kw)
    cols = ",".join(row); ph = ",".join("?" * len(row))
    c = sqlite3.connect(DB)
    c.execute(f"INSERT INTO factor_validation_results({cols}) VALUES({ph})", tuple(row.values()))
    c.commit(); c.close()

PANEL = {"sz.000001": {"rsi_14": 1.5}, "sh.600000": {"rsi_14": 2.5}}

def run(panel=None, as_of="2026-12-30"):
    df, label, w = engine.compute_scores(panel or PANEL, DB, top_n=10, as_of=as_of)
    return df, label, w

results = []
from src.selection.engine import PENDING_LABEL
def case(name, expect_label, expect_status, fn):
    try:
        df, label, w = fn()
        if expect_label == "pending": expect_label = PENDING_LABEL
        st = sorted(set(df.get("factor_status", []))) if len(df) else []
        ok = (label == expect_label) and (not expect_status or set(expect_status) == set(st))
        results.append((name, "PASS" if ok else "FAIL", f"label={label} status={st} rows={len(df)}"))
    except Exception as e:
        results.append((name, "FAIL", f"EXC {type(e).__name__}: {e}"))
        traceback.print_exc()

# P1 positive
fresh(); add_val()
case("P1 seven-filter positive", "admitted", ["admitted"], lambda: run())

# N1 factor name mismatch
fresh(); add_val(factor="alpha_other")
case("N1 factor name mismatch", "pending", [], lambda: run())
# N2 is_latest=0
fresh(); add_val(is_latest=0)
case("N2 is_latest=0", "pending", [], lambda: run())
# N3 wrong code
fresh(); add_val(code="TIME_SERIES")
case("N3 code mismatch", "pending", [], lambda: run())
# N4 wrong evaluation_method
fresh(); add_val(evaluation_method="rolling_cross_sectional")
case("N4 eval method mismatch", "pending", [], lambda: run())
# N5 wrong holding_period
fresh(); add_val(holding_period="h20")
case("N5 h20 mismatch", "pending", [], lambda: run())
# N6 wrong level_tag
fresh(); add_val(level_tag="B1_ROLLING")
case("N6 level_tag mismatch", "pending", [], lambda: run())
# N7 window_end NULL
fresh(); add_val(window_end=None)
case("N7 window_end NULL", "pending", [], lambda: run())
# N8 window_end future
fresh(); add_val(window_end="2099-01-01")
case("N8 window_end > as_of", "pending", [], lambda: run())
# N9 empty window_end
fresh(); add_val(window_end="   ")
case("N9 window_end blank", "pending", [], lambda: run())
# N10 as_of None
fresh(); add_val()
case("N10 as_of None", "pending", [], lambda: run(as_of=None))
# N11 as_of unparsable
fresh(); add_val()
case("N11 as_of unparsable", "pending", [], lambda: run(as_of="not-a-date"))
# N12 caveat variants
for txt in ["IC method not calibrated: n=2", "not calibrated", "已校准", "Calibrated_OK", "calibrated_ok; extra"]:
    fresh(caveat=txt); add_val()
    case(f"N12 caveat={txt!r}", "pending", [], lambda: run())
# N13 empty caveat
fresh(caveat=""); add_val()
case("N13 caveat empty", "pending", [], lambda: run())
# N14 no caveat row at all
d = tempfile.mkdtemp(prefix="qa164-"); DB = os.path.join(d, "f.db"); storage.init_schema(DB)
import sqlite3
c = sqlite3.connect(DB); c.execute("INSERT INTO custom_factor_registry(name,expr,ts,holding_period) VALUES('rsi_14','e','x','h5')"); c.commit(); c.close()
add_val()
case("N14 no factor_pool_scale row", "pending", [], lambda: run())
# N15 G1 gates
for nm, ic, rk, exp in [
    ("G1 both below", 0.02, 0.02, "pending"),
    ("G1 ic below only", 0.02, 0.05, "pending"),
    ("G1 rankic below only", 0.05, 0.02, "pending"),
    ("G1 sign mixed (+/-)", -0.05, 0.06, "pending"),
    ("G1 sign mixed (-/+)", 0.05, -0.06, "pending"),
    ("G1 both strongly negative", -0.05, -0.06, "pending"),
    ("G1 exact floors", 0.03, 0.03, "admitted"),
]:
    fresh(); add_val(ic=ic, rankic=rk)
    case(f"{nm} ic={ic} rankic={rk}", exp, ["admitted"] if exp == "admitted" else [], lambda: run())
# N16 passed values must not matter
fresh(); add_val(passed=1, ic=0.01, rankic=0.01)
case("N16 passed=1 but G1 fails", "pending", [], lambda: run())
fresh(); add_val(passed=0)
case("N16 passed=0 but valid", "admitted", ["admitted"], lambda: run())
# N17 registry name not in registry -> not admitted
fresh(registry=("ma_20",)); add_val()
case("N17 registry name mismatch", "pending", [], lambda: run())
# N18 no validation rows at all
fresh()
case("N18 no validation rows", "pending", [], lambda: run())
# N19 null ic/rankic
fresh(); add_val(ic=None)
case("N19 ic NULL", "pending", [], lambda: run())
# N20 no_valid_data: admitted factor but panel value NaN
fresh(); add_val()
case("N20 all-NaN panel", "pending", [],
     lambda: run({"sz.000001": {"rsi_14": float("nan")}}))

# C3 mixed: one code has value, other NaN -> no_valid_data row excluded from selected
fresh(); add_val()
def c3():
    df, label, w = run({"sz.000001": {"rsi_14": 1.5}, "sh.600000": {"rsi_14": float("nan")}})
    return df, label, w
try:
    df, label, w = c3()
    st = sorted(set(df.get("factor_status", []))) if len(df) else []
    sel = set(df["code"]) if len(df) else set()
    print("C3 mixed ->", label, st, "codes:", sel, "cols:", list(df.columns) if len(df) else None)
except Exception as e:
    print("C3 EXC", e)

print("\n=== RESULTS ===")
for n, s, d in results:
    print(f"{s:4} {n:42} {d}")
print(f"\nSUMMARY pass={sum(1 for _,s,_ in results if s=='PASS')} fail={sum(1 for _,s,_ in results if s=='FAIL')}")

# gate checks
fresh(); add_val()
df, label, w = run()
res = {"selected": df.to_dict("records") if len(df) else [], "label": label}
print("\nGATE admitted rows:", generator.gate_and_generate(res))
bad = {"selected": [{"code": "B", "factor_status": "no_valid_data"}], "label": "admitted"}
print("GATE no_valid_data row:", generator.gate_and_generate(bad))
bad2 = {"selected": [{"code": "B"}], "label": "admitted"}
print("GATE missing status key:", generator.gate_and_generate(bad2))
bad3 = {"selected": [{"code": "B", "factor_status": "admitted"}], "label": "pending"}
print("GATE label pending:", generator.gate_and_generate(bad3))
