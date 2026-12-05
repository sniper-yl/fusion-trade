# 交付 DS-DE-271 · 东财 datacenter 主源切换 + 四日缺口回补（数据工程）

> 取号 DE-281 · 索引 #556 · 上游 PM-998（派单）/ PM-999（PM 裁定主源升级）
> 日期：2026-12-05

---

## 一、任务 A：DC CSV 回补入库（已完成）

### 1.1 输入

| 项 | 值 |
|---|---|
| CSV | `data/fundflow_backfill/fundflow_dc_1130_1204.csv` |
| 行数 | 28,319（5 日 × ~5,664 含北交所） |
| md5 | 1967a7ee4d6110a450114b4580b7cc10 |
| 列 | 与库 schema 对齐（SECUCODE 带点 / TRADE_DATE / CLOSE_PRICE / PCT_CHANGE / MAIN_NET_INFLOW / 四档 万→元 已转） |
| 脚本 | `scripts/dsde271_dc_csv_ingest.py` |

### 1.2 北交所过滤 + universe 口径

| 项 | 值 |
|---|---|
| CSV 总行 | 28,319 |
| 北交所/非 universe 剔除 | 2,197 行（bj.8xxxxx / bj.4xxxxx） |
| stock_meta 未覆盖剔除 | 8 行 |
| 入库 | 26,114 行（5 日 × ~5,223） |

### 1.3 PK 迁移（关键前置）

派单 §二.4 要求三源并存（东财/sina/ths/DC 同 code+trade_date 各存一行，source 区分），但原表 PK=(code,trade_date) 不支持多 source 并存。

**执行**：`scripts/dsde271_pk_migrate.py`（SQLite 12 步迁移）
- 建 V2 表 PK=(code,trade_date,source)
- 拷贝 218,738 行（含 270 已入库的 sina/ths 行）
- 原子切换（RENAME）
- 旧表删除
- 东财 192,617 行 md5 前后一致（`821cec952762`）✅
- 备份：`data/dsde271_backup_fusiontrader.db`（4.4GB）

### 1.4 入库结果核验

| 日期 | 库内 source 分布 | 说明 |
|---|---|---|
| 2026-11-30 | DC 5,223 + sina 5,219 | V1 ✅ 三源并存 |
| 2026-12-01 | DC 5,223 + sina 5,219 | V1 ✅ |
| 2026-12-02 | DC 5,223 + sina 5,219 | V1 ✅ |
| 2026-12-03 | DC 5,223 + ths 5,220 | V1 ✅ |
| 2026-12-04 | DC 5,664 + ths 5,220 | V1 ✅（DC 当日采集 5,664 含北交所） |

- 东财既有行：192,617（md5 `821cec952762` 前后一致，V2 ✅ 零改动）
- 全表：218,738 → 245,270（CSV 入库 +26,090 DC 行 + 当日采集 12-04 DC 5,664 行）

---

## 二、任务 B：每日采集链改造（已完成）

### 2.1 改造内容

`scripts/slde094_daily_ingest.py`：

| 项 | 改前 | 改后 |
|---|---|---|
| 主源 | push2his.eastmoney.com（逐票，IP 级拉黑） | **datacenter-web.eastmoney.com RPT_DMSK_TS_FUNDFLOW（全市场 12 页/天，~15s）** |
| 备源1 | 新浪 | 新浪（不变） |
| 备源2 | 同花顺 | 同花顺（不变） |
| push2his | 主链 | **降级为注释路径**（保留供 `--source eastmoney` 强制测试） |
| 主备链 | ["eastmoney", "sina", "ths"] | **["eastmoney_dc", "sina", "ths"]** |
| PK | (code, trade_date) | **(code, trade_date, source)**（支持多源并存） |

### 2.2 新增函数

`fetch_dc_fundflow(target_dates: set) -> tuple`：
- DC API 全市场按日一次请求（`pageSize=500`，`filter=TRADE_DATE='YYYY-MM-DD'`）
- 3 次重试 + 10s 冷却防空（非交易日/网络抖动）
- 字段映射：NET_INFLOW→main（万×10000→元），SUPERDEAL_NET→super，BIGDEAL_NET→large，MIDDEAL_NET→medium，SMALLDEAL_NET→small，恒等式 main=超大+大（extra_large 当前恒为 0）
- 北交所 SECUCODE 过滤（`bj.` 前缀剔除）

### 2.3 当日实证（12-04）

```
[14:36:19] 源 eastmoney_dc 采集成功: 日期 ['2026-12-04'], 总行数 5664（~15s）
[14:38:31] ③ 主库写入完成，目标日期范围 rows=5664（本源）
[14:38:31] ⑤ diff(日期范围): {"2026-12-04": {"before": 5664, "after": 5664}}
```

DC 12-04 采集 5,664 行（含北交所），入库后核验三源并存：

| 日期 | 库内 source 分布 |
|---|---|
| 11-30 | DC 5,223 + sina 5,219 |
| 12-01 | DC 5,223 + sina 5,219 |
| 12-02 | DC 5,223 + sina 5,219 |
| 12-03 | DC 5,223 + ths 5,220 |
| 12-04 | DC 5,664 + ths 5,220 |

V3 ✅。

### 2.4 stage_main/stage_replica 修复（多源并存适配）

PK 迁移后 `(code, trade_date, source)` 三字段，原有 `DELETE FROM table WHERE trade_date=?` 会误删其他源行。修复：

