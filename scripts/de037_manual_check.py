import json, time
from concurrent.futures import ThreadPoolExecutor
import akshare
import csv

# load combos
combos=[]
with open('data/de037/pending_783_final.jsonl',encoding='utf-8') as f:
    for line in f:
        r=json.loads(line)
        combos.append((r['code'],r['trade_date']))
        
# results file
with open('data/de037/no_seat_report.jsonl','w',encoding='utf-8') as out:
    count=0
    for code,date in combos:
        count+=1
        # try 买
        try:
            df_buy = akshare.stock_lhb_stock_detail_em(symbol=code, date=date.replace('-',''), flag='买入')
        except Exception as e:
            df_buy=None
        # 卖
        try:
            df_sell= akshare.stock_lhb_stock_detail_em(symbol=code, date=date.replace('-',''), flag='卖出')
        except Exception as e:
            df_sell=None
        has_buy = isinstance(df_buy, pd.DataFrame) and not df_buy.empty
        has_sell = isinstance(df_sell, pd.DataFrame) and not df_sell.empty
        if not has_buy and not has_sell:
            out.write(json.dumps({'code':code,'trade_date':date,'status':'no_seat'},ensure_ascii=False)+'\n')
        if count%100==0:
            print(f'Checked {count}/{len(combos)}')
print('Done.')
