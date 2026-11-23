# 交付 · DS-DE-107 · DA-SYS-05 解锁改名落库（数据工程·系统线）

> **线别**：系统线（DA-SYS-05 `line_ownership=system`，系统线派单权归 PM）
> **性质**：重派单——守门人 SL-189 已裁定解锁+改名，本单按系统线派单流程发给数据工程执行（原单 `派单-DS-DE-106` 由守门人越权派发，已作废移交 PM 重派，台账 SL-194）
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 14:45
> **依据**：`裁定-SL-189` §四（解锁+改名裁定）；`派单-DS-DE-107` §二（改动内容表格）；台账 SL-189/SL-194；`裁定-DS-AR-042` §4.2/§4.4/§零

---

## 一、执行前核实（派单前 PM 只读确认）

| 字段 | 改前实测 | SL-189 §四 旧值 | 一致性 |
|---|---|---|---|
| status | lock | lock | ✅ |
| health | lock | lock | ✅ |
| name | 盘中延迟基线 | 盘中延迟基线 | ✅ |
| source | probe_script | probe_script | ✅ |
| as_of | None | None | ✅ |
| asof_required | false | false | ✅ |
| last_verified | 2026-11-09 | 2026-11-09 | ✅ |

**结论**：改前实测与裁定旧值逐项一致，**尚未落库**，确为待执行。

---

## 二、改动内容（按派单 §二 表格逐字段执行）

| 字段 | 旧值 | 新值 | 备注 |
|---|---|---|---|
| status | lock | **active** | 解锁 |
| health | lock | **ok** |  |
| name | 盘中延迟基线 | **盘中数据新鲜度基线** | 改名 |
| source | probe_script | **mcp_platform_probe** | 标注平台探针 |
| as_of | None | **query_time** | 平台打点时刻 |
| asof_required | false | **true** | 必须提供 as-of |
| last_verified | 2026-11-09 | **2026-11-20** | 落库日 |
| verify_method | probe | probe | 标注平台口径（anchor.note） |

**改名禁写校验**：name/文案无「交易所级」「延迟基线」字样 ✅（`裁定-DS-AR-042` §4.2 标注规范绑定：口径红线＝`wallclock_delta_s` 衡量「平台响应延迟·数据新鲜度」，**非交易所 tick 级延迟**）。

---

## 三、字节级 diff 验证

| 校验项 | 实测 | 判定 |
|---|---|---|
| 变化条目索引（结构化比对全 59 条） | **严格 `[31]`**（DA-SYS-05） | ✅ |
| 其余 58 条资产条目 | 字节未变 | ✅ 零改动 |
| 文件行数 | 1185 → 1186（anchor.note 单行变多行） | ✅ 非额外条目 |
| 台账 md5 | 改前 `75f66db76d83737c575cdb98f2f728ff` → 改后 `39c4fd25ca9bd544d1ba3e8166e9ca97` | 留痕 |
| 备份路径 | `data/dsde107/资产台账_backup_dsde107_20261120_144444.json` | md5=`75f66db76d83737c575cdb98f2f728ff` |
| diff 留痕 | `data/dsde107/diff_dsde107_20261120_144520.json` | 含改前改后完整对照 |

**unified diff 摘要**：
```diff
-   "name": "盘中延迟基线",
+   "name": "盘中数据新鲜度基线",
-   "status": "lock",
-   "source": "probe_script",
+   "status": "active",
+   "source": "mcp_platform_probe",
-   "asof_required": false,
-   "anchor": {
-    "kind": "none",
-    "note": "非交易日结论无效"
-   },
-   "last_verified": "2026-11-09",
-   "verify_method": "probe",
-   "health": "lock"
+   "asof_required": true,
+   "anchor": {
+    "kind": "none",
+    "note": "平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟"
+   },
+   "last_verified": "2026-11-20",
+   "verify_method": "probe",
+   "health": "ok",
+   "as_of": "query_time"
```

---

## 四、DA-SYS-05 改后完整条目（idx31）

```json
{
  "data_id": "DA-SYS-05",
  "name": "盘中数据新鲜度基线",
  "category": "实时",
  "line_ownership": "system",
  "status": "active",
  "source": "mcp_platform_probe",
  "register_no": "DATA-027",
  "asof_required": true,
  "anchor": {
    "kind": "none",
    "note": "平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟"
  },
  "last_verified": "2026-11-20",
  "verify_method": "probe",
  "health": "ok",
  "as_of": "query_time"
}
```

---

## 五、零越权 / 边界声明

- **仅改 DA-SYS-05 一条（idx31）**：其余 58 条资产条目字节零改动（结构化比对 + 字节级 diff 均确认）。
- **不写生产库业务表**：仅改资产台账 JSON（`data/底座-数据资产台账.json`），stock_daily / daily_market_cap / registry 等业务表零涉及。
- **不改 src/、不改 registry 业务逻辑**：仅更新资产台账元数据。
- **不判 gate、不触 OOS、不涉策略线因子**。
- **不起子代理**：全程单会话执行。
- **改名合规**：name/文案无「交易所级」「延迟基线」字样 ✅；anchor.note 明确标注「平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟」（`裁定-DS-AR-042` §4.2 标注规范绑定）。
- **不创建/修改 `复核报告-*.md`**（R11）：本单为工程落库，复核归测试/质量独立会话。

---

## 六、留痕清单

| 项 | 路径 / 值 |
|---|---|
| 资产台账备份 | `data/dsde107/资产台账_backup_dsde107_20261120_144444.json` |
| 备份 md5（=改前） | `75f66db76d83737c575cdb98f2f728ff` |
| 改后 md5 | `39c4fd25ca9bd544d1ba3e8166e9ca97` |
| diff 留痕 JSON | `data/dsde107/diff_dsde107_20261120_144520.json` |
| 落库脚本 | `scripts/dsde107_dasys05_unlock_rename.py`（dry-run→apply，含变化范围断言 + 禁写字样校验） |

---

## 七、验收对账（派单 §四 逐项）

| # | 验收项 | 实测 | 判定 |
|---|---|---|---|
| 1 | DA-SYS-05 `status=active` `health=ok` | ✅ | ✅ |
| 2 | `name/source/as_of/asof_required` 四项与派单表格一致 | ✅ | ✅ |
| 3 | 其余资产条目 diff 零变化（逐条核对） | 变化索引仅 `[31]` | ✅ |
| 4 | name/文案无「延迟基线」「交易所级」字样 | ✅ | ✅ |
| 5 | 备份 + diff + md5 留痕齐全 | ✅ | ✅ |

---

## 八、依据链

- `裁定-SL-189` §四（解锁+改名裁定：status→active、health→ok、name→盘中数据新鲜度基线、source→mcp_platform_probe、as_of→query_time、asof_required→true、last_verified→2026-11-20）；
- `派单-DS-DE-107` §二（改动内容表格）；
- 台账 SL-189（裁定）/ SL-194（越权自纠·移交 PM 重派）；
- `裁定-DS-AR-042` §4.2/§4.4/§零（改名四项/标注规范/口径红线）；
- `data/底座-数据资产台账.json` DA-SYS-05 现状（idx31）；
- `04-协议格式.md` §0（系统线派单权归 PM）；
- `01-红线与约束.md` R2/R6/R11。