# 复核报告 · DS-QA-070 · 独立复核 DS-DEV-012 L2 主板分时激活 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-070（PM-472 派·系统线·测试/质量段）；台账回合号 **QA-071**（QA-070 已被 SL-QA-029 回合占用，双轨注记，见 §三.4）
> **复核对象**：`交付-DS-DEV-012-L2主板分时激活-开发.md`（交付 2026-11-23 00:36）+ 代码 `src/data/realtime/service.py`（00:31）+ `web/server.py`（00:31）+ `tests/test_ds_dev012_l2_mainboard.py`（00:33）
> **复核单**：`复核单-DS-QA-070-独立复核-DS-DEV-012-L2主板分时激活-测试质量.md`（2026-11-23 09:34）
> **复核执行**：2026-11-23 10:0x~10:1x，本会话独立执行

## 总评：**PASS_WITH_CAVEAT**

C-1~C-6 六项关注点**核心全部独立复算成立**：代码为零新增算法的纯转发封装、单测 7/7 独立复跑全过且零外部依赖、零写库（md5/grep/表写入时间三重核实）、单源标注到位无双源主张、降级链七分支全部显式告知、R7 与零越权坐实。**4 项 caveat 均为「交付与派单规格的偏差」类**（测试文件名、接口字段/错误码与派单块 B 不符），已如实登记，需 PM 裁定是否追认或追改，不影响本单核心功能验收。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | 代码落地完整性与 R7 | ✅ 成立 | `fetch_l2_timeseries` AST 判定为单语句转发（函数体仅 1 条 return）；路由+懒加载在位；minute.py/indicators 窗口零改动 |
| C-2 | 单测真实性与覆盖度 | ✅ 成立 | 独立跑 `pytest -v` **7/7 PASS**；7 例函数与交付件一一对应；mock 注入、零网络零写库结构级确认 |
| C-3 | 零写库 + 红线边界 | ✅ 成立 | 生产库 md5 `4c316448…` 复算未变；service.py 与 L2 路由段 SQL 写语句 grep=0；实时库表窗口零写入 |
| C-3 | 单源如实标注 + PM-088 | ✅ 成立 | `single_source_note`="L2 仅腾讯单源（未经第二源交叉验证，禁称双源）"；去否定语后无「双源」主张；source 取值无第四值 |
| C-4 | 降级链 + N-5 显式告知 | ✅ 成立 | 七分支独立实测：范围外/抓取失败/解析空/停帧/非交易时段全部 post_close + 显式 reason，绝不静默 |
| C-5 | 红线 + R7 + 零越权 | ✅ 成立 | 既有测试失败归属独立核实为 fivelevel_store.py（DS-DE-136），非本单引入；本单未改任何他人文件 |
| C-6 | R11 三机械校验 | ✅ 成立 | mtime 正序（派单→交付→复核单）；首屏署名在；取证可复跑（全部落 `data/dsqa070/`） |

## 二、C-1~C-6 逐项证据（独立复算，不采信交付件自述）

### C-1 代码落地完整性与 R7 合规

- **纯转发封装（AST 机械判定）**：`RealtimeService.fetch_l2_timeseries` 源码经 `ast.parse` 判定，剔除 docstring 后**函数体仅 1 条语句**——`return self.fetch_l2_minute(code, wall=wall)`（取证 `qa_probe.py` 的 `C1_thin_wrapper=True, C1_wrapper_body_stmts=1`）。降级链、N-5 哨兵、三态标记、白名单判定全部复用 `fetch_l2_minute`，**零新增算法**，与交付件 §五.1 自述一致，经独立验证成立。
- **REST 暴露**：`web/server.py` L433-466 `@app.get("/api/realtime/l2")` 路由 + L420-430 `_get_l2_service()` 懒加载在位，响应含 code/date/n_points/points/source/source_name/degraded_reason/is_approximation/single_source_note/scope_ok/errors/verification_status（与交付件 §二 响应字段清单一致）。
- **R7 只增不改**：`src/data/realtime/minute.py` mtime = 2026-11-17 17:25（早于本单派单 11-22 19:50，**本单窗口未动**）；`src/indicators/` 全目录 `find -newermt 2026-11-23` 为空（**本单窗口零改动**）。非 git 仓库，以 mtime 为据。

### C-2 单测真实性与覆盖度

