# 交付 · DS-DEV-012 · L2 主板分时激活（开发）

> **产出会话**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非子代理）
> **任务**：把已就绪的 `src/data/realtime/minute.py`（TencentMinuteParser / L2FreshnessSentinel / 主板白名单）接入 RealtimeService 主流程
> **执行**：2026-11-23 00:2x ~ 00:4x
> **状态**：`fetch_l2_timeseries(code)` + `/api/realtime/l2?code=` 已落地，单测 **7 例全过**（6 核心例 + 1 深市主板例）。零写库、不造数、单源如实标注、降级显式告知。

---

## ⚠️ 首屏 · 三条必读

1. **主板白名单 fail-closed**：仅 sh600/601/603/605、sz000/001/002/003 走腾讯分时；创业板 sz30 / 科创板 sh68 / 北交所 / 未知前缀**不发请求**，直接降级 `source="post_close"` + 显式 `degraded_reason`（R1 不造数）。
2. **单源如实标注**：L2 仅腾讯单源，`single_source_note` 携带「仅腾讯单源（未经第二源交叉验证，禁称双源）」，**绝不称双源**（PM-088）。
3. **零写库**：生产库 md5 `4c3164482ca10697ed6edaf883afd650` 未变；realtime 模块与 `/api/realtime/l2` 路由均无 SQL 写语句。

---

## 一、代码改动（R7 只增不改）

| 文件 | 改动 | 说明 |
|---|---|---|
| `src/data/realtime/service.py` | 新增 `fetch_l2_timeseries(code, wall=None)` | 对外公开入口；复用 DS-DEV-008 已放行的 `fetch_l2_minute`（降级链 / N-5 哨兵 / 三态标记），仅主板返回腾讯分时，其余前缀降级 |
| `web/server.py` | 新增 `/api/realtime/l2?code=` 路由 + `_get_l2_service()` 懒加载 | 暴露分时点数组 + source 三态 + degraded_reason + single_source_note；零 SQL 写语句 |
| `tests/test_ds_dev012_l2_mainboard.py` | 新增单测 | 6 核心例 + 1 深市主板例 |

**未改**：`src/data/realtime/minute.py`（原样复用）、`src/indicators/`、任何既有脚本/裁定/复核报告。

---

## 二、行为规格

| 标的前缀 | fetch_l2_timeseries 行为 | source | 请求 |
|---|---|---|---|
| sh600/601/603/605、sz000/001/002/003 | 返回腾讯分时（N-5 哨兵校验） | realtime / realtime_degraded / post_close（三态） | 发 |
| sz30（创业板）、sh68（科创板） | 盘后兜底 + `degraded_reason`「未实测」 | post_close | **不发** |
| bj / 其它未知前缀 | 盘后兜底 + 显式告知 | post_close | **不发** |

`/api/realtime/l2?code=` 响应含：`code`/`date`/`n_points`/`points[]`（hhmm/price/cum_volume/cum_amount）`/source`/`source_name`/`degraded_reason`/`is_approximation`/`single_source_note`/`scope_ok`/`errors`/`verification_status`。

---

## 三、单测结果（`tests/test_ds_dev012_l2_mainboard.py`）

| # | 用例 | 结果 |
|---|---|---|
| 01 | 沪市主板 sh600000 → 腾讯分时 6 点，source=realtime | ✅ PASSED |
| 01b | 深市主板 sz000001 → 同走腾讯分时 realtime | ✅ PASSED |
| 02 | 创业板 sz300750 / 科创板 sh688981 → 降级 post_close + 显式 reason，**不发请求** | ✅ PASSED |
| 03 | 未知前缀 bj430047 → 盘后兜底 | ✅ PASSED |
| 04 | 单源标注：含「单源」、去否定语后无「双源」主张 | ✅ PASSED |
| 05 | `/api/realtime/l2` 路由：主板返点 / 降级返 post_close 两分支 | ✅ PASSED |
| 06 | 零写库自证：realtime_l2 函数体无 SQL 写语句 | ✅ PASSED |

**结果：7 passed**（`pytest tests/test_ds_dev012_l2_mainboard.py -v`，2.75s）。

---

## 四、零越权与红线自证

| 红线 | 判定 | 证据 |
|---|---|---|
| 零写库 | ✅ | 生产库 md5 `4c316448...` 未变；service.py SQL 写语句=0；realtime_l2 路由函数体无 SQL（test_06） |
| 不造数（R1） | ✅ | 不支持前缀不发请求、points=[]、显式 degraded_reason；不填充 |
| 单源如实标注（PM-088） | ✅ | single_source_note 显式「仅腾讯单源，禁称双源」；test_04 断言无双源主张 |
| 降级显式告知（N-5） | ✅ | 降级链复用 fetch_l2_minute，停帧/非交易时段均带显式 reason，绝不静默 |
| 不改 indicators（R4） | ✅ | 未碰 src/indicators/；minute.py 原样复用 |
| 未起子代理 | ✅ | 本会话无子代理 |
| 未创建复核报告（R11） | ✅ | 未创建/改任何 `复核报告-*.md` |

---

## 五、口径偏差与边界（如实登记）

1. **`fetch_l2_timeseries` 是 `fetch_l2_minute` 的对外命名封装**（非新逻辑）：降级链、N-5 哨兵、三态标记、白名单判定全部复用 DS-DEV-008 已放行实现，本单零新增算法，仅补公开 API 命名 + HTTP 暴露。
2. **既有跨模块测试失败（非本单引入）**：`tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules` 当前失败，成因是 `src/data/realtime/fivelevel_store.py`（**DS-DE-136 块 C，他人 11-22 22:53 产物**，含 CREATE TABLE/INSERT INTO）被该测试的全模块扫描命中。**非本单改动引入**——本单未创建/修改 `fivelevel_store.py`，我改的 `service.py` grep 确认 SQL=0。按 R7 本单不擅改他人文件与测试，**建议另立单由 DS-DE-136 承接方处置**（或守门人裁定该测试白名单）。
3. **`/api/realtime/l2` 需真实网络才能返回实盘分时**：单测用 mock service/fetcher，避免外部依赖与写库；实盘分时数据可用性依赖腾讯端点 + 代理池，交易时段才推进（盘后为 post_close 静态态，显式告知）。
4. **编号**：本单为用户直接指令（无 DS-DEV-012 派单文件），编号沿用用户指定 DS-DEV-012（系统线开发段，前最大 DS-DEV-011）。

---

## 六、产物清单

| 文件 | 说明 |
|---|---|
| `src/data/realtime/service.py` | +`fetch_l2_timeseries(code)` 公开入口 |
| `web/server.py` | +`/api/realtime/l2?code=` 路由 + `_get_l2_service()` |
| `tests/test_ds_dev012_l2_mainboard.py` | 7 例单测（6 核心 + 1 深市主板） |

**复跑**：`python -m pytest tests/test_ds_dev012_l2_mainboard.py -v`

---

## 七、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写复核报告、未起子代理。

**待裁定/后续**：① `fivelevel_store.py`（DS-DE-136）触发的既有 `test_no_db_write_in_realtime_modules` 失败——归属 DS-DE-136 承接方，非本单范围；② 实盘分时端到端验证须交易时段跑（当前单测为 mock，零网络零写库）。

---

*开发 · 2026-11-23 · DS-DEV-012 L2 主板分时激活 · fetch_l2_timeseries + /api/realtime/l2 已落地 · 单测 7/7 全过 · 零写库 · 单源如实标注 · 降级显式告知 · 待独立复核*
