# 粗评：DS-DE-259 · stock_daily trade_date 索引建设（UI 性能 P1）

- 产出方：PM（项目经理·兼产品）
- 粗评对象：`交付-DS-DE-259-stock_daily索引建设-UI性能P1修复-数据工程.md`（2026-12-03 13:28，PM-945 派单）
- **本件为「PM 自查，非独立复核」**：PM 独立复算，不采信为独立结论。

## 一、受理检查

| 项 | 结果 |
|---|---|
| 交付件首行 | ✅「# 交付：DS-DE-259 · stock_daily trade_date 索引建设」——非拷贝派单 |
| 三必答 | ✅ 三项齐全 |
| 取证目录 | ✅ `data/dsde259/` 9 件全非零（含 4.1GB 备份） |
| mtime 时序 | ✅ 交付 13:28:47 > 派单 13:15（窗口合规：13:15~13:28 在 09:00~16:00 内，避链窗口） |

## 二、PM 独立复算（只读 mode=ro，16:2x 实测）

| # | 验证项 | 交付声明 | PM 复算实测 | 结论 |
|---|---|---|---|---|
| E1 | 索引在位 | idx_stock_daily_trade_date | `sqlite_master` 查得（与 PK autoindex 并存） | ✅ |
| E2 | COUNT 不变 | 14,285,324 | `count(*)=14285324` | ✅ |
| E3 | EXPLAIN 走索引 | SCAN→USING INDEX | MAX=`SEARCH … USING COVERING INDEX idx_stock_daily_trade_date`；SUM=`SEARCH … USING INDEX … (trade_date=?)` | ✅ |
| E4 | DB 层计时 | MAX 1.6s→？ / SUM 2.1s→？ | **MAX 0.000s / SUM 0.003s**（≈700 倍） | ✅ |
| E5 | **端到端 GD-004** | breadth ≤2s | **breadth 0.218s**（原 4.2~5.0s）；selection 0.053s（原 1.9）；signals 0.0085s（原 1.4）；panorama 0.133s（原 1.6）；account 0.010s（原 2.0） | ✅ **全线达标** |
| E6 | guard | EXIT=0 | `EXIT=0` | ✅ |
| E7 | DDL 白名单 | 仅 CREATE INDEX + ANALYZE | 索引清单仅 +1 条（无其他新索引/DDL） | ✅ 声明可信 |

## 三、粗评结论

**PASS（超预期）**。GD-004 修复实测：breadth 从 4.2~5.0s 降至 **0.218s**，全部 5 个贴线端点降 1~2 个数量级，DB 层 MAX/SUM 从秒级降至毫秒级；COUNT 不变、guard EXIT=0、DDL 白名单遵守、窗口合规（13:15~13:28 避链）。

**R11 判定（公共条款§四）**：写库变更（CREATE INDEX 生产库）→ **必派独立复核**。取 **DS-QA-189**（任务号水位 188+1；台账回合 QA-190 起取——QA-188/189 双轨已被占用）。

**R11 重点**：索引对写库性能的影响（INSERT stock_daily 增量维护索引开销）+ 备份件完整性 + 端到端计时可复现性。

*PM 自查，非独立复核 · 2026-12-03 · PM-947*
