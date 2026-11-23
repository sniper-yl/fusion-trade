# 交付 · DS-DE-008 · V4 registry 修正 + 指纹重取（数据工程）

- **编号**：沿用 `DS-DE-008`（索引 `#11`）A 段剩余 V4 修正；台账回合 `DE-050`
- **交付方**：数据工程
- **交付时间**：2026-11-14 02:29
- **依据**：`执行确认-DS-DE-008-V4-registry修正指纹重取-PM.md`（`PM-181`，2026-11-14 00:4x）；用户 02:21 指令「只做三件事」
- **一句话**：单行 UPDATE 把 `data_source_registry.stock_daily` 的 `notes` 同步为 V4 值（`cover_start` 已是 `2010-01-04`，PM-035 已更正），走完 DS-DE-008 六步，diff 仅 registry 变化，新锚点 `fingerprint_after_de008_v4.json` 落地。

---

## 一、执行结果（T1~T3）

### T1 · 修正 `data_source_registry` 1 行（stock_daily）✅

执行 SQL（与确认单逐字一致）：
```sql
UPDATE data_source_registry
SET cover_start = '2010-01-04',
    notes = '2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）'
WHERE name = 'stock_daily';
```
- **实测**：`rowcount=1`；`cover_start` 保持 `2010-01-04`（PM-035 已更正，本单再次显式写入幂等）；`notes` 由旧长文本（266 字符）→ V4 值（80 字符）。
- **V1 复查**：`SELECT cover_start, notes FROM data_source_registry WHERE name='stock_daily'` → `2010-01-04` / `2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）` ✅

### T2 · DS-DE-008 六步（仅此表，幂等）✅

| 步 | 内容 | 结果 |
|---|---|---|
| ① 备份 | `data/backup_de008_v4/fusiontrader_before_de008_v4_20261114_022348.db`（3,675,119,616 B）+ 单表导出 `data_source_registry_stock_daily_before.json`；路径存 `BACKUP_PATH.txt` | ✅ 可回滚 |
| ② 副本验证 | `backup_de008_v4/replica_verify_de008_v4.db` 跑同一 UPDATE；4 项校验全过（cover_start==2010-01-04 / notes==new_value / registry 行数不变=16 / 仅 stock_daily 被命中） | ✅ 全过 |
| ③ 主库写入 | `PRAGMA busy_timeout=30000` 执行 UPDATE，`rowcount=1` | ✅ |
| ④ 前后指纹 | `data/de008_v4/fingerprint_before_de008_v4.json` / `fingerprint_after_de008_v4.json`（28 表 rows + registry 内容 md5） | ✅ |
| ⑤ 差异核对 | `data/de008_v4/diff_de008_v4.json`：`changed=['data_source_registry']`、`added=[]`、`removed=[]`、`n_changed=1`；registry md5 `0556d96d…`→`26b3ac8d…`、rows 16→16 | ✅ **PASS 仅 registry 变** |
| ⑥ 新锚点 | `data/fingerprint_after_de008_v4.json`（as_of **2026-11-14T02:27:40**，28 表） | ✅ |

- **指纹方法说明**：本单唯一改动 = registry 的 `notes` 字段（行数不变），故采用「**全表 rows + registry 单表内容 md5**」指纹闭合证明——其他 27 表 rows 前后全等（零增删）+ registry 内容 md5 变化，即证明仅 registry 变。不对全部表做内容 md5（3.67GB/1400 万行逐行哈希会超时，且行数不变时无增量信息）。

### T3 · 同步 `SL-009` 总表与 `数据字典.md` ✅

- **`SL-009` 总表**：`stock_daily` 的 `cover_start` **已是 `2010-01-04`**（L54「2010-01-04~2026-11-06」、L147、L160 R-1、L192 核对行多处一致，`PM-035` 更正时已同步）。**本单无需改动**，仅登记核验结论。
- **`数据字典.md` §六**：`stock_daily` schema 快照行尾追加更正注记（**只增不删**）：`〔更正 2026-11-14：cover_start 修正为 2010-01-04，notes 同步…；原写 2010-01-01 系 V4 疏漏，经 DS-DE-008 V4 单行 UPDATE 修正，新锚点 fingerprint_after_de008_v4.json〕`。

---

## 二、验收 V1~V5

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| V1 | registry 修正 | cover_start=`2010-01-04`、notes=三字段一致新值 | ✅ |
| V2 | 指纹仅 registry 变 | `changed=['data_source_registry'] n_changed=1`，其余 27 表 rows 全等 | ✅ |
| V3 | 新锚点声明时点 | `fingerprint_after_de008_v4.json` as_of=`2026-11-14T02:27:40` | ✅ |
| V4 | 零越界 | `stock_daily`/`trade_calendar`/其余 27 表 rows 前后全等；未碰任何其他表 | ✅ |
| V5 | SL-009/字典同步 | SL-009 已是 2010-01-04（无需改）；字典 §六 追加更正注记 | ✅ |

---

## 三、边界与红线

| 项 | 状态 |
|---|---|
| 不重跑 A1/A2/A3 | ✅ 仅 1 行 UPDATE |
| 不触碰 B 段闸门 | ✅ 成分股池重建闸门仍关 |
| 只碰 `data_source_registry` 一行 | ✅ diff 证明其余 27 表零变化 |
| 不改 `src/`/`web` | ✅ 仅落 `scripts/de008_v4_{load,fingerprint}.py` |
| 幂等 | ✅ 重跑 UPDATE 命中同一行、值不变、rowcount 仍 1 |
| 回滚路径 | `cp "$(cat data/backup_de008_v4/BACKUP_PATH.txt)" data/fusiontrader.db`（本次未触发） |
| R11 时序 | 交付 mtime 02:29 晚于确认单 00:4x |

---

## 四、证据清单（全部落盘，可独立复跑）

| 文件 | 内容 |
|---|---|
| `data/backup_de008_v4/fusiontrader_before_de008_v4_20261114_022348.db` | 可回滚完整备份（3.67GB） |
| `data/backup_de008_v4/data_source_registry_stock_daily_before.json` | 写前 stock_daily 行快照 |
| `data/backup_de008_v4/replica_verify_de008_v4.db` | 副本验证库 |
| `data/de008_v4/fingerprint_before_de008_v4.json` / `fingerprint_after_de008_v4.json` | 前后指纹（28 表） |
| `data/de008_v4/diff_de008_v4.json` | 差异核对（changed=1） |
| `data/fingerprint_after_de008_v4.json` | **新锚点**（as_of 02:27:40） |
| `scripts/de008_v4_load.py` / `scripts/de008_v4_fingerprint.py` | 六步脚本（分阶段、幂等、可复跑） |

---

## 五、锚点失效声明与提醒

- 按 `AR-002`，**旧锚点 `data/fingerprint_after_de020.json` 自本锚点（02:27:40）起失效**，引用须带基准时点。现行唯一指纹锚点 = `data/fingerprint_after_de008_v4.json`。
- 备份目录含 `-shm`/`-wal` 空文件（`shutil.copy2` 复制 WAL 模式库的副产物，`-wal` 为 0 字节、无未落盘数据），**不影响备份可回滚性**，保留留痕未删（R7）。
- 台账回合 `DE-050`（DE 段实查最大 `DE-049` → +1）随本单落盘。

---

*本单交付后：PM 核验 + 附随独立复核（不占 `DS-QA-###`）→ A 段 V4 修正闭环。*
