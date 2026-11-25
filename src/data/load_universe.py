"""P1-3 universe 装载 CLI。

用法：
  python -m src.data.load_universe calendar
  python -m src.data.load_universe daily [--limit N] [--only-missing]
  python -m src.data.load_universe adjfactor        # 后台
  python -m src.data.load_universe meta             # 后台
  python -m src.data.load_universe share            # 后台
  python -m src.data.load_universe mv
  python -m src.data.load_universe snapshot
  python -m src.data.load_universe all              # 顺序跑 calendar→daily→meta→share→mv→snapshot
"""
import os
import sys
import argparse
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.data import universe_etl as etl
from src.data import storage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", help="calendar|daily|adjfactor|meta|st_history|share|mv|snapshot|all")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only-missing", action="store_true")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--shard-i", type=int, default=0, help="分片序号（0-based）")
    ap.add_argument("--shard-n", type=int, default=1, help="分片总数")
    ap.add_argument("--db", default=etl.DB_PATH)
    args = ap.parse_args()

    storage.init_schema(args.db)

    if args.task == "calendar":
        n = etl.stage_calendar(args.db)
        print(f"calendar: {n} trading days inserted")
    elif args.task == "daily":
        codes = etl.get_authoritative_a_list()
        if args.limit:
            codes = codes[:args.limit]
        r = etl.stage_daily(args.db, codes, resume=not args.no_resume,
                            only_missing=args.only_missing)
        print("daily:", r)
    elif args.task == "adjfactor":
        r = etl.stage_daily_adjfactor(args.db, resume=not args.no_resume)
        print("adjfactor:", r)
    elif args.task == "meta":
        r = etl.stage_meta(args.db, resume=not args.no_resume,
                           only_missing=args.only_missing)
        print("meta:", r)
    elif args.task == "st_history":
        shard = (args.shard_i, args.shard_n) if args.shard_n > 1 else None
        r = etl.stage_st_history(args.db, resume=not args.no_resume,
                                 only_missing=args.only_missing, shard=shard)
        print("st_history:", r)
    elif args.task == "share":
        r = etl.stage_share(args.db, resume=not args.no_resume,
                            only_missing=args.only_missing)
        print("share:", r)
    elif args.task == "mv":
        r = etl.stage_market_cap(args.db)
        print("mv:", r)
    elif args.task == "snapshot":
        r, st_unknown_total = etl.stage_snapshot(args.db)
        print("snapshot periods:")
        for d, n in r:
            print(f"  {d}: included={n}")
        print("st_unknown_total:", st_unknown_total)
    elif args.task == "all":
        etl.stage_calendar(args.db)
        codes = etl.get_authoritative_a_list()
        etl.stage_daily(args.db, codes, resume=not args.no_resume)
        etl.stage_meta(args.db, resume=not args.no_resume)
        etl.stage_st_history(args.db, resume=not args.no_resume)
        etl.stage_share(args.db, resume=not args.no_resume)
        etl.stage_market_cap(args.db)
        r, st_unknown_total = etl.stage_snapshot(args.db)
        print("snapshot periods:", r)
        print("st_unknown_total:", st_unknown_total)
    else:
        print("unknown task", args.task)


if __name__ == "__main__":
    main()
