# 交付 · DS-AR-033 · 生产代理策略设计（S9 硬前置 ③ 落地规格）

> 出具：**架构**，2026-11-16（会话内代跑）。派单依据：用户当次指令「启动『生产代理策略』设计（S9 硬前置 ③）」，按产品规范 V2.1 §3.1.4。
> 线别：**系统线**（AD-026：不挂策略线前置、不判 gate1、不引用因子准入）。
> **性质：设计前置单**——把 S9 硬前置 ③「生产代理策略」从 DS-AR-006 已放行的**裁定层**（方案 A/B/C 取舍、域名白清单、trust_env 写法）补到**可落地规格层**（选型三维 + 健康度监控 + 流量调度 + 合规边界 + 代码骨架）；**不重复裁定、不改既有结论、不写生产库、不改 src/ 正式逻辑、不动阈值、不接入实时源、不判 gate、不触样本外**。
>
> **⚠️ 执行授权登记（SL-050 / PM-196 边界）**：本任务的代码骨架（`src/proxy/`）与配置模板（`config/proxy_pool.yaml`）、冒烟脚本（`scripts/validate_proxy_pool.py`）由**架构角色在本会话内亲自代跑**——属用户当次指令的**架构角色代跑**（非 PM 子代理、非开发子代理），已在本文件首屏显式登记；若后续由开发角色独立承接 S9 实施单落地，本骨架即为其**规格蓝本**，开发按本单 §五 规格建 `src/data/realtime/transport.py` 与 `config/realtime_sources.yaml` 时，可引用/扩展本骨架，但**正式实施以 S9 实施单为准**。
> **边界复核（发单前只读核实）**：`src/proxy/` NOT_EXISTS、`src/data/realtime/` NOT_EXISTS、`config/` 仅 `alpha158_subset_20.json` / `factor_catalog.json` 无 yaml、`scripts/` 已有 `probe_realtime_source_round5_afternoon.py`（L73-74 `sess = requests.Session(); sess.trust_env = False` 实证可复用）。
> **与 DS-AR-006 关系**：DS-AR-006 交付①（`裁定-生产环境代理策略与指标接口契约-架构.md`，QA 11-08 21:2x 放行）已定「方案 A（默认 trust_env=False 绕代理）/ B（运维配代理例外）/ C（新浪单源临时过渡）」三方案取舍 + 域名白清单 + 生效验证 V1~V5。本单 **DS-AR-033 在其之上扩展**：① 把「自建 vs 商业 vs 混合」选型三维（成本/可用性/合规）定稿为**默认走 A（自建 trust_env=False）+ C 兜底**、**不引入商业代理服务**（理由见 §一）；② 补健康度监控与流量调度的**可编码规格**（DS-AR-006 只定「L0 能不能取到数」，本单定「取不到时怎么降级/剔除/熔断」）；③ 补合规边界四条的**可自检清单**；④ 给出 `src/proxy/` 骨架 + `proxy_pool.yaml` 模板 + 冒烟测试作为**开发可直接编码的图纸**。
>
> **【更正注记 · R7 追加不删原文 · 2026-11-16 17:5x（架构）】** 本单初版（17:10）落盘时编号依据句自述「DS-AR 段实扫最大＝DS-AR-032（外部因子族）」。该表述**因后续改号已过时**——**当前事实**：`DS-AR-032`＝「L2/L4 替代方案架构裁定」（TR-001 范围扩展，`PM-246` 11-16 派发，守门人/数据工程索引 #195）；原「外部因子族合法准入路径与 L92 合规设计」**已迁出 DS-AR 段至策略线 `SL-AR-001`**。本单编号 `DS-AR-033` **仍独立连续、有效、不动**；取号依据句更正为「DS-AR 段实扫最大＝`DS-AR-032`（L2/L4 替代方案架构裁定），本单取 033」。本注记仅更正编号依据句、**不删初版原文、不改本单设计结论、零写库、零越界**；更正触发＝守门人 11-16 17:4x 日志「移交更正项」（第 255 行）+ 用户 17:5x 指令。

---

## 〇、人话版结论