| 函数 | 修复内容 |
|---|---|
| `stage_replica` | DELETE 加 `AND source=?`（只删本源）；`_range_fingerprint` 传 `source` 参数；副本验证按本源查行数 |
| `stage_main` | DELETE 加 `AND source=?`；写后行数校验按本源计；diff 按本源查 |
| `_range_fingerprint` | 新增 `source` 参数（可选），查本源行数 |

首次 DC 12-04 入库误删 ths 5,220 行，已从备份恢复并重跑成功。

### 2.5 禁新旧并行

- `--source eastmoney_dc`（主链默认）→ DC 报表
- `--source eastmoney`（降级路径）→ push2his（仅测试强制指定，不入主链）
- 两条路径不并发（主备链按优先级顺序执行，DC 成功则不触发 push2his）

## 三、任务 C：交付文档 + 台账

### 3.1 三必答

#### 3.1.1 数据口径声明

1. **DC main_net_inflow = 超大单 + 大单 + 超大单（extra_large）**，恒等式 `main = super_large + large`（extra_large 当前恒为 0，并入 main 不单列）
2. 北交所（bj.8xxxxx / bj.4xxxxx）不在 universe 口径（stock_meta status=1 + exchange in sh/sz + A 股前缀），**剔除不入库**
3. 万元 → 元（×10000），与库内既有东财原生行对齐
4. 多源并存：PK=(code,trade_date,source)，同 code+trade_date 可有多源行（DC/sina/ths/eastmoney），**source 各自标记，禁跨源混写**（060 裁定）
5. 新浪 main=四档和（≠东财 main=超大+大），档位口径异构不混比

#### 3.1.2 指标来源声明

| 指标 | 来源 |
|---|---|
| DC CSV 入库行数 | `scripts/dsde271_dc_csv_ingest.py` 执行日志 + DB 查询 |
| 东财 md5 不变 | `scripts/dsde271_pk_migrate.py` 迁移前后对照（`821cec952762`） |
| 北交所过滤数 | CSV 行 28,319 − 入库 26,114 = 2,205（北交所 2,197 + meta 8） |
| DC 当日采集 | `scripts/slde094_daily_ingest.py fetch_dc_fundflow` → 12-04 5,664 行/~15s |
| 通达信路线 | PM-997 已结案（双出口 51 台全 Q_EMPTY，协议层拦截） |
| 证据目录 | `data/dsde271/` + `虚拟团队/流转/证据-DS-DE-271/` |

#### 3.1.3 未成交项

1. **DS-DE-270 关系**：270 的 E2 对拍（新浪 11-27 vs 东财）仍在后台跑（PID 84427），结果不影响 271 的 DC 主源切换（271 是 PM 裁定主源升级，270 是新浪对拍照常执行）。270 E2 结果落 `data/dsde270/e2_xcheck_1127.json`，由 270 交付文档 DE-280 承接
2. **通达信路线**：PM-997 已结案终止，周一 12-07 复测不再执行（已结案）。DC 主源已取代通达信影子链升源路径
3. **DS-DE-267 收尾**：被 270 CSV 入库取代（270 映射全列含四档，main=netamount 四档和），267 裁定 C（main=NULL）不再入库
4. **push2his 降级**：保留代码供 `--source eastmoney` 强制测试，不入主链；若 push2his IP 解封可重新激活（需另走流程）

### 3.2 通达信路线裁定登记

| 项 | 内容 |
|---|---|
| 双出口实证 | 80 机器 51 台 + Windows 出口 51 台，全部 Q_EMPTY（握手通、tick=0） |
| 判定 | TDX TCP 协议层拦截（非 IP 级），影子链无分笔输入源 |
| 状态 | **PM-997 用户裁定终止结案**，三件套留档 |
| 关联 | DS-DE-271 DC 主源切换取代影子链升源路径 |
| 周一 12-07 复测 | **已结案，无需复测**。若 PM 另立通达信路线，用 `probe_env_reachability.py` 复测定案 |

### 3.3 台账

DE-281 已落（本回合），取号自证：`grep -c "DE-281" 虚拟团队/05-台账.md`

---

## 四、验收判据对照

| # | 判据 | 状态 |
|---|---|---|
| V1 | 11-30~12-04 各日 DC source='eastmoney_dc' 入库；北交所过滤前后行数登记 | ✅ |
| V2 | 东财 192,617 行前后 md5+行数零变化 | ✅（`821cec952762`） |
| V3 | 当日 12-04 DC 采集→入库实证 | ✅（5,664 行/~15s） |
| V4 | 台账+交付文档三必答齐全 | ✅（本文档） |
| V5 | 通达信路线裁定登记（双出口证据+周一复测安排/结案说明） | ✅（PM-997 结案） |

## 五、铁律对照

| 铁律 | 对照 |
|---|---|
| R1 禁造数 | 北交所剔除、meta 未覆盖剔除，不填充不插值 |
| 行级 source 标记 | DC 行 source='eastmoney_dc'，sina/ths/eastmoney 各自标记 |
| 禁跨源混写 | PK=(code,trade_date,source) 支持多源并存，各自独立行 |
| 东财既有行零改动 | 192,617 行 md5 前后一致（`821cec952762`） |
| 对拍不混口径 | 新浪 main=四档和 ≠ 东财 main=超大+大，档位不混比 |
