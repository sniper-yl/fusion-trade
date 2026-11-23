# 执行确认 · DS-DE-008 · V4 registry 修正 + 指纹重取（A 段剩余）

- **对象**：`DS-DE-008`（索引 `#11`，派单 11-09 01:18，用户裁定「A 段立即执行、B 段闸门关」）
- **触发**：PM-035（16:31）实测 V4 未过 → `data_source_registry.stock_daily.cover_start` 被写成 `2010-01-01`（应 `2010-01-04`），`notes` 三处未同步
- **性质**：**仅修正 registry 1 行 + 重取指纹锚点**，不重跑 A1~A3，不触碰 B 段
- **授权**：用户 00:43「执行 A 段剩余（registry 修正 + 指纹重取）」

---

## 一、需执行内容（T1~T3）

### T1 · 修正 `data_source_registry` 1 行（stock_daily）

```sql
UPDATE data_source_registry
SET cover_start = '2010-01-04',
    notes = '2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）'
WHERE name = 'stock_daily';
```

**预期**：`cover_start` 从 `2010-01-01` → `2010-01-04`；`notes` 同步（起点/行数/票数三字段一致）

### T2 · 六步写库（仅此表，幂等）

1. **备份**：`data/backup_de008_v4/`（库 + `data_source_registry` 单表导出）
2. **副本验证**：`backup_de008_v4/replica_verify_de008_v4.db`，单表 `UPDATE` + `PRAGMA table_info` 验证
3. **主库写入**：`PRAGMA busy_timeout=30000`，执行上述 `UPDATE`
4. **前后指纹**：`data/de008_v4/fingerprint_before/after_de008_v4.json`
5. **差异核对**：仅 `data_source_registry` md5 变化，其余 27 表零变化
6. **新锚点**：`data/fingerprint_after_de008_v4.json`（声明基准时点 2026-11-14 00:4x）

### T3 · 同步 `SL-009` 总表与 `数据字典.md` §六 注记

- `SL-009` 总表 `stock_daily` 行 `cover_start` 同步改 `2010-01-04`
- `数据字典.md` §六 `stock_daily` 行尾追加：`〔更正 2026-11-14：cover_start 修正为 2010-01-04，原写 2010-01-01 系 V4 疏漏〕`

---

## 二、验收（V1~V5）

| # | 判据 | 实测要求 |
|---|---|---|
| V1 | registry 修正 | `SELECT cover_start, notes FROM data_source_registry WHERE name='stock_daily';` → `2010-01-04` / 三字段一致 |
| V2 | 指纹仅 registry 变 | `changed: ['data_source_registry'] n_changed: 1` |
| V3 | 新锚点声明时点 | `fingerprint_after_de008_v4.json` 含 `as_of: "2026-11-14T00:4x"` |
| V4 | 零越界 | `stock_daily` / `trade_calendar` / 其余 27 表行数、md5 全等 |
| V5 | SL-009/字典同步 | `SL-009` 总表同步、字典 §六 追加更正注记 |

---

## 三、边界与红线

| 项 | 状态 |
|---|---|
| **不重跑 A1/A2/A3** | ✅ 仅修正 registry 1 行，不扩日线、不重建成分股池 |
| **不触碰 B 段** | ✅ 成分股池重建闸门仍关（待 `DS-AR-008` 裁定 + 历史 ST 源） |
| **不重做 DS-DE-008 六步** | ✅ 仅走一次幂等 UPDATE，前后指纹闭合 |
| **不改 `src/` / `web` / 三本账正文** | ✅ 仅落 `scripts/` 修正脚本、指纹目录 |
| **R11 时序** | 交付 mtime 晚于派单、本确认单 |

---

## 四、执行提示词（给数据工程）

> **只做三件事**：
> 1. `UPDATE data_source_registry SET cover_start='2010-01-04', notes='2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）' WHERE name='stock_daily';`
> 2. 走 DS-DE-008 六步（备份→副本验证→主库写入→前后指纹→差异核对→新锚点），目录 `data/de008_v4/`
> 3. 同步 `SL-009` 总表 + `数据字典.md` §六 注记
> **不碰别的表、不重跑 A1~A3、不开 B 段闸门**。交付件落 `虚拟团队/流转/交付-DS-DE-008-V4修正-数据工程.md`。

---

*PM-181（2026-11-14 00:4x）*