- **独立复跑**：`python -m pytest tests/test_ds_dev012_l2_mainboard.py -v` → **7 passed**（2.79s / 5.76s 两次复跑一致，输出留档 `data/dsqa070/pytest_run.txt`）。
- **7 例函数与交付件 §三 逐条对应**：`test_01`（沪市主板 realtime）、`test_01b`（深市主板 realtime）、`test_02`（创/科创降级不发请求）、`test_03`（未知前缀盘后）、`test_04`（单源标注）、`test_05`（路由两分支）、`test_06`（零写库自证）。覆盖度满足复核单 C-2 七项核对要求。
- **零外部依赖（结构级确认）**：全部用例通过注入 `l2_fetcher` 闭包 / `FakeSvc` 类完成，测试源码无 `requests.get`、无真实端点调用；test_05 用 FastAPI TestClient + mock service（`C2_no_network_in_test=True`）。

### C-3 零写库 + 红线边界

- **生产库 md5 独立复算**：`data/fusiontrader.db` md5 = `4c3164482ca10697ed6edaf883afd650`，**与锚点一致未变**（size 4,002,750,464，mtime 2026-11-22 09:58）。
- **SQL 写语句 grep**：`service.py` 全文 `INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE INTO|executemany|.commit()` = **0**；`web/server.py` L2 路由段（414-466 行）同口径 = **0**。注：server.py 全文 L69/L220 存在 `CREATE TABLE`/`INSERT INTO`，系既有 `postclose_runs` 代码（非本单新增、不在 L2 路由段），与本单无关。
- **实时库表零写入**：`realtime_daily_snapshot` 位于实时库 `store_sys_realtime.db`（生产库无此表），该表 `ingested_at` MAX = 2026-11-20T15:19:46，**早于本单派单**，本单窗口零写入；L2 路径仅内存消费、不写任何库。

### C-3（第二项）单源如实标注 + PM-088 禁语

- **字段实测**：`MinuteSeries.single_source_note` 默认值 = `"L2 仅腾讯单源（未经第二源交叉验证，禁称双源）"`（minute.py L102），经 fetch_l2_timeseries 返回对象实测确认。
- **无双源主张**：含「单源」；去除「禁称双源」否定语后无「双源」字样（`C3_single_source_note.no_dual_claim=True`）。test_04 断言逻辑（含「单源」+ 去否定语后无「双源」）核实成立。
- **三态无第四值**：实测 source 取值集合 ⊆ {`realtime`, `realtime_degraded`, `post_close`}（本次主路径分支覆盖产出 {post_close, realtime}；`realtime_degraded` 仅出现在降级链末档 `fetch_l2_fallback_l1`，属代码既有合法态，非本单引入）。

### C-4 降级链 + N-5 显式告知

独立构造 7 分支实测（取证 `qa_probe.json` 的 `C4_degrade_chain`）：

| 分支 | source | degraded_reason | 显式告知 |
|---|---|---|---|
| 创业板 sz300750（范围外） | post_close | 「创业板（sz30xxxx）L2 端点未实测，按 DS-AR-037 走盘后兜底」 | ✅ |
| 科创板 sh688981（范围外） | post_close | 「科创板（sh68xxxx）L2 端点未实测，按 DS-AR-037 走盘后兜底」 | ✅ |
| 腾讯抓取失败 | post_close | 「腾讯分时抓取失败：…」 | ✅ |
| 解析为空 | post_close | 「分时数据为空」 | ✅ |
| 停帧（N-5 哨兵） | post_close | 「最后点 0930 落后墙钟 6 分钟（≥2 tick）→判断流，显式降级盘后」 | ✅ |
| 非交易时段 | post_close | 「最后点 0935 落后墙钟 355 分钟（≥2 tick）→判断流，显式降级盘后」 | ✅ |
| 正常（盘中） | realtime | null（显式正常态） | ✅ |

`C4_all_branches_explicit=True`：**每级降级均带显式 reason，绝不静默**；`degraded_reason` 经 API 响应显式返回（server.py L458），前端可感知。不发请求证据：范围外三前缀实测 fetcher 调用计数 = 0（`C1_unsupported_no_request=True`，R1 不造数）。

### C-5 红线 + R7 + 零越权

- **未改 indicators / minute.py**：见 C-1 mtime 证据（R4/R7）。
- **未改既有报告/裁定/派单原文**：本会话仅新增取证文件与本报告，未触碰任何既有 `复核报告-*.md`、`裁定-*.md`、派单/交付件原文。
- **既有测试失败归属独立核实**：独立复跑 `tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules` → **FAILED**，报错指向 `fivelevel_store.py`（DS-DE-136 块 C 产物，含 CREATE TABLE/INSERT INTO，11-22 22:53 落盘）。**非本单引入**——本单未创建/修改该文件，交付件 §五.2 已如实登记，本单按 R7 不擅改他人文件/测试，归属建议另立单由 DS-DE-136 承接方处置（或守门人裁定白名单）。留档 `data/dsqa070/pytest_dev008_zero_boundary.txt`。
- **零越权**：本会话全程只读生产库/实时库（mode=ro），未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未改索引主表。

### C-6 R11 三机械校验

