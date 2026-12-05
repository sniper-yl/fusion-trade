# 取证 2 · 入库后各日 source 分布实测（DS-DE-273 · QA-202 C2 补录）

> 对象：`stock_l4_fund_flow_eastmoney`，`trade_date >= '2026-11-28'`，按 (trade_date, source) 分桶
> 日期：2026-12-05 ｜ 补录：DS-DE-273 Task A 项 2

## 实测命令与输出

```python
# 连接：file:data/fusiontrader.db?mode=ro&immutable=1（只读）
SELECT trade_date, source, COUNT(*)
FROM stock_l4_fund_flow_eastmoney
WHERE trade_date >= '2026-11-28'
GROUP BY trade_date, source ORDER BY trade_date, source
```

```
('2026-11-30', 'eastmoney_dc', 5223)
('2026-11-30', 'sina', 5219)
('2026-12-01', 'eastmoney_dc', 5223)
('2026-12-01', 'sina', 5219)
('2026-12-02', 'eastmoney_dc', 5223)
('2026-12-02', 'sina', 5219)
('2026-12-03', 'eastmoney_dc', 5223)
('2026-12-03', 'ths', 5220)
('2026-12-04', 'eastmoney_dc', 5301)
('2026-12-04', 'ths', 5220)
```

## 结论

- 11-30 / 12-01 / 12-02：`sina` 各 **5,219** 行（新浪回补入库，THS 未覆盖，全量写）
- 12-03 / 12-04：`sina` 0 行、`ths` 各 **5,220** 行（THS 已覆盖 → 新浪去重跳过，符合派单 §二.4「新浪仅入库 THS 未覆盖的 code」）
- 与派单 §一.2 期望值**逐日一致** ✅