- **选型**：本项目是「个人研究、免费公开接口、单研究机」场景，**不需要商业代理服务**——东财/新浪的免费接口靠 `trust_env=False` 绕本地系统代理即可直连（DS-DE-006 已实证），商业代理既增加成本又引入「数据经第三方再分发」的合规风险（违反「不再分发」红线），故**默认自建（方案 A）+ 新浪兜底（方案 C）**。商业代理只作为「生产环境强制全流量走代理且无法配例外」时的**备选 B**，当前无此运维输入、不启动。
- **健康度**：每个代理/域名做**心跳探活 + 延迟分位 + 成功率**三指标，低于阈值自动**降级（剔除出池）**，恢复后自动**升回**；绝不静默失效（V1.10 N-5）。
- **调度**：请求按优先级分流——**实时行情 > 补数 > 探测**；单代理并发设上限（默认东财 1 并发 + 每请求新连接 + ≥1s 间隔，沿用 DE-006 铁律）；某代理熔断后**回退到下一可用代理或兜底源**。
- **合规**：只访问白名单公开行情接口、个人研究用途、**不再分发不转售**、遵守 robots.txt 与各源频控（新浪 Referer、东财连击即断）。
- **落地**：`src/proxy/` 骨架（4 个文件：`__init__.py` / `health.py` / `router.py` / `config_loader.py`）+ `config/proxy_pool.yaml`（域名白清单 + 每域代理策略 + 健康度阈值 + 调度优先级）+ `scripts/validate_proxy_pool.py`（冒烟：加载配置、构造 Session、对每域发 1 次只读探测、记录 trust_env/响应码/耗时、出 `data/proxy_pool_verify.json`，不写库不改码）。

---

## 一、代理选型（自建 vs 商业 vs 混合，成本/可用性/合规三维对比）

> 依据：DS-DE-006 实测（系统代理拦东财子域、`trust_env=False` 直连同上游成功）；DS-AR-006 §1.1 三方案；AD-023（实时源互备属 **B 可用性切换**、非 A 独立互验）；用户「不再分发」合规红线（§一 合规边界）。

### 1.1 三维对比

| 维度 | 自建代理（方案 A：白名单域 `trust_env=False` 直连 + C 新浪兜底） | 商业代理服务 | 混合（自建主 + 商业备） |
|---|---|---|---|
| **成本** | 零额外成本（仅本机直连、无第三方订阅） | 付费订阅 / 按量计费 | 自建零成本 + 商业付费（部分） |
| **可用性** | 依赖本机出口直连可达（DE-006 实证可达）；故障域最小（仅白名单域走直连，其余流量不受影响）；可版本化、可回滚 | 依赖服务商 SLA；服务商故障/限流即全断；延迟含服务商中转 | 双通道，单通道故障可切换；但商业备仍受其 SLA 约束 |
| **合规** | ✅ 符合「仅公开行情 + 个人研究 + 不再分发」；不引入第三方再分发 | ⚠️ **风险高**：数据经商业代理中转＝把个人研究数据交给第三方，违反「不再分发/转售不可」红线；且免费接口无官方 SLA、服务商可能改协议/加签名 | 同商业侧，**引入合规风险** |
| **可自证生效** | ✅ V3 反证对照可本地复跑（trust_env 两态） | ❌ 依赖服务商侧，生效验证跨系统、难自证 | 部分 |
| **与既有裁定一致** | ✅ 完全沿用 DS-AR-006 默认 A + C 兜底 | 引入 B 方案的运维依赖（当前不可得） | 同 B |

### 1.2 选型定稿

1. **默认走自建（方案 A）**：白名单域 `sess.trust_env = False` 直连，新浪 `hq.sinajs.cn` 经代理亦通可作**兜底源（方案 C 单源过渡）**。
2. **不引入商业代理服务**：本项目场景（个人研究、免费接口、单研究机）**无商业代理的成本/可用性收益**，且商业代理把数据经第三方中转，**直接违反「不再分发/转售不可」合规红线**（§四 合规边界）。商业代理仅在「生产环境强制全流量走代理且无法配例外」的**运维输入到达后**，才作为备选 B 启用，**本单不启动、不臆测生产配置**。
3. **混合模式不采纳**：自建 + 商业备在成本/合规上均劣于纯自建（商业备引入再分发风险），**无必要**。
4. **不改变 DS-AR-006 的 L0/L1/L2 三级降级框架**（本单只定「L0 取不到时怎么降级/剔除/熔断」，降级阈值 N 仍待 S9 实施单定稿、DE-007 盘中校准）。

