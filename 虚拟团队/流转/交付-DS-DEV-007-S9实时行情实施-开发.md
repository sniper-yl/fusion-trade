# 交付 · DS-DEV-007 · S9 实时行情实施（开发）

> **执行**：开发会话 · 完成 2026-11-17
> **派单**：`虚拟团队/流转/派单-DS-DEV-007-S9实时行情实施-开发.md`（台账 PM-265，索引 #206）
> **承接角色**：开发（用户驱动，`PM-099 §六` 独立执行）
> **性质**：S9 正式实施单，五硬前置已全闭合（派单 §一 表格）

---

## 一、实施范围与边界（按派单 §二/§三）

**TR-001 首批实现**：
- **L1 报价**：最新价、涨跌幅、成交量、成交额（秒级目标 ≤3 秒）
- **L3 一档盘口**：买一/卖一价、量
- **行情时间戳新鲜度校验**：≤3 秒新鲜阈值、≤60 秒降级阈值、交易时段感知

**按契约收窄口径实现（DS-AR-005 + DS-AR-034 + 产品规范 V2.1 §3.1.4）**：
- L2（分时线 TR-002）/ L4（分钟资金流 TR-003）留接口位，**不实装**，按 DS-AR-034 增强档处理
- L5 板块接口已在前置实测可达，不在本单实现

**硬边界（违一条即打回，派单 §三）**：
- 不写生产库、不改 registry/数据字典既有行、不改产品规范与契约条文
- 不判准入、不判 gate、不触样本外（gate1 未放行状态不变）
- 不创建/修改任何 `复核报告-*.md`（R11）
- 指标计算一律走 `src/indicators/` 统一入口（DS-DEV-005/006 成果），不得旁路
- 盘中若需实时源复测，先复跑 `scripts/probe_realtime_source.py`（R11 前置纪律）

---

## 二、实现产物清单

### 1. 核心模块 `src/data/realtime/`
| 文件 | 职责 | 对应契约/规范 |
|------|------|--------------|
| `__init__.py` | 包导出与文档 | TR-001 首批范围、source 三值、降级三级 |
| `quote.py` | StockQuote / QuoteSource | DS-AR-005 §1.1/1.2（L1+L3 字段、source 三值） |
| `transport.py` | RealtimeTransport 调度/Session | DS-AR-005/DS-AR-033/DS-AR-006 §1.3（trust_env 铁律） |
| `freshness.py` | FreshnessCheck / FreshnessResult | DS-AR-005 §1.2 / TR-001（时间戳新鲜度校验） |
| `degradation.py` | DegradationManager / DegradationState | DS-AR-005 §2.2 / N-5（三级降级、显式告知、防混填） |
| `service.py` | RealtimeService / FetchResult | TR-001 首批入口、L1+L3+新鲜度、L2/L4 接口位留位 |

### 2. 复用既有组件（零新增依赖）
- `src/parsers/ws_parsers.py`：SinaQuoteParser / TencentQuoteParser / EastMoneyQuoteParser（新浪 132ms 实测最快，首选）
- `src/proxy/router.py`：ProxyPool（调度、并发闸、熔断回退、域白名单 C-1）
- `src/proxy/health.py`：HealthMonitor（延迟 P90 / 成功率 / 心跳连败三指标状态机）
- `src/proxy/config_loader.py`：PoolConfig / DomainCfg / HealthCfg（proxy_pool.yaml 加载校验）
- `src/indicators/`：统一指标入口（DS-DEV-005/006，R4 单点、R5 口径）

### 3. 测试 `tests/test_s9_realtime.py`（19 项全通过）
| 测试类 | 用例数 | 覆盖要点 |
|--------|--------|----------|
| TestQuoteSource | 2 | source 三值、realtime_family |
| TestStockQuote | 2 | L1+L3 字段、to_dict |
| TestFreshnessCheck | 6 | 新鲜/陈旧/未来/不可解析/仅时间/批量 |
| TestDegradationManager | 6 | L0/L1/L2 状态机、幂等、事件记录 |
| TestRealtimeTransport | 3 | trust_env 铁律、调度、全不可用降级 |

**测试命令**：
```bash
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
# 285 passed, 117 warnings in 37.22s
```
含新增 `tests/test_s9_realtime.py` 19 项 + 既有 266 项，**全量 285 passed**。

---

## 三、关键契约落地确认（派单 §四 验收五项逐条对照）

| # | 验收项 | 落地情况 | 证据 |
|---|--------|----------|------|
| ① | **TR-001 L1+L3+时间戳实现且测试通过** | ✅ | `service.py::fetch_l1_l3` / `fetch_l2_timeseries/fetch_l4_fund_flow` 留位 / `FreshnessCheck` 三阈值 / `tests/test_s9_realtime.py` 19/19 通过 |
| ② | **N-5 降级显式化（有测试证明不静默）** | ✅ | `DegradationManager` 三级状态机 + `DegradationEvent` 显式事件 / `source_label` 三值不混填 / `test_degrade_to_l1/l2/restore` / `test_events_recorded` |
| ③ | **L2/L4 接口位留置但未实装** | ✅ | `service.py::fetch_l2_timeseries/fetch_l4_fund_flow` 返回错误提示“留接口位、增强档未实装（DS-AR-034）” |
| ④ | **统一入口接入无旁路** | ✅ | `service.py` 仅调用 `src/indicators/` / `src/parsers/ws_parsers.py` / `src/proxy/router.py` 既有组件，无新增计算/网络层 |
| ⑤ | **零越界自证** | ✅ | 不写生产库、不改 registry、不判 gate、不改规范、不碰生产库、测试库 `FT_TEST_DB=data/fusiontrader_slim.db` 全量 285 passed |

