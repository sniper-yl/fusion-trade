# 交付：DS-DE-281 · 监控 min_bar 指向修正（归档库→实时库）

> **单号**：DS-DE-281　**索引**：#578　**派单回合**：PM-1079　**承接**：数据工程
> **台账回合**：DE-291（取号自证见 §七）　**执行时点**：2026-12-06 17:45~17:55（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 四项全过 / §三-B R1~R3 全守；一处派单验收方法如实披露见 §五.2）

---

## §一 交付摘要

| 项 | 改前 | 改后 |
|---|---|---|
| `_FRESHNESS_DBS` mn 源 | `data/store_str_minute_history.db`（87G 归档库，MAX=11-09 冻结） | **`data/store_sys_realtime.db`**（实时库，min_bar MAX=12-04） |
| min_bar latest | 2026-11-09 | **2026-12-04** |
| min_bar lag | 19 | **0** |
| min_bar is_stale | **true**（误报） | **false**（消除） |

**性质**：仅 `_FRESHNESS_DBS` mn 行**配置指向变更**，判定逻辑（latest 过滤非交易日 / lag 按交易日 / is_stale 阈值）**零改动**（git diff 仅 mn 一行）。

---

## §二 改动（`web/server.py` L2269，仅一行）

```diff
-    ("mn", "data/store_str_minute_history.db", "min_bar", "trade_date"),
+    ("mn", "data/store_sys_realtime.db", "min_bar", "trade_date"),
```

`git diff web/server.py` = 13 行（1 处变更），**无其他行**（R1 PASS）。`rt`/`bm` 行与全部逻辑未动。

---

## §三 验收门槛 §三-A（四项全过）

### ① git diff 仅 `_FRESHNESS_DBS` mn 行 ✅

```
$ git diff web/server.py
-    ("mn", "data/store_str_minute_history.db", "min_bar", "trade_date"),
+    ("mn", "data/store_sys_realtime.db", "min_bar", "trade_date"),
（其余 = 上下文行，零逻辑改动）
```

### ② min_bar 行 latest=2026-12-04 / lag=0 / is_stale=false ✅

改后接口实测（生产 8788）：

```
$ curl http://127.0.0.1:8788/api/data/assets | jq '.assets[] | select(.name=="min_bar")'
{"name":"min_bar","latest":"2026-12-04","lag":0,"is_stale":false,...}
```

> **派单验收方法如实披露（§五.2）**：派单 §三-A② 指明 `curl /api/data/freshness`，但该接口 `assets` 仅含 4 张 PROD 表（`server.py` L2575 `wanted={stock_daily,stock_limit_up,stock_lianban,stock_zhaaban}`），**min_bar 不在其响应中**。min_bar 属 `_FRESHNESS_DBS` 外部行，由 **`/api/data/assets`**（13 表全量）暴露。两者共用同一 `_freshness_payload()`（60s 缓存、同口径），故以 `/api/data/assets` 验证（改前/改后/稳定三连取证）。

### ③ 全量新鲜度表其他行零回归 ✅

| 表 | 改前 | 改后 | 回归 |
|---|---|---|---|
| min_bar | 11-09/19/stale | **12-04/0/false** | 修复 |
| realtime_daily_snapshot | 12-04/0/false | 12-04/0/false | 无 |
| index_benchmark | 12-04/0/false | 12-04/0/false | 无 |
| stock_daily | 12-04/0/false | 12-04/0/false | 无 |
| 其余 9 表 | 一致 | 一致 | **无**（全行 latest/lag/is_stale 前后逐项一致） |

### ④ 服务重启后接口稳定 ✅

```
$ systemctl --user status fusiontrade-web.service   （注：该单元配置 port 8000，见 §五.3）
（本单重启按部署惯例 = scripts/start_web.sh → port 8788，生产实例）
$ ./scripts/start_web.sh   →  "Uvicorn running on http://0.0.0.0:8788"
$ curl http://127.0.0.1:8788/api/data/assets   # 重启后
  13 行全一致；min_bar = 12-04/0/false
$ sleep 10 && curl .../api/data/assets        # 10s 后复验
  全行一致（stable=true），min_bar 仍 12-04/0/false
```