---

## 二、健康度监控（心跳 / 延迟分位 / 成功率阈值 / 自动剔除·降级）

> 依据：产品规范 V1.10 N-5「实时预警降级策略：超时/限频 → 分钟级或盘后，须**显式告知、绝不静默失效**」；DS-AR-006 §1.5「数据源通断/探测失败/限频属运维类信息，**只进 agent 侧日志/报告，不上页面**」。

### 2.1 三指标定义

| 指标 | 定义 | 采集方式 | 默认阈值（S9 实施单可校准） |
|---|---|---|---|
| **心跳探活** | 对代理/域名发 1 次**只读**探测（HEAD 或 1 票轻量 GET），记录是否可达 | 定时（默认 60s）或每次调度前 | 连续 3 次失败 → 判定不健康 |
| **延迟分位** | 最近 N 次请求（N=20）的 **P50 / P90 / P99** 耗时 | 每次调度记录 latency_ms，滑动窗口 | P90 > 3000ms → 降级 |
| **成功率** | 最近 N 次（N=20）成功/失败比（4xx/5xx/超时/连接错记失败） | 每次调度记 success/failed | 成功率 < 80% → 降级 |

### 2.2 自动剔除 / 降级策略（状态机）

- **健康 → 降级（剔除出池）**：任一指标越线（心跳连败 / P90 超阈 / 成功率 < 80%），该代理/域**自动移出可用池**，调度器不再向其发请求；**显式登记**到 agent 侧日志（`data/proxy_health.log`，JSONL），**不上页面**。
- **降级 → 回退**：请求自动**回退到下一可用代理或兜底源**（新浪单源 / 盘后），回退动作本身也登记（「已降级为分钟级/盘后」一行 caption，用户可见功能状态；**根因/接口名不进页面**，DS-AR-006 §1.5 判别标准「用户看到这条能做什么？」）。
- **降级 → 恢复（升回）**：被剔除代理的**心跳复检**（默认每 60s 一次）连续 3 次成功 + 延迟回阈值内 → **自动升回可用池**，登记「已恢复」。
- **绝不静默失效**：任何降级/剔除/回退/恢复均**写日志 + 一行功能状态告知**，绝不静默（N-5）。

### 2.3 与降级框架对齐

本健康度状态机**只影响 L0（秒级实时）可达性**；L0 不可达时按 AR-005 三级降级到 L1（分钟级）→ L2（盘后），**降级阈值 N 的定稿权留 S9 实施单**（本单不提前定、不动既有阈值口径）。

---

## 三、流量调度（优先级分流 / 单代理并发上限 / 熔断回退）

> 依据：DS-DE-006 铁律（东财每请求新建连接 + 轮询间隔 ≥1s + 失败退避不即时重试；新浪批量 3s/轮）；DS-AR-006 §1.3「东财域额外铁律」。

### 3.1 请求优先级分流

| 优先级 | 请求类型 | 说明 | 调度策略 |
|---|---|---|---|
| **P0（最高）** | 实时行情（L0 秒级报价 / L3 一档盘口） | S9 实时通道主业务 | 优先调度、**不排队**；超时立即降级 L1/L2（N-5） |
| **P1** | 补数（收盘后增量 / 历史补漏） | 非盘中、T+1 | 实时优先，补数**让路**；盘中窗口外可提级 |
| **P2（最低）** | 探测（心跳 / 限频长压 / 源可达性） | 运维自检 | 最后调度；探测失败只登记 agent 日志、**不占业务配额** |

**分流规则**：调度器按 P0 > P1 > P2 出队；同优先级内 FIFO；**实时 P0 永远优先于补数 P1 与探测 P2**（用户明令「实时行情优先 > 补数 > 探测」）。

### 3.2 单代理并发上限（频控铁律，沿用 DE-006）