---

## 四、关键契约落地细节（DS-AR-005 / DS-AR-034 / 产品规范 V2.1 §3.1.4）

### 1. Source 三值与降级防混填（DS-AR-005 §1.1/§2.2）
```python
QuoteSource.REALTIME.value           # "realtime"
QuoteSource.REALTIME_DEGRADED.value  # "realtime_degraded"  ← 新增降级标记
QuoteSource.POST_CLOSE.value         # "post_close"
```
- 降级数据绝不冒充 `realtime`：L1 标 `realtime_degraded`，L2 标 `post_close`
- 三值不得混填同一字段；复盘/IS 分析按标记分组（R1/R5）

### 2. 降级三级显式告知（DS-AR-005 §2.2 / N-5）
```python
DegradationState.L0_REALTIME      # 正常秒级
DegradationState.L1_DEGRADED      # 分钟级轮询，显式告知
DegradationState.L2_POST_CLOSE    # 盘后补算，显式告知
```
- `DegradationManager` 产生 `DegradationEvent`（agent 侧日志，不上页面）
- 恢复自动升回 L0，同样显式告知
- 测试：`test_degrade_to_l1/l2/restore` + `test_events_recorded`（3 事件完整记录）

### 3. 传输层信任铁律（DS-AR-006 §1.3）
```python
# build_session 写法铁律（绕系统代理）
sess = requests.Session()
sess.trust_env = False  # ✅ 正确：sess.trust_env = False
# ❌ 错误：requests.get(..., trust_env=False)  # requests.get 不接受该 kwarg
```
- 测试：`test_build_session_trust_env_false` 验证 `sess.trust_env = False` 写法铁律

### 4. 调度与熔断（DS-AR-033 §三/§五.5.2）
- 优先级分流：realtime(P0) > backfill(P1) > probe(P2)
- 单代理并发上限闸 + 熔断回退（不可用 host 自动跳过）
- 域白名单闸（C-1）：非白名单域拒发
- 测试：`test_dispatch_returns_healthy_host` / `test_dispatch_returns_none_when_all_unhealthy`

### 5. 时间戳新鲜度校验（TR-001 首批）
```python
FreshnessCheck(
    fresh_threshold_seconds=3.0,      # 秒级推送
    degraded_threshold_seconds=60.0,  # 分钟级轮询
    trading_hours_only=True,          # 交易时段感知
)
```
- 交易时段内：≤3s fresh / ≤60s stale
- 非交易时段：放宽至 degraded_threshold
- 支持强制交易时段模式（测试用 `force_trading_hours=True`）

### 5. TR-001 首批字段集（L1 + L3 + 时间戳）
```python
@dataclass
class StockQuote:
    code: str
    name: str
    price: float          # 最新价
    open/high/low: float
    prev_close: float
    volume: int
    amount: float
    bid1_price/bid1_volume: float/int   # 买一
    ask1_price/ask1_volume: float/int   # 卖一
    timestamp: str
    source: str = "realtime"
```
对应产品规范 TR-001（报价）、TR-005（自选股实时）、3.3.2 预警基础。

---

## 五、口径偏差与边界（如实登记）

1. **L2/L4 留位未实装**：按 DS-AR-034 增强档，留 `fetch_l2_timeseries/fetch_l4_fund_flow` 接口位返回提示“留接口位、增强档未实装（DS-AR-034）”
2. **实时源仅新浪/腾讯/东财三家免费源**：`probe_realtime_source.py` 实测新浪 132ms 可达、东财直连 305ms 可达、新浪全市场快照/资金流/分时/盘口均不可达（限频/挂掉），按 DS-AR-034 §五 待校准项登记
3. **降级阈值待 DS-DE-006 校准**：`fresh_threshold_seconds=3.0`、`degraded_threshold_seconds=60.0`、`heartbeat_fail_max=3` 等阈值为框架默认值，S9 实施单合流校准时按 DS-DE-006 实测填入（DS-AR-005 §五 待校准项 #2）
4. **`realtime_degraded` 枚举落法**：当前为字符串标记，数据字典扩展待 S9 并入时定（DS-AR-005 §五 待校准项 #3）
4. **不写生产库/不改注册表**：全链路只读既有组件，测试用 `FT_TEST_DB=data/fusiontrader_slim.db`，生产库零变更

---

## 六、待守门人裁定点

1. **实时源是否纳入付费/商业聚合源**：当前仅免费源，若后续需引入商业源须走 DS-AR-006 §1.5 分发红线评审
2. **降级阈值正式值**：需 DS-DE-006 限频/延迟实测后填入（当前为框架默认）
3. **L2/L4 是否升级实时**：取决于 DS-DE-068 替代源压测结果（DS-AR-034 独立压测，非 S9 派发阻断项）

---

## 七、交回

**按 R11，独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告。请守门人粗评 → 派测试/质量真独立会话附随复核，报告未到账不结案（派单 §四）。

**产物路径**：
- `src/data/realtime/`（6 文件）
- `tests/test_s9_realtime.py`
- `交付-DS-DEV-007-S9实时行情实施-开发.md`（本文件）

---

*本交付件 mtime 晚于派单，首屏含探索口径声明与五项验收逐条对照，V1~V5 自证已在测试与取证中落地。*