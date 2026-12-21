# 复核报告 · DS-QA-325 · DS-DEV-346 返工 v4（E4 白名单全量·动态归类）· R11 独立复评

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不代签）
**复核对象**：DS-DEV-346 返工 v4（索引 #673）——`orchestrator/v1/drill/m6_e2e_drill.py`（`_external_hb` 重写为四类动态归类）+ `orchestrator/v1/tests/test_m6_346.py`（14 例 / 75 subtests）
**复核单**：`虚拟团队/流转/派单-DS-QA-325-独立复评-DS-DEV-346返工-测试质量.md`（mtime 2026-12-21 00:52）
**报告 mtime**：2026-12-21（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa325/`（B1/B2 轮次留痕、并发写探针、边界探针矩阵；`data/` 不进 git，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方独立重跑得到：`env -i` 净环境全量 pytest **24 轮**（主批 16 + 补跑 8）、真实 root drill `--repeat 3` **5 次跨 3 tick**、repeat 1/2 口径、test_m6_346 14 例逐跑 + **24 路径边界探针矩阵**、patch 四重一致性（MD5 / 反向 / 正向 / 基线应用后逐字节）、残留清点、**以及为定性残存 flaky 自行构造的并发写决定性复现探针（40 次写入 → 同一失败签名）**。不采信 PM/dev 自述。

## 一、Evidence Matrix（命令 + 实测）

| 判据 | 命令（摘要） | 实测 | 结论 |
|---|---|---|---|
| **B1 跨 tick 全量连跑** | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`，主批 r1–r16（06:35:55→06:50:53，跨 06:35/06:40/06:45/06:50 四 tick）+ 补跑 r17–r24（09:38→09:44，跨 09:35/09:40/09:45 三 tick） | **24 轮：22 绿 rc=0（380 passed/89 subtests），2 红 rc=1（r8、r19，均 379 passed + 1 failed，12/13 门）** | 见判据 8 裁定 |
| **B2 演练跨 tick** | 真实 root `--mode explode --keep --repeat 3` ×5（09:40:31/09:43:04/09:45:37/09:48:11/09:50:45，sleep 150s 间隔跨 09:40/09:45/09:50 三 tick） | **5/5 rc=0，13/13 门全 PASS（含 E4/E5/E8），沙箱根 `/tmp/m6drill_explode_*`** | ✅ PASS |
| **B5 门表语义不变** | `--repeat 1` / `--repeat 2` 直跑 | repeat=1：rc=1，**唯一 FAIL=E8**（"需 --repeat ≥3"，E4 PASS）；repeat=2：rc=1，唯一 FAIL=E8，E4 PASS。沿用 PM-1486 修正口径，未要求 repeat=1/2 rc=0 | ✅ PASS |
| **B3 七类漏网放行** | ① test_m6_346 14 passed/75 subtests；② **边界探针矩阵 24 路径直调 `_external_hb`**：bridge 心跳/watchdog/recon、hold/_resolved、tasks/check、tasks/done、tasks/archive、advance_cron.log*/last_rc、history/alarm/wakeup/escalations、host status.json、待转发清单 → 全 True；mismatches=0 | 七类（返工单 §二 #1–#7）全放行，**未扩成全放行** | ✅ PASS |
| **B4 十条真泄漏拦截** | ① TRUE_POLLUTION 原 4 条 + EXTENDED 14 条（receipts/DONE_*、sessions/dev/PENDING_*、tasks/inbox、tasks/test、state/leak_dir、state/evil.jsonl、流转件/台账/索引/派单/纲领）→ 全 False；② 专项探针：`虚拟团队/纲领/04-红线与约束.md`、`虚拟团队/05-台账.md`、`流转/00-任务闭环索引.md`、本复核单 → 全 False | 十条真泄漏全拦截；**白名单未扩成全放行**（权威三读文件仍 FAIL） | ✅ PASS |
| **B6 patch 一致性** | ① MD5：`fefbc36855e1ffa178b40aec3e936a6a` 与派单登记吻合；② 工作区反向 `git apply --check --reverse` rc=0；③ 干净 HEAD `81a7b79` 正向 check rc=0；④ **干净基线应用 patch 后 drill/test 两文件 MD5 与工作区逐字节一致**（`276b054a…` / `b2d42090…`） | 四重一致（比逐 hunk 逐字更强：产物文件级等价） | ✅ PASS |
| **B7 残留** | `find . -name 'm6drill_explode_*'`（仓内，排除 data/）→ **0 个**；`.bak` → 1 个（`scripts/dsde231_postclose_refresh.py.bak`，mtime 12-04，DE-275 时代旧件，**非本单**） | 仓内 0 残留；.bak 为无关旧件 | ✅ PASS |
| **红线核** | R1–R12 + R11.1（`纲领/04` 唯一源）：staged 区 **0 文件**；近 5 提交无 `git add .`/-A 痕迹；`虚拟团队/`+`sessions/`+`state/receipts/**` 保护面经 B4 探针实证未放宽；E3 专名核：v4 新代码段零命中平台专名（唯一 `zcode_app` 出现在 docstring 历史描述行，词表定义行 :83 自指豁免；**B2 run5 实测 E3 门 PASS 独立实证**） | 红线全过 | ✅ PASS |

## 二、关键发现（判据 8：残存 flaky 独立裁定）