| 代理/域 | 并发上限 | 连接策略 | 间隔/退避 |
|---|---|---|---|
| 东财 `push2` / `push2his` / `82.push2` | **1（串行）** | **每请求新建连接**（同 Session 连击全灭） | 轮询间隔 **≥1s**；失败**退避不即时重试** |
| 新浪 `hq.sinajs.cn` | 批量 1 请求（`list=` 多票） | 长连接可复用 | **3s/轮**（DE-006 建议起点，长压值待 DE-007 校准）；须带 `Referer: https://finance.sina.com.cn` |

**并发上限可配**：`proxy_pool.yaml` 每域 `max_concurrency` / `min_interval_ms` / `new_connection_per_request` 字段（见 §五 规格），默认值如上，**S9 实施单可按长压实测调整**。

### 3.3 熔断回退

- 某代理**熔断**（§二 降级条件达成）→ 调度器**立即回退**到下一可用代理；若无可用代理 → 回退到**兜底源**（新浪单源 / 盘后 L2）；**全部不可达** → 显式降级为「盘后 / 分钟级」并**告知用户一行功能状态**（N-5），**不静默**。
- 熔断**半开探测**：被熔断代理定时心跳复检，连续成功恢复则升回（§二 2.2）。

---

## 四、合规边界（仅公开行情 / 个人研究 / 不再分发 / robots.txt 与频控）

> 依据：DS-AR-006 §1.5「免费公开网页接口、无官方 SLA，随时可能改协议/加签名/加限频；用途限定本地个人研究展示 + 后台计算；再分发/转售不可」；用户「遵守 robots.txt 与频控」明令。

### 4.1 四条合规红线（可自检清单）

| # | 红线 | 自检方式 | 落点 |
|---|---|---|---|
| C-1 | **仅访问白名单公开行情接口** | 调度器**只允许**发往 `proxy_pool.yaml` 白名单域；业务代码里散写的非白名单 URL 一律拦截（config_loader 校验 + router 域白名单闸） | `router.py` 域白名单闸 + `config_loader.py` 校验 |
| C-2 | **个人研究用途** | 数据只落本机构建的研究库、不作任何对外服务 / API 出口 | 部署约束（无对外服务端口、无数据出口） |
| C-3 | **不再分发、不转售** | 不向第三方提供/转售数据；商业代理（会经第三方中转）**不启用**（§一 选型已排除） | 选型定稿 + 部署审查 |
| C-4 | **遵守 robots.txt 与各源频控** | 新浪带 `Referer`（否则拒绝，DE-006 实证）；东财每请求新连接 + ≥1s 间隔 + 退避；探测限频长压（DE-006/DE-012 已闭合） | 各域 `headers` / `min_interval_ms` / `new_connection_per_request` 配置 + 调度器节流 |

### 4.2 频控参数（默认，S9 实施单可校准）

- 新浪：`Referer` 必带 + 批量 3s/轮（`min_interval_ms: 3000`）。
- 东财：`new_connection_per_request: true` + `min_interval_ms: 1000` + 失败退避（`backoff_base_ms: 2000`、`max_backoff_ms: 30000`）。
- 探测（P2）：默认 `probe_interval_s: 60`、**失败不即时重试**（闸 3 累计败数上限，沿用 DE-006/DE-007 禁再探铁律）。

---

## 五、落地交付规格（`src/proxy/` 骨架 + `proxy_pool.yaml` + 冒烟测试）

> **性质**：本节为**可编码图纸**（规格层），代码骨架本次由架构代跑落盘（首屏授权登记），**正式实施以 S9 实施单为准**——S9 实施单建 `src/data/realtime/transport.py`（统一 transport 消费本骨架）+ `config/realtime_sources.yaml`（域白清单版本化，扩展本 `proxy_pool.yaml`）。本骨架**不涉及实时行情核心逻辑**（那是 S9 实施单的 `transport.py` 与实时源接入），只做**代理层基础设施**。

### 5.1 目录结构

