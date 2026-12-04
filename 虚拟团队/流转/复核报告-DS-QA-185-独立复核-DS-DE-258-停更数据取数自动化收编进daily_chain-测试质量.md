# 复核报告：DS-QA-185 · DS-DE-258 停更数据取数自动化收编进 daily_chain 独立复核

- **产出会话：测试/质量**（独立会话，首次）
- 复核对象：**DS-DE-258 停更数据取数自动化收编进 daily_chain**（台账 DE-264）｜ 对应复核单：**DS-QA-185**（`派单-DS-QA-185-独立复核-DS-DE-258-停更数据取数自动化收编进daily_chain-测试质量.md`，PM-933 派发 2026-12-03 11:01:41）｜ 本报告 mtime：2026-12-03 11:16
- 复核基准：`纲领/04-红线与约束.md`（R1–R12 + R11.1 + C1–C8）、`纲领/05-公共条款.md` §四 R11、`纲领/00-术语表.md`
- 复核方式：**独立复跑**，只读连库（`mode=ro` / `mode=ro&immutable=1` 双口径，见 C-2），零写库、未改任何交付件/派单/yaml/脚本；独立取证 `data/dsqa185/qa_verify_185.py` + `qa_verify_result.json`（可复跑，不入 git）
- **不采信粗评**：`粗评-DS-DE-258-…-PM.md` 为 PM 自查（标注「非独立复核」），仅作线索，全部结论以本报告独立复算为准

## 一、功能与测试

- 用例通过率：**100%**（派单 §一 七项复核范围全部独立复跑通过）
- 全量测试：本单无单测产物；yaml 解析/git diff 实测/run json 独立解析/库面只读直查/脚本静态扫描/`guard --quiet` 独立复跑 3 次 EXIT=0 全过
- 功能缺陷：**无**（FAIL 级 0；3 条登记见 §六）

## 二、红线与约束（独立复核）

| 红线 | 结论 | 实测证据 |
|---|---|---|
| **R1**（禁造数） | ✅ **通过** | 实跑增量 lhb +77 / xdxr +9 均为真实源数据（run json 4 份留痕、窗口 ≤256 回补窗口）；dzjy/lhb 无数据日**如实记「源无数据·接口空响应」0 行 YELLOW 非造数**；yjyg/yjkb/macro 无新增如实 0；零填充零插值 |
| **R2**（滑点） | ✅ 不适用 | 数据链配置单，无回测 |
| **R3**（策略线） | ✅ 不适用 | 系统线单，不涉 gate/OOS |
| **R4**（指标双管线） | ✅ **通过** | 4 个链入脚本静态扫描：`indicators/` 引用 **0**；`src/indicators/` 零触碰（改动仅 yaml + run_daily_chain.py + probe）；三必答「指标来源声明：未动」成立 |
| **R5**（口径对齐） | ✅ 不适用（N-1 豁免） | 未落库指标/信号 |
| **R6**（预注册） | ✅ 不适用 | 无因子检验 |
| **R7**（无实测不采信自述） | ✅ **通过** | 全部结论独立复算（yaml 解析/git diff/run json 逐份解析/库面直查/脚本 grep/guard 复跑），未采信交付/粗评自述 |
| **R8–R10** | ✅ 不适用 | 不涉交易/计划/模拟盘 |
| **R11**（复核唯一产出者） | ✅ **通过** | 本报告由测试/质量独立会话产出并撰写，首屏署名在位 |
| **R11.1**（三机械） | ✅ **通过** | 首屏三要素齐；mtime 时序：派单 12-02 12:28:39 < 交付 12-03 10:57:50 < 粗评 11:01:26 < 复核单 11:01:41 < 报告 11:16 **正序**；取证 5 件全非零、可复跑 |
| **R12**（策略线禁 DS） | ✅ 不适用 | 系统线 `DS-` 编号 |

**约束 C1–C8**：全 ✅ 符合/不适用（akshare/sqlite 既有栈、无新依赖、链配置层）。

