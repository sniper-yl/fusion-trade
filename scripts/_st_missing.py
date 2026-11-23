"""打印 st_history 还差多少只「有行情」的代码（供分片执行器判断是否收工）。"""
import sqlite3

con = sqlite3.connect('data/fusiontrader.db', timeout=30)
have = {r[0] for r in con.execute('select distinct code from stock_st_history')}
daily = {r[0] for r in con.execute('select distinct code from stock_daily')}
lines = open('data/.a_list_cache.txt', encoding='utf-8').read().splitlines()
allc = {l.split('\t')[0] for l in lines if l.strip()}
print(len((allc & daily) - have))
