# 取证 3 · 去重脚本逻辑摘录（DS-DE-273 · QA-202 C2 补录）

> 对象：`scripts/dsde270_sina_csv_ingest.py`（新浪 CSV 回补入库脚本）
> 日期：2026-12-05 ｜ 补录：DS-DE-273 Task A 项 3
> 口径：派单 §二.4「按 PK 去重，新浪仅入库 THS 未覆盖的 code，两源并存」

## 逻辑摘录（行号引 `scripts/dsde270_sina_csv_ingest.py`）

### 1. 各日 THS 已覆盖 code 集合（去重依据）· L129-133

```python
ths_covered = {}
for d in ALL_DATES:
    ths_covered[d] = {c for (c,) in con.execute(
        f"SELECT code FROM {TABLE} WHERE trade_date=? AND source='ths'", (d,))}
```

### 2. 去重判定：THS 已覆盖 → skip · L135-142

```python
# 12-03/12-04 已有 THS 行 → 新浪仅写 THS 未覆盖的 code；11-30/12-01/12-02 全写
to_write, skipped_dup = [], 0
for r in rows:
    d = r["trade_date"]
    if r["code"] in ths_covered.get(d, set()):
        skipped_dup += 1
        continue
    to_write.append(r)
```

### 3. 落库不覆盖既有行：ON CONFLICT DO NOTHING · L144-157

```python
ins = (f"INSERT INTO {TABLE} (...) VALUES (...) "
       f"ON CONFLICT(code,trade_date) DO NOTHING")
# DO NOTHING：已有行（含 ths/东财/旧 sina）一律不覆盖，只补新 PK → THS 零改动
```

### 4. 结果自证打印 · L172-174

```python
print(f"\n写入 sina 行 {len(to_write)}，去重跳过 {skipped_dup}（THS 已覆盖 code）")
print(f"东财既有行 md5 零改动：{emd5_before[:12]}→{emd5_after[:12]} "
      f"{'✅ 一致' if emd5_before==emd5_after else '❌ 变动!'}")
```

## 要点（与派单 §一.3 对应）

1. **去重键**：`(code, trade_date)`；依据为当日 `source='ths'` 已覆盖的 code 集合。
2. **语义**：THS 优先（已覆盖则新浪不写，保留 THS）；未覆盖则新浪以 `source='sina'` 写入并存。
3. **零改动铁律**：`ON CONFLICT DO NOTHING` 保证既有行（ths / eastmoney_dc / 旧 sina）一律不被覆盖，只补新 PK。