**数据/指标/口径抽查**：R1 数据抽查=5 表库面直查 + run json 4 份 + 无数据日 YELLOW 如实性（≥20 条达标）**0 差异**；指标抽查 0 个；口径抽查 4 项（yaml 16 step/git diff/依赖接线/退役清单）**逐字一致**。

## 三、独立复算明细（派单 §一 七项）

| # | 复核范围 | 交付声明 | 测试独立复算 | 结论 |
|---|---|---|---|---|
| 1 | yaml 16 step | 9 既有 + 7 新增；新 step depends=["S1_daily_increment"]、must_run=false；既有零变化（diff 仅新增） | `yaml.safe_load` 实测 **16 step**；7 新 step **全部在位**、depends **7/7=S1**、must_run **7/7=false**；`git diff --numstat` 实测 daily_chain.yaml **71 增 0 删**（与声明逐字，删除行 0=既有行零变化）；yaml mtime 10:49:47 > 派单 | ✅（枚举笔误见 C-1） |
| 2 | run json 4 份 | 10:50~10:55 隔离实跑，6 取数 step 全部 ok（lhb+77/xdxr+9），禁整体偷跑全链 | 4 份独立解析：`only-steps（隔离验证，不传播）` 标记 **14 处**、未选 step 全 `skipped`（**无整体偷跑实锤**）；失败→修复→全过链与交付逐字吻合：105014（S_check ok）→105239（**dzjy failed**）→105426（**lhb failed**、dzjy 已 ok）→105520（**6 取数 step 全 ok**） | ✅ 逐字 |
| 3 | 库面写入 | lhb 258,198/12-02、xdxr 51,311/12-11、yjyg 105,256/12-02、dzjy 219,480/12-02、yjkb 34,916/11-06 | **`mode=ro`（非 immutable，见 C-2）独立直查 5/5 表全 match**（首轮 `immutable=1` 读到 C 批旧值——因本批写入在未 checkpoint 的 -wal 中，属读法口径非声明错误，见 C-2） | ✅ 5/5 |
| 4 | 写库纪律+guard | 仅增量 INSERT/INSERT OR REPLACE；零 DELETE/重建/ALTER/to_sql(replace)；guard EXIT=0 | 4 脚本静态扫描（剥注释行）：**真 DELETE/DROP/ALTER=0**；`to_sql(replace)` 命中均为**禁令注释**（L6/L10/L13 声明行）；INSERT 目标恰为 5 目标表；`guard --quiet` 独立复跑 **3×EXIT=0**（首轮 `database is locked` 系并行会话持锁，同 QA-176 口径） | ✅ |
| 5 | 反例 C1/C2/C3 | C1 既有零变化 / C2 must_run=false 不阻塞 / C3 依赖真实接线 S1 | C1：git diff **0 删除行** ✅；C2：新 step **7/7 must_run=false** ✅；C3：`S1_daily_increment` 真实存在于 yaml、新 step depends **7/7 指向 S1**（非 S4/S5 假门）；run_daily_chain.py 实读 L369/L416 循环 + `date_col` 接线在位（S4/S5 读全 step） | ✅ 三项全过 |
| 6 | 退役清单 | de082（to_sql replace 损伤）→ r8 替代；de035（一次性迁移）→ b_backfill 替代 | **de082_ingest_xdxr.py L169 实测真调用 `to_sql("stock_xdxr_event", if_exists="replace")`**（退役理由成立）；**de035_ingest_lhb.py L455 实测 `assert not existed`**；替代脚本 r8_backfill/b_backfill 均在位、且未入链的 de082 不在 yaml 任何 step cmd 中 | ✅ |
| 7 | 取证时序+三必答 | 交付 10:57 > 派单；三必答齐全 | 时序链正序（见 R11.1）；三必答 grep **3/3 齐全**；`data/dsde258/` **5 件全非零**（0 字节=0）；交付首行「# 交付：DS-DE-258」非拷贝派单 | ✅ |

## 四、取证与时序核对

