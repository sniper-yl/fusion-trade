
import sys, json, sqlite3
from pathlib import Path
mode = sys.argv[1]; root = sys.argv[2]
sys.path.insert(0, root)
import os; os.chdir(root)
from src.selection import engine as e
from src.signals.generator import generate_signals
assert Path(e.__file__).resolve().is_relative_to(Path(root).resolve()), e.__file__
PROD = "/home/super/workbuddy/fusion-trade/data/fusiontrader.db"
def ro_get_conn(_):
    c = sqlite3.connect(f"file:{PROD}?mode=ro&immutable=1", uri=True)
    c.row_factory = sqlite3.Row; c.execute("PRAGMA query_only=ON"); return c
e.get_conn = ro_get_conn
d = json.loads(Path("/tmp/sl065-c5-panel.json").read_text())
panel = d["panel"]
if mode == "baseline":
    df, label, weights = e.compute_scores(panel, PROD, top_n=10)
else:
    kw = {"as_of": d["as_of"]} if mode == "patch_asof" else {}
    df, label, weights = e.compute_scores(panel, PROD, top_n=10, **kw)
rows = [] if df is None or len(df)==0 else df.to_dict("records")
print("JSON_OUT=" + json.dumps({"mode": mode, "label": label, "weights": weights, "n_rows": len(rows),
    "sig_n": len(generate_signals(rows)), "rows": rows}, ensure_ascii=False, default=str))