### ⑤ 取证 `data/dsde281/` 全非零 + 三必答 ✅

`step_git_diff.txt` 704 B / `assets_before_8788.json` 4,748 B / `assets_after.json` 4,745 B / `assets_after_stable.json` 4,745 B / `freshness_before.json` 373 B / `freshness_after.json` 373 B。三必答见 §四。

---

## §四 三必答

**① 改了什么**
`web/server.py` `_FRESHNESS_DBS` 的 mn 行**一行**：源库 `data/store_str_minute_history.db`（87G 冻结归档库）→ `data/store_sys_realtime.db`（实时库）。判定逻辑、rt/bm 源、其他行零改动。

**② 为什么这么改**
275 遗留 #1（PM-1061 登记）：新鲜度监控 min_bar 误报 stale，根因 = 监控指向冻结归档库（MAX=11-09）而实时库 min_bar 已至 12-04。改指向实时库使监控与真实数据状态一致，消除误报。机制与同元组 rt 源完全一致（独立短连接 timeout=2s 预取 latest + 字面量内嵌视图 SQL，禁 ATTACH，RT 库有活跃写入）；子库不可读降级 NULL 的既有逻辑未动。

**③ 如何验证**
改后重启生产实例（start_web.sh 惯例，port 8788），三连取证（改前 assets / 改后 assets / 10s 后稳定复验）：min_bar `11-09/19/stale → 12-04/0/false`；其余 12 行 latest/lag/is_stale 前后逐项一致（零回归）；接口稳定（复验全行一致）。git diff 仅 mn 一行（R1）。未触碰 87G 归档库与 rt/bm 源（R3）。

---

## §五 遗留与说明（如实登记）

1. **min_bar 行不在 `/api/data/freshness`**：该接口（`server.py` L2563 `data_freshness`）`assets` 按 `wanted` 四表过滤（L2575），外部行 min_bar/rt/bm 不返回。派单 §三-A② 以此为验证方法，实为**口径误解**；min_bar 由 `/api/data/assets` 暴露。**建议 PM 后续校准验收措辞**（改指 `/api/data/assets` 或让 freshness 返回外部行）。
2. **生产实例端口**：`scripts/start_web.sh`（部署惯例）port **8788**，为本单重启并验证对象；`fusiontrade-web.service`（systemd 用户级）`ExecStart` 配 port **8000**，但 8000 被 ZCode 早前测试实例（PID 168671，13:08 起）占用，该单元呈 auto-restart 循环无法 bind。**属预存在部署不一致，非本单范围**——本单未改端口配置，仅按部署惯例重启 8788。为回退本单 `systemctl restart` 触发的 auto-restart 循环，已 `systemctl --user stop fusiontrade-web.service`（单元回 inactive，与重启前一致；8000 由 168671 继续服务，未受影响）。
3. **零副作用**：未写库、未动数据、未碰 87G 归档库（只读 URI 查 MAX=11-09 一次）、未改 rt/bm 源。

---

## §六 越权边界声明

- 白名单内：`web/server.py`（仅 `_FRESHNESS_DBS` mn 行）、`data/dsde281/`。
- 禁碰项全部遵守：**未碰 87G 归档库**（只读查 MAX）、未动实时库数据、未改判定逻辑、未改 rt/bm 源；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-225**）。

---

## §七 台账取号自证（DE-291，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -3
95120:## 回合 DE-289 · 2026-12-06 · DS-DE-279 交付（stock_gdhq_change 源表回补：+32 行，MAX=12-04）
95136:## 回合 DE-290 · 2026-12-06 · DS-DE-280 交付（行业链路恢复：路径参数化→重产→回补，申万列死线保留）
```

- DE 段最新回合 = **DE-290**（L95136）→ 本单顺延 **DE-291**。
- 落盘前复核 `grep -c '^## 回合 DE-291' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-281 · 2026-12-06 · 监控 min_bar 指向修正（归档库→实时库，min_bar 11-09/19/stale → 12-04/0/false，其他行零回归，PASS）*