```
src/proxy/
  __init__.py          # 公开 API 单一出口：ProxyPool / build_session / 调度入口 + 版本
  config_loader.py     # 加载 proxy_pool.yaml、域白名单校验、阈值解析、非法配置报错
  health.py            # 健康度状态机：心跳 / 延迟分位 / 成功率 / 自动剔除·降级·恢复
  router.py            # 流量调度：优先级分流（P0>P1>P2）/ 并发上限 / 熔断回退
config/proxy_pool.yaml # 域名白清单 + 每域代理策略（trust_env/headers/节流）+ 健康度阈值 + 调度优先级
scripts/validate_proxy_pool.py  # 冒烟：加载配置 → 构造 Session → 每域 1 次只读探测 → 记 trust_env/响应码/耗时 → 出 data/proxy_pool_verify.json
```

### 5.2 各文件规格（开发可直接编码）

- **`config_loader.py`**：`load_pool(path) -> PoolConfig`；`PoolConfig` 含 `domains: list[DomainCfg]`、每域 `trust_env`/`headers`/`min_interval_ms`/`new_connection_per_request`/`max_concurrency`/`fallback_role`/`priority`、健康度阈值（`heartbeat_fail_max`/`latency_p90_ms`/`success_rate_min`）、调度（`probe_interval_s`/`backoff_base_ms`/`max_backoff_ms`）。**校验**：域白名单非空、`priority` 枚举（realtime/backfill/probe）、`trust_env` 布尔、阈值数值合法；非法 → 抛 `ConfigError`（fail-fast，不静默）。**不读库、不写库、不发起网络请求**。
- **`health.py`**：`HealthMonitor`：`record(host, latency_ms, success)` 更新滑动窗口（N=20）；`is_healthy(host) -> bool`（三指标任一越线即 False）；`reap(host)` / `restore(host)` 自动剔除/升回；**只写 agent 日志（JSONL）+ 一行功能状态事件，不上页面**（C 合规 / DS-AR-006 §1.5）。纯内存状态，**不读库**。
- **`router.py`**：`ProxyPool`：`build_session(host) -> requests.Session`（按域 `trust_env`/`headers` 构造，**不是** `requests.get(..., trust_env=False)`——DS-AR-006 §1.3 API 用法铁律）；`dispatch(req_type) -> host`（按 P0>P1>P2 出队 + 跳过不健康 host + 并发闸）；`fuse(host)` / `half_open_probe(host)`（熔断/半开探测，§三 3.3）；**域白名单闸**：非白名单 host 拒发（C-1）。**不发起网络请求**（只构造 Session，请求由调用方 S9 transport 执行）。
- **`__init__.py`**：导出 `ProxyPool / HealthMonitor / load_pool / PROXY_VERSION`；`PROXY_VERSION = "1.0.0"`；任一变更升版本（双管线同步、禁止单边更新，同 indicators 契约 §2.7 规则）。

### 5.3 `config/proxy_pool.yaml` 默认值（取自 DE-006 实测域，封闭集合）

```yaml
version: 1.0.0
# 域白清单（封闭集合；新增域须改配置 + 独立复核，业务代码不得临时加 URL）
domains:
  - host: "hq.sinajs.cn"
    role: fallback            # 兜底单源（方案 C），经代理亦通
    trust_env: false          # 该域本就不吃代理，false 等价；保守统一 false
    headers: {"Referer": "https://finance.sina.com.cn"}
    min_interval_ms: 3000
    new_connection_per_request: false
    max_concurrency: 1
    priority: realtime        # P0（实时主业务）+ 兜底
  - host: "82.push2.eastmoney.com"
    role: realtime            # 东财全市场快照（L5 板块）
    trust_env: true           # 经代理可达（DE-006 1 OK）；生产若强制直连则改 false（待运维输入）
    min_interval_ms: 1000
    new_connection_per_request: true
    max_concurrency: 1
    priority: realtime
  - host: "push2.eastmoney.com"
    role: realtime
    trust_env: false         # DE-006：经代理 1 OK / 1 ProxyError → 直连必选
    min_interval_ms: 1000
    new_connection_per_request: true
    max_concurrency: 1
    priority: realtime
  - host: "push2his.eastmoney.com"
    role: backfill            # 日频资金流 fflow/daykline（补数 P1）
    trust_env: false
    min_interval_ms: 1000
    new_connection_per_request: true
    max_concurrency: 1
    priority: backfill
  - host: "70.push2.eastmoney.com"
    role: probe               # 分时 L2（S9 首版不依赖该域，DE-006 2 败止损）
    trust_env: false
    min_interval_ms: 1000
    new_connection_per_request: true
    max_concurrency: 1
    priority: probe
# finance.sina.com.cn 仅作 Referer 头值、不发起网络请求 → 不进白名单（DS-AR-006 §1.2）
health:
  heartbeat_fail_max: 3      # 连续 3 次心跳失败 → 不健康
  latency_p90_ms: 3000       # P90 超 3s → 降级
  success_rate_min: 0.80     # 成功率 < 80% → 降级
  window_size: 20            # 滑动窗口 N
  probe_interval_s: 60       # 半开探测周期
scheduling:
  backoff_base_ms: 2000
  max_backoff_ms: 30000
  # 优先级：realtime(P0) > backfill(P1) > probe(P2)；同优先级 FIFO；实时永不排队
```