**B1 的 2/24 红轮签名完全一致**：rc=1、379 passed + 1 failed、**12/13 门**，失败测试均为 `M6DiagnosticKeepTest`（r8=`test_explode_keep_diagnostic_no_keyerror`，r19=`test_diagnostic_missing_fields_tolerated`）。

**① 门名其实可命名（纠正 PM 粗评「门名被断言窗口截断」的表述）**：截断只发生在测试断言消息 `out[-800:]`（`test_m6_e2e_drill.py:85/105`），**不影响证据留痕**——我的全量输出留痕完整保留了门名与 12/13 结论。可命名性成立。

**② 机制决定性复现（自构造探针）**：`data/dsqa325/probe_catch.py` —— 在 pytest 全量跑的 E4 对拍窗口内，向 `虚拟团队/流转/` 写入一个开工前不存在的新文件（模拟 PM 并发回合活写，40 次）→ **rc=1、同一失败测试、同一 12/13 签名，与 r8/r19 完全一致**。机制钉死：**E4 一级 sha256 对拍含 `虚拟团队/` 整树，其上无白名单分支（B4 要求权威文件必须 FAIL，不得整树放宽）——任何窗口外写入者（PM 并发会话/cron tick/他单测试树）向四棵对拍树的非白名单路径写入或删除，E4 即 FAIL → 12/13 → rc=1**。

**③ r8/r19 归因**：r8 窗口（06:41:33–06:42:30）内 PM 并发会话向流转目录写入 3 文件（347 粗评/索引/QA-326 派单，mtime 落在窗口前后）；r19 窗口（09:38:58–09:40:49）与 09:40:01 cron tick 重叠（tick 向 hold/ 写停单卡片、向 alarm.jsonl 追加——两者均在白名单，但 tick 归档动作对 tasks/test 的删除类写入不在白名单）。两轮的精确写入者无法从 mtime 级完全钉死（写入时刻粒度不足），但**机制类已由探针决定性复现**，与 PM 粗评「tick 竞争、窗口相位相关」定性一致，且补充了 PM 未给出的可命名性与复现路径。

**④ 与 v4 修复范围的关系**：返工单 §二 的 7 类漏网**全部在 state/sessions/tasks 三树**，v4 动态归类对这三树的覆盖经 24 路径探针矩阵验证 **mismatches=0，完全正确**。残存 flaky 是**另一面**：`虚拟团队/` 权威树的无白名单对拍——这**不是 v4 的缺陷**（v4 没被要求也不可能放宽它，B4 明令禁止），是 E4 判据设计固有属性：权威树必须对拍，但权威树必然被并发治理会话写入。

## 三、总裁定：**PASS_WITH_CAVEAT**

v4 修复本体（B2/B3/B4/B5/B6/B7 + 红线）**全部 PASS**；caveat = 判据 8 残存 flaky，按下述**接受条件**登记为已知限制。

**接受条件**（判据 8 选①的落地要求）：
1. 残存 flaky 登记为已知限制：E4 对拍窗口内出现窗口外写入者（PM 并发会话/cron tick）向 `虚拟团队/` 或四树非白名单路径写入/删除 → rc=1/12-13；实测频率 2/24（PM 粗评 2/28，同量级）。**非 v4 白名单缺陷**——探针复现证明机制在白名单之外。
2. **另立修复单**（建议并入或紧随本单结案）：① 修断言窗口（`out[-800:]` → 失败消息输出完整门表，消除「门名不可命名」的表象）；② E4 增加并发写入者感知（窗口内检测到非本单写入时，E4 报 PASS_WITH_CAVEAT 而非 FAIL，或运营侧约束「演练窗口避开 PM 回合写入时刻」）。
3. 本单结案不因 flaky 回边——修复范围（7 类漏网）已完整达成，防放宽（B4）未削弱。

## 四、D 项登记

- **D-1（判据 8 裁定依据）**：残存 flaky 定性 + 接受条件（§三.2）。探针证据 `data/dsqa325/probe_catch_out.txt`（rc=1、probe_writes=40、同一签名）。
- **D-2**：r8/r19 门名可命名（§二.①）——PM 粗评「门名被断言窗口截断」表述修正：截断限于断言消息，证据留痕完整。
- **D-3（复核方自查）**：并发写探针向 `虚拟团队/流转/qa325_probe_concurrent.md` 写入 40 次后已删除（`git status 虚拟团队/` 实测 0 残留）；`/tmp/dsdev326-test-*` 与 `/tmp/m6drill_explode_*` 为测试自产沙箱（`test_m6_e2e_drill.py` setUp 的 tempfile + drill `--keep` 语义），非本单泄漏，按派单 §四「不清理任何残留」保留。
- **D-4**：B1 套件计数 365→380 的来源 = 347 在途测试文件（`test_hold_cleanup_347.py` 新增 + `test_writeback.py` 修改，mtime 12-20 23:55/13:15），按派单 §四「以 patch 为界，忽略 347 在途文件」处理，非本单引入。
- **D-5**：B1 主批 16 轮总时长 06:35:55→06:50:53 = 14 分 58 秒，贴 15 分钟线，补跑 r17–r24 加严执行（合计 24 轮跨 7 tick）。

*测试/质量 · 2026-12-21 · DS-QA-325 · DS-DEV-346 返工 v4 R11 独立复评*
