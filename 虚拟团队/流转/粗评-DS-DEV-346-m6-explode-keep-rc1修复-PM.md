# 粗评｜DS-DEV-346 · m6_e2e_drill `--mode explode --keep` 首/二轮 rc=1 历史 flaky 修复（PM 自查，非独立复核）· PM

> **单号**：DS-DEV-346 · **索引**：#673 · **粗评回合**：PM-1486 · **承接角色**：开发 · **R11 适用**：是（代码改动，必派 DS-QA-324）
> **粗评时间**：2026-12-20 · **交付件**：`虚拟团队/流转/交付-DS-DEV-346-m6-explode-keep-rc1修复-开发.md`（16:17，11441B）
> **patch**：`虚拟团队/流转/patch-DS-DEV-346-m6-explode-keep-rc1修复-开发.patch`（MD5 `7ed99246bec6a9c05e7092159b61aa5c`，2 文件：`m6_e2e_drill.py` +47/−7、`test_m6_346.py` 新增 4 例）
> **三读一核**：索引 #673 已派发 ✅ 台账 PM-1482/1483 派单 ✅ 交付件 mtime 16:17 晚于派单 ✅ 三源一致 ✅
> **声明**：本件为 PM 自查，非独立复核；R11 独立复核由测试/质量产出（DS-QA-324）。

---

## 一、判据逐项核验（PM 独立实测，不采信自述）

| # | 判据 | PM 实测 | 结论 |
|---|---|---|---|
| 1 | A1 标准 pytest 全绿 | `env -i … pytest orchestrator/v1/tests -q` → **365 passed, 35 subtests in ~57s, rc=0**（串跑 5 轮全绿；并发 2 进程同跑亦全绿） | ✅ 通过 |
| 2 | A2 首轮稳定（**PM 修正判据，见 §三**） | pytest 单例 `test_explode_keep_diagnostic_no_keyerror` **5/5 PASS**（3.9–4.8s）；手工 `--repeat 3` **5 连跑 rc=0** | ✅ 通过（连跑口径） |
| 3 | A3 二/三轮 + rc 门表一致 | `--repeat 3` → rc=0 / **13/13 PASS**（E4 PASS + E8 PASS）；`--repeat 1/2` → rc=1 / **12/13，唯一 FAIL 门 = E8「需 --repeat ≥3」**（设计口径，非 E4） | ✅ 通过 |
| 4 | A4 rc 与门表一致 | 实测：E8 FAIL ↔ rc=1；13/13 ↔ rc=0；**未再出现「13/13 但 rc=1」或反向** | ✅ 通过 |
| 5 | A5 `--keep` 语义不变 | `--keep --repeat 3 --root $R` → rc=0、**57 文件保留**；无 `--keep` → rc=0、**0 文件（已清理）** | ✅ 通过 |
| 6 | A6 patch 双向 check | 干净基线（HEAD 版 drill）正向 `apply --check` **rc=0**；已应用态反向 `-R --check` **rc=0**；工作区 `git diff` 与 patch drill 段**逐字一致**；MD5 与交付件声称**完全吻合** | ✅ 通过 |
| 7 | E4 真实根因消除（决定性） | **并发 2 进程同跑全量 pytest**（复现原 flaky 场景：两进程同时对拍生产 `state/` 树）→ **双双 365 passed rc=0**。修复前该场景必现 12/13 FAIL（QA-323 判据 1 实测 repeat=1/2 rc=1） | ✅ 通过 |
| 8 | 范围边界（不改业务语义） | 逐行读 diff：改动仅 `_external_hb` 白名单扩充（+36 行注释/实现）+ E4 诊断输出显式列 `changed_files` + `tasks/archive/**` git 侧排除。13 门判定逻辑、`main()` rc 聚合、E8 口径、`--keep` 语义**零改动**；`wakeup.py`/`orchestrator.py`/`test_m6_e2e_drill.py`/`safeio.py`/`writeback.py`/DS-DEV-345 现场未动 | ✅ 通过 |
| 9 | 新增测试有效性 | `test_m6_346.py` 4 例逐读：T1 白名单 14 路径、T2 **真泄漏路径 5 条不放行**（`m6_leak.jsonl`/`evil.jsonl`/DONE_X.md/tasks/test/索引）、T3 `/tmp` 假仓库 mock 双层证据（外部活写入 PASS + 本单泄漏 FAIL）、T4 锁定 E8 设计口径。**未放宽成全放行**，E4 拦截能力有回归钉死 | ✅ 通过 |

## 二、根因定位证据核验（先定位后修，R12）