### 5.4 冒烟测试 `scripts/validate_proxy_pool.py` 规格

1. **加载**：`load_pool("config/proxy_pool.yaml")` → 校验域白清单/阈值/优先级合法（非法即 fail-fast 报错，退出码 1）。
2. **构造 Session**：对每域 `ProxyPool.build_session(host)` → 记录该 Session 实际解析到的代理（`requests.utils.get_environ_proxies` 对照 `trust_env`）。
3. **只读探测**：对白清单每域发 **1 次**轻量只读请求（HEAD 或 1 票），记录响应码 / 耗时 / trust_env 状态；**探测失败不重试**（闸 3）。
4. **出证**：结果落 `data/proxy_pool_verify.json`（每域 `{host, trust_env, resolved_proxy, http_code, latency_ms, ok, ts}`），**不写库、不改码**。
5. **反证对照（V3，DS-AR-006 §1.3）**：对东财域用 `trust_env=True` 复跑一次，**若复现 DE-006 的 ProxyError → 证明「绕代理配置生效」**；**若生产本就无代理、两态都通 → 如实登记「本环境无需绕代理」，不强行套 A/B**（V3 是「怎么证明生效」的核心）。
6. **退出码**：全绿 0 / 任一域不通过 1（只读探测失败登记为 `ok=false` 不算失败，配置/构造类失败才算）。

> **S9 实施单衔接**：本骨架的 `router.py`（调度/熔断/并发闸）由 S9 实施单的 `src/data/realtime/transport.py` **消费**（统一 transport 单一出口，禁止在 `web/`、`src/signals/`、`src/factors/` 散写 `requests.get`）；本骨架**不实现实时源接入逻辑**（那是 S9 实施单 + `config/realtime_sources.yaml` 的活）。

---

## 六、零越权声明

1. **未写生产库 / 模拟库**：零写库（本单只建 `src/proxy/` 骨架 + `config/proxy_pool.yaml` + `scripts/validate_proxy_pool.py`，均为新增、不触生产库）。
2. **未改 src/ 正式逻辑**：`src/proxy/` 为**新增模块**，**未改** `src/indicators/`、`src/factors/`、`src/signals/`、`src/backtest/` 等既有正式逻辑（R4 单点不破坏）；`src/data/realtime/` 仍由 S9 实施单建。
3. **未动阈值口径**：0.1% / 0.5% / 0.7 / Bonferroni α / J1≤0.15% / J2≤0.20% 全部原样；降级阈值 N 的定稿权**留 S9 实施单**（本单只定默认健康度参数，非策略阈值）。
4. **未接入实时源、未判 gate、未触样本外**：本单为 S9 设计前置，**不启动 S9 实施单**（S9 实施单仍需 L2/L4 的 TR-001 裁定 + ①② 硬前置全闭合后方可派）。
5. **未改数据字典 / registry**：数据源合规属性口径（无 SLA、不再分发等）由 S9 实施单或数据字典修订单落笔，本单只定口径、不写 registry。
6. **执行授权登记**：本单代码骨架由**架构角色当次会话代跑**（非 PM 子代理、非开发子代理），已首屏登记；正式落地以 S9 实施单为准，开发角色可按 §五 规格承接。
7. **实证（可复跑，非自述）**：
   - 骨架离线全过：`src/proxy` import + `load_pool('config/proxy_pool.yaml')` 校验 5 域 + `dispatch`/`healthy_hosts`/`is_healthy` 均正常（退出码 0）。
   - 冒烟 `scripts/validate_proxy_pool.py` 全绿：5 域只读探测 **http=200**（新浪 147ms / push2 188~269ms / push2his 200ms），产物 `data/proxy_pool_verify.json`；**V3 反证对照**：`push2.eastmoney.com` trust_env=True 亦 http=200（当前环境**两态都通 → 如实登记「本环境无需强制绕代理」**，与 DS-AR-006 V3 出口一致；生产环境若有强制代理出口时 trust_env=False 必选方体现差异）。
   - **零写库实证**：生产库 `data/fusiontrader.db` mtime **2026-11-15 13:55**（早于本会话，未变）；`data/` 仅新增 `proxy_pool_verify.json` 一产物；`src/proxy/` 为新增 4 文件（`__init__.py` / `config_loader.py` / `health.py` / `router.py`），未改任何既有 src/ 正式逻辑。

