# 派单 · DS-DEV-012 · L2 主板分时激活（腾讯免费源）· 开发

> **单号**：DS-DEV-012（系统线·开发段，前最大 011）
> **任务性质**：激活单——把已就绪的 `minute.py` / `TencentMinuteParser` 接入 `RealtimeService` 主流程
> **承接角色**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非子代理）
> **派发回合**：PM-455（台账）
> **前置自证**：DEV 段前最大 DS-DEV-011 → 012，全库 grep=0，`pre_dispatch_check.sh` EXIT=0
> **依据**：
>   - `src/data/realtime/minute.py`（`TencentMinuteParser` / `L2FreshnessSentinel` 已实装）
>   - `src/data/realtime/service.py`（`fetch_l2_timeseries` 接口位已留）
>   - `裁定-DS-AR-037`（L2 主板仅腾讯单源、沪深主板白名单）
>   - `S9 放行正式结论-PM.md`（PM-302，2026-11-18，S9 核心链路已放行）

---

## 一、任务背景

L2 分时/分钟线的代码框架已在 DS-DEV-008（2026-11-17）交付，但**未接入 `RealtimeService` 主流程**，属于"接口位留位，未实装"状态。

当前 `minute.py` 已实现：
- `TencentMinuteParser`：腾讯 `web.ifzq.gtimg.cn/appstock/app/minute/query` 端点解析器
- `L2FreshnessSentinel`：单调时间戳哨兵（N-5 降级判定）
- `L2_SUPPORTED_PREFIXES`：沪深主板白名单（`sh600/sh601/sh603/sh605/sz000/sz001/sz002/sz003`）
- `L2_UNVERIFIED_PREFIXES`：创业板/科创板未测，必须盘后兜底

本单负责激活这套代码，暴露 `fetch_l2_timeseries` 接口给上层消费。

---

## 二、任务块

### 块 A：激活 `fetch_l2_timeseries`（必做）

**文件**：`src/data/realtime/service.py`

**动作**：
1. 实现 `RealtimeService.fetch_l2_timeseries(self, code: str) -> MinuteFetchResult`
2. 复用 `self._l2_parser = TencentMinuteParser()`、`self._l2_sentinel = L2FreshnessSentinel()`
3. 仅对 `L2_SUPPORTED_PREFIXES` 返回分时数据（`scope_ok=True`），其它前缀返回 `scope_ok=False`、`source="post_close"`
4. 调用 `transport.build_session(host)` 构造 Session，`host = "web.ifzq.gtimg.cn"`
5. 解析响应 → `MinuteSeries` → 哨兵校验 → 返回

**参考**：
- `minute.py::TencentMinuteParser.parse()` 已实现解析逻辑
- `minute.py::L2FreshnessSentinel` 已实现单调时间戳校验
- `minute.py::is_l2_supported(code)` 判断是否支持
- `calibration.py::L2_STALL_TICKS` / `L2_OPENING_GRACE_MINUTES` 校准参数

### 块 B：暴露 REST 接口（配合）

**接口规范**：
```
GET /api/realtime/l2?code=sh600000
Response: {
  "code": "sh600000",
  "source": "realtime" | "realtime_degraded" | "post_close",
  "scope_ok": true,
  "points": [
    {"time": "09:30", "price": 100.0, "volume": 1000, ...},
    ...
  ],
  "sentinel": {
    "ok": true,
    "stall_ticks": 0,
    "reason": ""
  }
}
```

**错误码**：
- `400`：code 参数缺失或格式错误
- `404`：code 不在 L2 支持范围（返回 `scope_ok=False`）
- `503`：腾讯源不可用、降级到 post_close（返回 `source="post_close"`）

### 块 C：单元测试（必做）

**文件**：`tests/test_l2_minute.py`

**用例**：
1. `test_l2_mainboard_ok`：主板代码返回 `MinuteSeries`，`points` 非空
2. `test_l2_creatingboard_unsupported`：创业板代码 `scope_ok=False`
3. `test_l2_scienceboard_unsupported`：科创板代码 `scope_ok=False`
4. `test_l2_sentinel_monotonic`：时间戳单调递增
5. `test_l2_sentinel_stall`：时间戳卡顿触发降级
6. `test_l2_degrade_chain`：L2 失败 → 降级到 post_close

**已有测试**：DS-DEV-008 交付了 `tests/test_s9_realtime.py` 13/13 PASS，本单新增 L2 专项测试。

---

## 三、硬边界

- **零写生产业务库**（`fusiontrader.db` 全程 mode=ro 或未碰）
- **仅读实时库**（本单不写任何库）
- **不改 indicators**（R4 单点：指标计算走 `indicators_bridge` 统一入口）
- **R7 只增不改**（新增 `fetch_l2_timeseries` 实现，不删原接口位）
- **不造数（R1）**：主板范围外代码一律 `scope_ok=False`，不硬凑实时
- **降级显式告知（N-5）**：L2 不可用 → source="post_close"、显式事件落 agent 侧日志
- **不判 gate（0/23）**、不触 OOS、不升 admission、不起子代理、不改索引主表（DEV 段自取）
- **单源如实标注**：L2 **仅腾讯单源**，禁称"双源"（PM-088 禁语）

---

## 四、交付物与落点

1. `src/data/realtime/service.py`：`fetch_l2_timeseries` 实现
2. `tests/test_l2_minute.py`：单元测试（≥6 用例）
3. `虚拟团队/流转/交付-DS-DEV-012-L2主板分时激活-开发.md`
4. 台账 DEV 段自取回合号（前最大 DEV-011 → 012）

---

## 五、验收口径（PM 粗评）

- **代码可运行**：`fetch_l2_timeseries` 可导入、可调用
- **主板代码可用**：`sh600000` / `sz000001` 返回 `MinuteSeries`
- **非主板代码降级**：`sz300750` / `sh688981` 返回 `scope_ok=False`
- **单测通过**：`tests/test_l2_minute.py` 全 PASS
- **硬边界合规**：零写库、不造数、不判 gate

---

**依据**：
- `minute.py`、`service.py`（现有代码）
- `裁定-DS-AR-037`（L2 主板仅腾讯单源）
- `S9 放行正式结论-PM.md`（PM-302，2026-11-18）
- DS-DEV-008 交付件（L2 接口位留位说明）

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。