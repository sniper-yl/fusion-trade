"""S3 选股 + 信号流水线入口。用法: python -m src.selection.pipeline --codes sh.600000 sz.000001 [--as-of 20261126]
"""
import os, sys, argparse, sqlite3
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.selection.engine import run as selection_run, UNVERIFIED_TEXT
from src.signals.generator import gate_and_generate, persist as persist_signals


def _derive_as_of(db_path):
    """从 universe_snapshot 取最新调仓日作 as_of（只读、不判合规）。

    缺列 / 空表 / 取不到 → None（fail-closed，不用 today 兜底、不造数）。
    """
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only=ON")
        try:
            row = conn.execute(
                "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1"
            ).fetchone()
            return row[0] if row and row[0] else None
        except sqlite3.OperationalError:
            return None
        finally:
            conn.close()
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*", default=["sh.600000", "sz.000001"])
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--as-of", default=None, help="选股基准日（YYYYMMDD）；缺省 fail-closed 不产出信号")
    args = ap.parse_args()

    as_of = args.as_of or _derive_as_of(args.db)
    if not as_of:
        print("as_of: 缺失（--as-of 未给且 universe_snapshot 无 rebalance_date）"
              "→ fail-closed，不写 signals / selection_results")

    res = selection_run(args.codes, db_path=args.db, top_n=args.top_n, as_of=as_of)

    # 写库门禁（SL-AR-043 §3.2/§3.3）：仅 label=="admitted" 且每个 selected 行
    # factor_status=="admitted" 才 generate_signals / persist_signals；否则 0 行 signals。
    rows = res.get("selected") or []
    sigs = gate_and_generate(res)
    if sigs:
        persist_signals(sigs, db_path=args.db)

    print("verification_status:", UNVERIFIED_TEXT)
    print("batch:", res.get("batch"))
    print("label:", res.get("label"))
    print("weights:", res.get("weights"))
    for r in rows:
        print(f"  rank={r['rank']} code={r['code']} score={r['score']:.4f} "
              f"factor_status={r.get('factor_status')}")
    print("--- signals ---")
    for s in sigs:
        print(f"  {s['code']} {s['signal_type']} conf={s['confidence']:.2f} pos={s['position_suggestion']:.2f}")


if __name__ == "__main__":
    main()