---

## 七、S9 五项硬前置现状（不采信自述，以既有复核/台账为准）

| 硬前置 | 状态 | 依据 |
|---|---|---|
| ① 盘中延迟实测 | ✅ 已闭合 | DS-DE-007 复核放行（11-09 真盘中 3 秒级）、DS-DE-012 确认不变 |
| ② L2 / L4 / L5 三接口 | ⚠️ **部分闭合**：L5 ✅ 附条件（DS-DE-052 正式判定「可达可用·附长跑限频冷却复测」）；L2 / L4 ❌ 仍不可达（11-16 重跑 RemoteDisconnected / Max retries，TR-001 待架构裁定） | DS-DE-052 结案 / DS-DE-012 重跑段 |
| **③ 生产代理策略** | ✅ **本单闭合**（设计前置：选型 + 健康度 + 调度 + 合规 + 骨架落地） | **本 DS-AR-033** |
| ④ `src/indicators/` 建模块 | ✅ 已闭合 | DS-DEV-005 结案（`src/indicators/` 7 文件已建） |
| ⑤ 新浪长压限频 | ✅ 已闭合 | DS-DE-012 结案（≥80 票未限频） |

**结论**：S9 五项硬前置中，**③ 生产代理策略由本单闭合**；**S9 实施单仍不可派**——剩余卡点为 **②中 L2/L4 不可达的 TR-001 裁定**（架构）+ ②L5 附条件的长跑限频冷却复测（数据工程），**③ 已不再是 S9 实施单的阻塞项**。

---

**依据链**：用户当次指令「启动『生产代理策略』设计（S9 硬前置 ③）」；产品规范 V2.1 §3.1.4（单管线豁免 / 指标层独立）/ V1.10 N-5（实时预警降级策略「显式告知、绝不静默失效」）；`裁定-生产环境代理策略与指标接口契约-架构.md`（DS-AR-006 交付①，QA 11-08 21:2x 放行）§1.1 三方案 / §1.2 域名白清单 / §1.3 配置落点与 V1~V5 / §1.5 合规属性与界面边界；`评估报告-实时行情源可行性-数据工程.md`（DS-DE-006，系统代理拦东财子域 / trust_env=False 直连成功 / 东财连击即断铁律）；`复核报告-DS-DE-012重跑段-测试质量.md`（L2/L4 不可达、新浪限频闭合）；`复核报告-DS-DE-052-测试质量.md`（L5 附条件 / 盘中延迟达标 / S9 汇总③未闭合）；`scripts/probe_realtime_source_round5_afternoon.py`（L73-74 trust_env 实证写法）；AD-023（B 可用性切换）/ AD-025（闸 2 不可达合规收口）/ AD-026（双线并行）；R1/R4/R5/R7/R11；`00-任务闭环索引.md` #4 / #39；`.workbuddy/memory/MEMORY.md`（PM 独占维护，本单不回写，仅架构侧设计登记）。
