# 派单：DS-DE-281 · 监控 min_bar 指向修正（归档库→实时库）

> **单号**：DS-DE-281　**索引**：#578　**台账回合**：PM-1079
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（275 遗留 #1 兑现：新鲜度监控 min_bar 误报修正）
> **优先级**：P1

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DE-281 非白名单（pre_dispatch EXIT=0）
- [x] 索引实行已读：#578 原不存在；无同主题在办单
- [x] 台账最新回合已读：PM-1078；事实=server.py:2269 `_FRESHNESS_DBS` mn 源指向 `data/store_str_minute_history.db`（87G 归档库 MAX=11-09 冻结）；实时库 `store_sys_realtime.db` min_bar MAX=**12-04**（最新交易日）
- [x] 三源一致性确认：一致

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-06**

---

## §一 任务目标

**改 `web/server.py` `_FRESHNESS_DBS` 的 mn 源**：从 `data/store_str_minute_history.db`（冻结归档库，MAX=11-09）改为 **`data/store_sys_realtime.db`**（实时库，min_bar MAX=12-04 已达标）。

- **机制**：与同元组 rt 源完全一致——独立短连接（timeout=2s）预取 latest 后字面量内嵌视图 SQL，**禁 ATTACH**（RT 库有活跃写入/hot journal，attach 实测 20s+）；子库不可读时该行降级 NULL（既有逻辑不变）
- **性质**：仅配置指向变更，**不改任何判定逻辑**（latest 过滤非交易日、lag 按交易日、is_stale 阈值逻辑原样）
- **验证**：改后 `/api/data/freshness` 的 min_bar 行 latest=12-04、lag=0、is_stale=false（贴接口响应）

## §二 前两次漏洞 → 本单针对性硬化

- 275 教训：min_bar「误报 stale」系监控指向冻结库——**改指向后须实测接口响应**，禁只看配置行
- 分钟库铁律：87G 归档库**不碰**（本单只改指向，不读写归档库）

## §三 验收门槛

### §三-A 正向门槛
- [ ] git diff 仅 `_FRESHNESS_DBS` mn 行一行变更（禁动其他逻辑/其他源）
- [ ] `curl /api/data/freshness` 后 min_bar 行：latest=**2026-12-04**、lag=**0**、is_stale=**false**（贴原样响应）
- [ ] 全量新鲜度表其他行**零回归**（stock_daily 等 lag 不变，对比改前响应）
- [ ] 服务重启/reload 后接口稳定（贴重启后验证）
- [ ] 取证 `data/dsde281/`（改前改后响应对照）全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 顺手改 is_stale 阈值/lag 计算逻辑 | 判 FAIL（本单仅指向变更） |
| R2 | 改指向后 min_bar 仍报 stale/lag 异常 | 判 FAIL（实测未通过） |
| R3 | 触碰 87G 归档库/其他监控源 | 判 FAIL（铁律/越权） |

## §四 结论分档

PASS / FAIL。

## §五 执行约束

- ❌ 分钟库铁律不碰；禁 ATTACH；禁改判定逻辑；禁动其他数据源指向
- ❌ 改后须服务重启验证（systemctl restart fusiontrader-web 或按部署惯例）

## §六 交付物与取证

- `交付-DS-DE-281-监控min_bar指向修正-数据工程.md`（首行「# 交付：DS-DE-281」，三必答）
- 取证 `data/dsde281/`
- 台账取号：**回合 DE-291**（DE 段水位 DE-290 已用；落盘前 grep 自证）

## §七 零越权边界

- 白名单：`web/server.py`（仅 `_FRESHNESS_DBS` mn 行）、`data/dsde281/`
- 禁碰：87G 归档库、实时库数据写入、判定逻辑、其他源

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（判据口径变更，预取 **DS-QA-225**）→ 结案评审 → 结案 → git。

## §九 依据

- 275 遗留 #1（PM-1061 登记：监控 min_bar 指向归档库误报 stale）+ 用户 2026-12-06 点名立单
- 实测：server.py:2269 指向归档库；实时库 min_bar MAX=12-04

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）
### ② 预取编号：结案 **PM-1080**｜锁定 2026-12-06
### ③ 结案判据
- [ ] §三-A 四项全 ☑（含接口实测 min_bar=12-04/lag=0/is_stale=false）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-225）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/server.py | 修改（仅 mn 行） |
| 2 | 虚拟团队/流转/交付-DS-DE-281-*.md | 新增 |

---

*PM 派单 · 2026-12-06 · DS-DE-281 · #578*
