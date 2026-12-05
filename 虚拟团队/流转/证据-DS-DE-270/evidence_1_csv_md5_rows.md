# 取证 1 · 新浪 CSV md5 + 行数（DS-DE-273 · QA-202 C2 补录）

> 对象：`data/fundflow_backfill/fundflow_sina_1130_1204.csv`
> 日期：2026-12-05 ｜ 补录：DS-DE-273 Task A 项 1

## 实测命令与输出

```bash
$ md5sum data/fundflow_backfill/fundflow_sina_1130_1204.csv
4f2d4be56a8acddec1e63674bae61b00  data/fundflow_backfill/fundflow_sina_1130_1204.csv

$ wc -l data/fundflow_backfill/fundflow_sina_1130_1204.csv
26096 data/fundflow_backfill/fundflow_sina_1130_1204.csv
```

## 结论

- md5 = `4f2d4be56a8acddec1e63674bae61b00`（与派单 §一.1 指定值**一致** ✅）
- 文件总行 26,096 = 表头 1 行 + 数据行 **26,095**（与派单指定 26,095 **一致** ✅）

## 表头（首行）

```
code,opendate,netamount,r0_net,r1_net,r2_net,r3_net,trade,changeratio,turnover,ratioamount
```
