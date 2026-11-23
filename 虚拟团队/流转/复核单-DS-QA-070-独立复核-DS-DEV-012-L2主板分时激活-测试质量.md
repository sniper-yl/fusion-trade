# 复核单 · DS-QA-070 · 独立复核 DS-DEV-012 L2 主板分时激活 · 测试/质量

> **单号**：DS-QA-070（系统线·测试/质量段，前最大 QA-069 → 070）
> **任务性质**：R11 独立复核——真独立会话，非 PM/架构/数据工程/开发自兼、非子代理
> **派发回合**：PM-472（台账）
> **复核对象**：`交付-DS-DEV-012-L2主板分时激活-开发.md`（交付 2026-11-23 00:36）+ 代码 `src/data/realtime/service.py` + `web/server.py` + `tests/test_ds_dev012_l2_mainboard.py`
> **派单人**：PM（PM-472）

---

## 一、复核背景

DS-DEV-012 激活 L2 主板分时（腾讯免费源），把 DS-DEV-008 已就绪的代码框架接入 RealtimeService 主流程：
- 新增 `fetch_l2_timeseries(code)` 公开入口（复用 DS-DEV-008 已放行的 `fetch_l2_minute` + `TencentMinuteParser` + `L2FreshnessSentinel` + 主板白名单 + 降级链 + N-5 哨兵 + 三态标记）
- 暴露 `/api/realtime/l2?code=` REST 接口
- 仅主板白名单（sh600/601/603/605、sz000/001/002/003）返回腾讯分时，创业板/科创板/北交所/未知前缀降级 `post_close` + 显式 `degraded_reason`
- 单源如实标注（L2 仅腾讯单源，`single_source_note` 显式标注，禁称双源 PM-088）
- 单测 7 例全过（主板沪深各 1、创业板/科创板降级、未知前缀降级、单源标注、路由两分支、零写库自证）
- 零写库（生产库 md5 `4c316448...` 未变）、单源如实标注、R7 只增不改、未动 indicators

**PM 已独立核实**：交付件 mtime > 派单、生产库 md5 未变、单测 7/7 PASS、单源标注到位、零写库、R7 合规。

---

## 二、复核关注点（C-1~C-7 逐项核实）

### C-1 代码落地完整性与 R7 合规（核心）
- 核实 `src/data/realtime/service.py` 新增 `fetch_l2_timeseries` 仅为对外命名封装，内部复用 DS-DEV-008 的 `fetch_l2_minute`/`TencentMinuteParser`/`L2FreshnessSentinel`/主板白名单/哨兵/三态标记/降级链，**零新增算法**。
- 核实 `web/server.py` 新增 `/api/realtime/l2?code=` 路由 + `_get_l2_service()` 懒加载，**零 SQL 写语句**。
- 核实原有 `src/data/realtime/minute.py`、`src/indicators/` **一字未改**（R7 只增不改）。

### C-2 单测真实性与覆盖度（核心）
- **独立跑** `pytest tests/test_ds_dev012_l2_mainboard.py -v`，**确认 7/7 全过**。
- 核实 7 例覆盖：主板沪深各 1、创业板/科创板降级、未知前缀降级、单源标注、路由两分支、零写库自证。
- 验证单测使用 mock service/fetcher，**零外部依赖、零网络、零写库**。

### C-3 零写库 + 红线边界（核心）
- **独立复算** 生产库 `data/fusiontrader.db` md5，确认 `4c3164482ca10697ed6edaf883afd650` **未变**。
- 核实 `service.py` grep `INSERT\|UPDATE\|DELETE\|CREATE` = 0，**零 SQL 写语句**。
- 核实 `web/server.py` L2 路由函数体 **无 SQL 写语句**（test_06 自证）。
- 核实 `realtime_daily_snapshot` 表未被 L2 写入（L2 仅读取、不写库）。

### C-3 单源如实标注 + PM-088 禁语（核心）
- 核实 `fetch_l2_timeseries` 返回对象 `single_source_note` 字段含 **"仅腾讯单源（未经第二源交叉验证，禁称双源）"**，**无双源主张**。
- 核实 `test_04` 断言通过：**单源标注含"单源"、去否定语后无"双源"主张**。
- 核实 `source` 三态：`realtime` / `realtime_degraded` / `post_close`，**无第四值**。

### C-4 降级链 + N-5 显式告知（核心）
- 核实降级链复用 `fetch_l2_minute`：停帧/非交易时段/腾讯不可达 → 降级 → `realtime_degraded`/`post_close`，**每级均带显式 reason**，绝不静默。
- 核实 `degraded_reason` 字段在 API 响应中显式返回，前端可感知，**绝不静默失效**。

### C-5 红线 + R7 + 零越权（核心）
- 核实未改 `src/indicators/`、`src/data/realtime/minute.py`（R4/R7）。
- 核实未改既有 `复核报告-*.md`、`裁定-*.md`、派单/交付件原文（R7）。
- 核实 `test_no_db_write_in_realtime_modules` 失败**非本单引入**（系 `fivelevel_store.py` DS-DE-136 产物），已在交付件 §五.2 登记，**本单不擅自改他人文件/测试**。

### C-6 R11 三机械校验（硬条）
- 交付件 mtime `2026-11-23 00:36` > 派单 `2026-11-22 19:51` > 复核单立单，**mtime 正序**。
- 复核报告首屏须标 **"产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）"**。
- 取证可复跑：单测命令、md5 复算、grep 检查、mock 验证，全部落 `data/dsqa070/`。

---

## 三、三档总评（PASS / PASS_WITH_CAVEAT / FAIL）

逐项定级 + 真实证据，**明确本单质量等级**。

---

## 四、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-070-独立复核-DS-DEV-012-L2主板分时激活-测试质量.md`
2. 取证目录 `data/dsqa070/`（独立跑测 + md5 复算 + grep 检查 + mock 验证）
3. 台账 QA 段自取回合号（前最大 QA-069 → 070）

---

## 五、硬边界

- 只复核、不代交付、不改交付件/代码原文（R7）。
- **零写生产业务库/实时库业务表**（复核只读）。
- 不改代码、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表。
- 首屏须标"产出会话：测试/质量（真独立会话）"。

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。