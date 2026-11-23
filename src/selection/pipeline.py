"""S3 选股 + 信号流水线入口。用法: python -m src.selection.pipeline --codes sh.600000 sz.000001"""
import os, sys, argparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.selection.engine import run as selection_run
from src.signals.generator import generate_signals, persist as persist_signals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*", default=["sh.600000", "sz.000001"])
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--db", default="data/fusiontrader.db")
    args = ap.parse_args()
    res = selection_run(args.codes, db_path=args.db, top_n=args.top_n)
    sigs = generate_signals(res["selected"])
    persist_signals(sigs, db_path=args.db)
    print("batch:", res["batch"])
    print("label:", res["label"])
    print("weights:", res["weights"])
    print("--- selection ---")
    for r in res["selected"]:
        print(f"  rank={r['rank']} code={r['code']} score={r['score']:.4f}")
    print("--- signals ---")
    for s in sigs:
        print(f"  {s['code']} {s['signal_type']} conf={s['confidence']:.2f} pos={s['position_suggestion']:.2f}")


if __name__ == "__main__":
    main()
