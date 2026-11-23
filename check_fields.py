import pandas as pd
import glob
import os

base_path = 'data/_tmp/b族补数_20261117/'
files = ['lhb_seat_structure.parquet', 'block_trade_discount.parquet', 
         'private_placement_discount.parquet', 'industry_relative_strength.parquet']

for f in glob.glob(os.path.join(base_path, '*.parquet')):
    df = pd.read_parquet(f)
    fname = os.path.basename(f)
    print(f'=== {fname} ===')
    print(f'  Rows: {len(df):,}')
    print(f'  Columns: {list(df.columns)}')
    print(f'  Sample trade_date: {df["trade_date"].head(3).tolist() if "trade_date" in df.columns else "NO trade_date"}')
    if 'as_of' in df.columns:
        print(f'  as_of sample: {df["as_of"].head(3).tolist()}')
    if 'source' in df.columns:
        print(f'  source sample: {df["source"].head(3).tolist()}')
    if 'code' in df.columns:
        print(f'  code sample: {df["code"].head(3).tolist()}')
    print()