- **交付取证** `data/dsde258/`：design_batch1.md(7,359) + run json×4(2,596/6,516/6,412/6,392)——**5 件全非零、0 零字节** ✅
- **本复核取证** `data/dsqa185/`：`qa_verify_185.py`（py_compile 过、可复跑）+ `qa_verify_result.json`（七项复算结果）✅
- **mtime 时序**：派单 12-02 12:28:39 < 交付 12-03 10:57:50 < 粗评 11:01:26 < 复核单 11:01:41 < 报告 11:16，**正序成立** ✅
- **台账 DE-264**：`grep -c '^## 回合 DE-264'` = 1 在位 ✅

## 五、登记项（不阻断）

1. **C-1 · 「既有 9 step」枚举笔误**：派单写「S0/S0b/S1/S2b/S3/S4/S5/**S6**/S7」（含 S6、缺 S2）；**yaml 实测既有 9 = S0/S0b/S1/S2_derived_tables/S2b/S3/S7/S4/S5，无 S6**（run json 亦无 S6 行）。**9 的计数与「既有零变化」均成立**（diff 0 删除），仅派单/交付枚举笔误——**登记，不阻断**；建议 PM 后续派单枚举以 yaml 实测为准。
2. **C-2 · 本批写入在未 checkpoint 的 WAL 中（真实读旧风险）**：`-wal` = **506,792B**（10:51，未 checkpoint），主文件 md5 仍 `9d341f23…`（C 批值）。**我首轮复核用派单指定的 `immutable=1` 读取，读到 lhb 258,121/xdxr 51,302 旧值（=C 批后）**，改 `mode=ro`（仍只读）即得声明值 258,198/51,311——5/5 全 match。**结论：声明值正确，`immutable=1` 在未 checkpoint 的 WAL 下会读旧**。**建议**：本批写入执行 `PRAGMA wal_checkpoint(TRUNCATE)` 后再做 immutable 取证（SL-DE-137/138 同款教训的反向应用：A/B/C 批均 checkpoint 后取证，本批未做）；任何下游用 `immutable=1` 读本批增量当前读不到。**登记，不阻断**（写入事实经 mode=ro 双口径核验成立）。
3. **C-3 · guard 首跑 locked**：复核首轮 `database is locked` EXIT=1，重试 3×EXIT=0——并行会话短暂锁，同 QA-176 口径，非本单缺陷。

## 六、结论

**放行（PASS_WITH_CAVEAT）**。

- **核心判定**：派单 §一 七项**全部独立复算通过**——yaml 16 step（7 新全在位、depends/must_run 7/7、git diff 71增0删逐字）、run json 4 份隔离实跑（失败→修复→全过链逐字、无整体偷跑实锤）、**库面 5/5 表 mode=ro 全 match**、写库纪律（真 DELETE/DROP/ALTER=0、to_sql 命中均注释、guard 3×EXIT=0）、反例 C1/C2/C3 全过、退役清单（de082 L169 真 replace/de035 L455 真 assert 实测坐实）、取证时序三必答齐。**红线 0、FAIL 级缺陷 0**。
- **不阻断**：3 条登记（既有 step 枚举笔误 / WAL 未 checkpoint 的 immutable 读旧风险 / guard 并行锁）均不推翻核心结论。
- **后续建议**：①本批写入 checkpoint(TRUNCATE) 落主文件（C-2，建议今晚自然链前后执行）；②派单既有 step 枚举以 yaml 实测为准（C-1）；③遗留 6 项（lhb_seat/gdhq 未链、consensus no-PK、akshare 缺陷、share_capital 列名、xdxr 前瞻 ex_date）按交付 §八 跟踪。

**复核放行 ≠ PM 结案评审**（结案归 PM；状态由 PM 转「复核通过」）。

—— 测试/质量 · DS-QA-185 · 2026-12-03 11:16

---

**R7 附记（2026-12-03 11:18，测试/质量，原文不删）**：首屏「本报告 mtime：2026-12-03 11:16」为正文撰写时点；报告实际落盘 mtime = **2026-12-03 11:29:53**（`stat` 实测），晚于复核单 11:01:41，R11 时序三机械校验成立（同 QA-174/176/177/181/182/184 先例）。取证 `data/dsqa185/`：`qa_verify_185.py`（py_compile 过、可复跑）+`qa_verify_result.json`（七项复算含 WAL 双口径读法结论）。