交付件 §二复现矩阵与 PM 实测吻合：修复前 `--repeat 1/2` 的 FAIL 门恒为 E8（`repeat<3` 设计口径，HEAD 原样 `m6_e2e_drill.py:723`），而**真实 flaky 源是 E4**——原 `_external_hb` 只排除 `state/<宿主>/<角色>/status.json`，漏掉同树内 `req/resp/events/host.log` 活写 + cron 5 分钟归档 `tasks/done/*.json`，演练窗口内任一外部写即把 E4 判 FAIL。定位与修复因果一致，非「改测试凑绿」。

## 三、裁决事项

### 裁决 1（PM 派单错误修正）：A2/A3 判据改「连跑口径」，认可 dev 守 §一

- **冲突**：派单 §三 A2 写「`--repeat 1` 连续 3 次 rc=0」、A3「`repeat=2` rc=0」——但 E8 门设计口径是 `--repeat<3 → FAIL（需 ≥3 方可取证）`，**HEAD 原样**。要满足字面 A2/A3 必须改 E8 判定，与同单 §一「不改 13 门表判定逻辑」**直接互斥**。
- **裁决**：**采认可连跑口径**。根因：E8 是 DS-DEV-326 设计的取证门（`--repeat≥3 方可取证`），`repeat=1/2 rc=1` 是**设计口径的正确行为**，不是本单要修的 flaky；本单要修的是「13/13 全过却 rc=1」的 E4 误判。dev 识别冲突、守 §一未擅改 E8、主动上报——**处置正确**。
- **修正后判据**：`--repeat 1/2` → rc=1 且**唯一 FAIL 门必须是 E8**（E4 必须 PASS）；`--repeat 3` → rc=0 且 13/13。PM 实测完全符合（见判据 3）。
- **后续**：R11 判据同步用修正口径，不再要求字面 `repeat=1 rc=0`。

### 裁决 2（登记，不影响本单）：DS-DEV-345 代码入库漏 1 个文件

- 99dae9d（345 结案入库）文件清单为 `orchestrator.py`/`writeback.py`/`test_m6_346`… **5 文件中不含 `test_writeback.py`**，而 345 patch 含该文件 110 行新增（`class WritebackState` + E1–E16 用例，DS-QA-323 判据 2 引用「沙箱隔离 E16 断言在位」）。
- **实证**：`git show 99dae9d:…test_writeback.py` 与 `HEAD` 版均 grep 不到 `class WritebackState`（0 次）；工作区该文件改动与 345 patch 段**逐字一致**（同属 345，非 346 改动）。
- **定性**：345 入库**不完整**（patch 有、commit 无），345 结案链的「R11 判据 2 引用 E16」在 HEAD 上无对应代码。**登记为 345 收口待办**（与「345 待复核」合并处理，本单不代补）。

### 裁决 3（登记）：工作区测试残留，PM 不清理（硬规矩「不顺手修边界外」）

| 残留 | mtime | 性质 | 处置 |
|---|---|---|---|
| `D:/`（0 字节 `fusiontrader.db` + 12K `store_sys_realtime.db` 空壳） | 12-20 13:15 | 345 测试按 Windows 路径解析产生的副作用；**非生产库副本**（0B/12K 无数据），inode 与生产库不同 | 登记不清理；台账既有排除条款「PM 不改 D:/」适用 |
| `orchestrator/v1/m6drill_explode_*`（8 个目录） | 12-20 14:5x | drill 演练 root 残留（`--root` 未指定时落在仓内） | 登记不清理；A5 实测 `--root` 到 /tmp 时 0 残留 |
| `test_writeback.py` 工作区改动 | 12-20 13:15 | **DS-DEV-345 patch 内容**（见裁决 2） | 随 345 收口处理 |

## 四、粗评结论

**粗评通过（PM 自查）**，附三项登记：

1. **A2/A3 判据修正**——原派单字面与 E8 设计口径互斥（PM 写错），改采「连跑口径 + E4 根因消除」；dev 守 §一未擅改门表，处置正确，R11 判据同步修正。
2. **DS-DEV-345 入库缺 `test_writeback.py`**（patch 有、99dae9d 无）→ 登记 345 收口待办，本单不代补。
3. **测试残留 3 类**（`D:/` 空壳、`m6drill_explode_*`、345 patch 内容）→ 登记不清理，按既有排除条款归清理方/345 收口。

**证据链完整**（A1–A6 + 并发决定性复现 + 范围边界逐行核），**建议派 R11 DS-QA-324 独立复核**（判据 1–7 + 修正后 A2/A3 + 裁决 2 的 345 入库缺口核验）。

---

*PM（本会话） · 2026-12-20 · PM-1486 · DS-DEV-346 粗评*