| 校验 | 结果 | 证据 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 11-22 19:50:27 < 交付 11-23 00:36:01 < 复核单 11-23 09:34:45 < 本报告（10:1x） |
| ② 首屏署名 | ✅ | 本报告首屏「产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）」 |
| ③ 证据可复跑 | ✅ | pytest 命令、md5 复算、SQL grep、探针脚本全部落 `data/dsqa070/`，命令见 §五 |

## 三、Caveat 登记（如实，需 PM 裁定）

1. **C-1 测试文件名与派单不符**：派单块 C 指定测试文件 `tests/test_l2_minute.py`（≥6 用例），实际交付为 `tests/test_ds_dev012_l2_mainboard.py`（7 例，用例命名与派单列举不同）。**实质覆盖达标**（复核单 C-2 七项核对全部满足），但文件名偏差交付件 §五.4 未登记（其仅登记了编号沿用用户指定）。建议 PM 裁定：追认实际文件名，或要求开发补记偏差说明。
2. **接口响应与派单块 B 规格有偏差**：派单块 B 规范含 `sentinel` 字段与 400/404/503 错误码；实际路由响应**无 `sentinel` 字段**（哨兵判定留在服务层结果对象、未透出到 API body），且**未实现 400/404/503**（缺失 code 参数由 FastAPI 默认 422；范围外返回 200+scope_ok=False 而非 404；降级返回 200+source=post_close 而非 503）。交付件 §二 响应字段清单与实际一致（未列 sentinel），即**交付件如实描述了实际实现，但与派单规格不符**。功能语义未受损（降级信息通过 source/scope_ok/degraded_reason 完整传递），建议 PM 裁定：追认实际实现，或要求开发补齐 sentinel 透出与错误码。
3. **主路径三态实际产出两态**：`fetch_l2_timeseries` 主链降级出口为 `post_close`，`realtime_degraded` 仅出现于降级链末档 `fetch_l2_fallback_l1`（既有代码、非本单引入）。复核单要求核实「三态无第四值」——取值集合核实成立，仅如实说明主路径实际覆盖两态。
4. **编号双轨撞号**：任务号 DS-QA-070 系 PM-472 派单占用（照用）；台账回合号 QA-070 已被 SL-QA-029（SL-DEV-029 复核）回合占用，本回合自取 **QA-071**（前最大 QA-070，grep 无占用），双轨注记，撞号事实报 PM 知悉。

## 四、边界重申

- 本报告为**测试/质量独立复核**结论，**不构成守门人 admitted 裁定**、不判 gate（0/23）、不触 OOS、不升 admission。
- 复核放行 ≠ 派单规格逐项追认：§三.1/§三.2 两项规格偏差的裁定权在 PM。

## 五、可复跑命令

```bash
# 1. 单测独立复跑（7/7 PASS，2.79s）
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest tests/test_ds_dev012_l2_mainboard.py -v

# 2. 生产库 md5 复算（应为 4c3164482ca10697ed6edaf883afd650）
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"

# 3. SQL 写语句 grep（service.py 全文 / server.py L2 路由段，均应=0）
grep -nE "INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE INTO|executemany|\.commit\(\)" src/data/realtime/service.py | wc -l
sed -n '414,466p' web/server.py | grep -nE "INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE INTO|executemany|\.commit\(\)" | wc -l

# 4. 独立探针（降级链七分支/单源标注/三态/零请求，零写库）
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/dsqa070/qa_probe.py

# 5. 既有测试失败归属核实（FAILED，指向 fivelevel_store.py，非本单引入）
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest "tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules" -v
```

## 六、取证清单（data/dsqa070/）

| 文件 | 说明 |
|---|---|
| `qa_probe.py` / `qa_probe.json` / `qa_probe_stdout.txt` | 独立探针：C-1 转发封装 AST 判定、C-2 零依赖结构确认、C-3 单源标注/三态、C-4 七分支降级链、不发请求计数 |
| `pytest_run.txt` | 单测 7/7 PASS 独立复跑留档 |
| `pytest_dev008_zero_boundary.txt` | 既有测试失败归属核实留档（C-5） |

## 七、结论

**PASS_WITH_CAVEAT**。DS-DEV-012 的核心交付（纯转发封装激活、REST 暴露、单测 7/7、零写库、单源标注、降级显式告知、R7 合规）经真独立会话独立复算全部成立，可进入 PM 粗评/结案流程；§三 四项 caveat（两项规格偏差需 PM 裁定、一项状态说明、一项编号双轨注记）已如实登记，不影响核心功能验收。

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-070（回合 QA-071）独立复核 DS-DEV-012 L2 主板分时激活 · 总评 PASS_WITH_CAVEAT · 取证 data/dsqa070/*
