# 派单 · DS-DEV-722 · K-1 禁改路径：由「全文 grep」改为「patch 目标路径判域 + 本线豁免」· 开发

> **单号** DS-DEV-722｜**索引** #733｜**派单回合** PM-1679（2026-12-27 23:05）
> **角色**：开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **基线**：当前 HEAD（`087f138`）｜**施工对象**：`scripts/queue_ticket.py` + 新测 `orchestrator/v1/tests/test_dev722_k1_path_domain.py`
> **patch 白名单**：仅上述两文件；禁碰 `queue_monitor.py`、`data/`、台账本体、`虚拟团队/纲领/`
> **依据**：监督结论轮次14 G-4 相邻项 + 用户 2026-12-27 点名「seal 第 8 次失败是 K-1 假阳性」；同型先例 PM-1663 C-1；SL-362 台账留痕

---

## §一 问题（可复现）

`_forbidden_domain_refs()` 对**交付件 + patch 全文**做机械 grep，命中三类即判 K-1 失败：
`data/` 路径、`SL-*` 单号 token、`虚拟团队/纲领/*.md` 路径。

**后果**：
- `SL-*` 单的忠实交付件必然引用 `data/`（行情库）与本线 `SL-*` 单号 → **100% 失败**；
- `DS-*` 单在跨线移交时引用 `SL-*` 单号 → 误判；
- 交付件正文说明「禁改路径是 X」这类技术陈述也被判命中（K-1 无法用文字描述自己）。

实测先例：SL-DE-145 第 8 次 seal 失败（21:25）、SL-362、PM-1663 C-1。

## §二 目标（T22-1..T22-4）

- **T22-1**：K-1 判据改为**只判 patch 的目标路径**——解析每个 `diff --git`/`+++ b/<path>` 的 `b/` 目标，命中禁改域才失败：
  - 红线域：`data/**`、`config/*_connector.json`；
  - 跨线域：`SL-*` 单不得改 `scripts/`、`orchestrator/`（DS 代码域）；`DS-*` 单不得改 `src/factors/` 下策略线因子代码（按 `state_map`/线别常量判定，若现无该常量则先落地一个）。
  - **不设** `SL-*` 单号 token、`data/` 文本、纲领路径文本的正文判据。
- **T22-2**：正文中出现上述词只降为 **warning**（写入 seal 输出的 `warnings` 字段或 stderr 前缀 `[warn]`），**不计入 `failed`**，不阻断 seal。
- **T22-3**：无 patch 的纯文档单：K-1 直接 pass（无目标路径可判），不得因正文文字失败。
- **T22-4**：返回结构保持向后兼容——`check_delivery()` 既有调用方读 `(ok, failed_list)` 不变；新增 warning 走附加字段或新函数，不改主签名。

## §三 验收口径

| # | 判据 | 要求 |
|---|---|---|
| A | 回归 | 全仓 `pytest` 与「dev7xx + seam + status_board」相关套件**无新增 FAILED**（贴数字） |
| B | SL 场景 | 构造 SL-* 票 + 含 `data/` 路径与 `SL-*` 单号的交付件与 patch → seal **0 失败**，warning ≥1 |
| C | DS 越界 | DS 票 patch 触 `data/` 或 `config/*_connector.json` → K-1 **失败**（保留拦截力） |
| D | 纯文档 | 无 patch 的交付件含 `data/` 文字 → pass、warning ≥1 |
| E | 兼容性 | `check_delivery()` 签名与既有返回契约不变；`_check_patch`/既有单测全绿 |
| F | 证据 | Evidence Matrix 七列实值（E1–E5），三必答齐，`validate_evidence_matrix=(True, [])` |

## §四 禁止事项

- 禁 `git add .` / `-A`；禁改 `data/`、禁改台账本体、禁改 `虚拟团队/纲领/`（协议条文由 PM 另批）。
- 禁扩大patch 白名单；禁顺手重构 `_check_matrix` 等无关函数。
- 禁把 K-1 改成「永远 pass」——必须保留对 `data/` 与跨线代码域的拦截。

## §五 交付物

1. `交付-DS-DEV-722-K1改路径判域-开发.md`（三必答 + Evidence Matrix 七列）
2. `patch-DS-DEV-722-K1改路径判域-开发.patch`
3. `DONE_DS-DEV-722.md`（stage 写卡片当前阶段，禁写 done）
4. 证据 E1–E5
5. 之后 `seal --tid DS-DEV-722 --role dev --repo-root /home/super/workbuddy/fusion-trade`

*PM · 2026-12-27 · PM-1679 · 派单 DS-DEV-722*

## R7 · PM-1686 原单返工第 2 轮（PM，2026-12-28 12:22，P0，dev）

> 本注记优先。PM-1684 已撤回首轮放行依据。仍是系统线 #733、开发、原两文件，不新立单。不能把首版原样恢复当完成。先核本段与取件表；现场或指纹不符立即停报，不覆盖。

### §零 前置状态核实（PM，2026-12-28 12:22）

| 核查项 | 核查方式 | 结果 |
|---|---|---|
| 白名单、专项 | pre_dispatch_check.sh DS-DEV-722，rc=0 | 非白名单；hm_map 不涉及 |
| 索引 / 台账 | 双表按单号定位；按回合核对 | #733 执行中，#734 暂缓；PM-1683、1684 已纠错 |
| 实物 / 三源 | stat、冻结清单、正式矩阵、Git blob | 首轮交付 12-27 23:10:22，首轮 QA 12-28 06:55:15；三源一致为退回待重交，非验收通过 |

### §一 取件（只读，首轮不改）

# DS-DEV-722 取件指纹（机出，禁止手抄；共 1 个 attempt 目录）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/DONE_DS-DEV-722.md` | 251 | 1798384234 | `071c3f91a3270d427e793f9147b0834f` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/patch-DS-DEV-722-K1改路径判域-开发.patch` | 22510 | 1798383191 | `2fcff0aab9597449cbfb5b3b9d12a772` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/交付-DS-DEV-722-K1改路径判域-开发.md` | 7145 | 1798384222 | `8da44cbcc99f689c4bf6fd1a2916743b` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E1-全量回归.log` | 48767 | 1798384206 | `7aa4d8678fa9229ea7209683d06e0b5b` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E1b-聚焦回归119件.log` | 180 | 1798383538 | `a4634f8b7d19d0380b301384a2e406f7` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E2-新测16件.log` | 99 | 1798383245 | `e5b6563e6b823fb00322deb9d94dac1d` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E3-验收B与C.log` | 5362 | 1798383421 | `af1b6a60e694f93427e8ad1e136b51e9` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E4-验收D-纯文档K1通过告警.log` | 1929 | 1798383244 | `5c1c818074c2f7d760f988c0d276b277` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-722.1/证据-E5-契约兼容.log` | 14 | 1798383245 | `348bf4ccade0fd7e34318c2cfff53047` |

### §二 影响面与基线

- 仓根 `/home/super/workbuddy/fusion-trade`，master `b4d3848`；`scripts/queue_ticket.py` 现场/HEAD 必须同为 `3426d26b0093c3759adea8b59bd1a1d2a884d969`（含 721）。未跟踪 `orchestrator/v1/tests/test_dev722_k1_path_domain.py` 应为 `c7a55f55defd2d457e13b646df6bc9c84b88d8bd`。只在仓内独立开发树重放首轮两文件 patch，首版代码 blob `95d064d5aeab033b55e74271ed22fe8fc613238f` 仅为中间态。禁止对脏主仓直接套整包。留开发树、基线、独立复跑与导出痕迹。
- 限上述两文件：K-1 判域及 warning、check_delivery 与 seal 的原签名/输出兼容、对应测试；E1 双树回归、E2 新测、E3 路径与两段检查、E4 纯文档、E5 契约。交付首屏写影响面，禁改其他检查器、721 逻辑、值班员及其他文件。
- T22-1 更正：原「SL 不得改 scripts/」指系统线脚本。按 `纲领/03-开发规范.md` §⑥-A 第 6 条，直属 `scripts/slde*.py`、`scripts/sld*.py` 的策略线数据工程脚本不是系统线共享工具。只识别已明确归属的本线脚本，不许按单号整票豁免、放开整个目录或把未定路径类推为本线；K-1 过不等于授权改文件。其他边界不动。【适配】Git 2.43 `git apply --numstat -z` 的实际目标路径对照（PM 已核首轮样本 3/1/7），不能按正文或 hunk 内容猜路径。

### §三 验收（原 A–F 全保留）

1. 真样本：只读 `虚拟团队/流转/_queue/outbox/SL-DE-147.1/` 顶层正式文件，**只在隔离副本**比较 seal 前和带 DONE、清单后的复检；旧版仅因两个自动件的单号失败、首版误拦 `scripts/slde147_weekly_snapshot.py`，本轮两段 K-1 都须过且文字提及告警。另核 145、148 首轮补丁目标。仅取路径与检查结果，不执行策略脚本、不判策略交付。若原样本有其他缺陷，分列，不伪称全过；另造完整沙箱跑通盖章与复检。
2. 反例：SL 改共享 `scripts/queue_ticket.py` 或 `orchestrator/`、DS 改 `src/factors/`、任一票改 `data/` 或连接配置均须拦；合法脚本夹带禁改路径仍拦，不写完成回执。不得放松缺补丁或格式闸门。保留首版 16 测并新增上述回归。
3. 全仓与聚焦回归按同基线干净双树、相同环境列数并比 FAILED/ERROR 节点集合；不把既有失败无证归因。禁止接生产库、联网及触发实盘调度。不能安全实跑的项目明报阻断，不宣称达标。

### §五、§七 交接限制

- 仓内独立目录，临时目录也在仓内；禁读写仓外工作文件。只在白名单内施工。经隔离核验后，按原单交接两文件，核对现场前镜像未变才可同步这两处；变化即停报。严禁 `checkout/restore/reset/stash`、操作共享暂存区、commit/push、改票盘工具以绕检、动首轮件/他单件/派单/台账/卡片/索引/纲领或 `data/`。PM 记回合。
- 交付仅 `虚拟团队/流转/_queue/outbox/DS-DEV-722.2/`，用原 §五件名，patch 对本轮干净 HEAD 的**完整两文件增量**，非相对首轮的差量。记录路径、mtime、size、MD5、diff --stat、复现命令。首行 `# 交付：DS-DEV-722`，三必答，标题独占一行 `## Evidence Matrix`，七列 E1–E5 实值。先实跑 `_check_matrix` 和 `orchestrator/v1/orchestrator.py` 的 `validate_evidence_matrix(交付件路径)`，后者须 `(True, [])`。再按原命令 seal，stage=dev；不手造 DONE/manifest，遇阻留证上报，不能为过检改业务文本。未导出到 PM 可读落点即未交付。

### §十 结案锁定

系统线 PM，#733；当前最大 PM-1685，按模板预取 PM-1686（仅为本时点计算，非占号，结案按实测漂移说明）。判据：原 A–F、上述实证、PM 重验、独立 R11 #734、结案评审全过；交付代码仅上述两文件。原 dev 票盘返工，旧回执不复用。

## R8 · PM-1691 口径更正（用户裁定 (a)，2026-12-28 16:45，本注记优先于 R7 T22-1「仅限直属」）

> 更正来源：用户 2026-12-28 拍板按 `纲领/03-开发规范.md` §⑥-A 第 6 条放开 SL 本线脚本子目录，
> 依据三条：①⑥-A 第 6 条按脚本名 `scripts/slde*.py`、`scripts/sld*.py` 定线，原文**未限制层级**；
> ②仓内已入库先例 `scripts/sldev053/run_drift_recalibration.py`、`scripts/sldev054/run_dscr.py`
> （commit `c1599bb`）；③SL-DE-145 第 6 次 attempt 因 `scripts/slde145/sld145_common.py`
> 等 6 个本线命名子目录 .py 被 K-1 判「[SL] scripts/ 跨线代码域」连续 seal 失败（现网 4h23m 饥饿）。

- **口径更正**：`scripts/queue_ticket.py` 的 `SL_OWN_SCRIPT_RE` 由直属限定
  `^scripts/(?:slde|sld)[^/]*\.py$` 改为 `^scripts/(?:slde|sld)[^/]*(?:/[^/]+)*\.py$`，
  放开 **SL 本线命名子目录** `scripts/slde*/**、scripts/sld*/**` 下的 `.py` 脚本（任意层级）；
  **不放开任意子目录**（`scripts/sub/slde147.py` 仍拦）、**不放开非 `.py` 文件**
  （`scripts/slde145/README.md` 仍拦）、不按单号整票豁免、K-1 过不等于授权改文件。
- **新测同步**：`orchestrator/v1/tests/test_dev722_k1_path_domain.py` 新增 4 例 R8 回归
  （本线 slde 命名子目录过／sld 命名子目录过／多层嵌套过／目录内非 .py 拦），
  原 `test_sl_own_script_subdir_blocked`（任意子目录拦）保留；30/30 passed。
- **现网与入库基线不一致**：`scripts/queue_ticket.py` 现网工作树即按本口径判 seal，
  但 DS-DEV-722 代码尚未入库（R11 #734 未放行）；按用户裁定，R11 过后**立即提交入库**；
  期间台账登记「现网代码 ≠ 入库基线」，不得视为已结案/已入库。
- **R11 #734（DS-QA-359）基线漂移**：以本 R8 新口径为准，首轮已过项不重跑，
  仅补核 R8 4 例回归与正则边界；注记见 `派单-DS-QA-359-…` 与首轮复核报告末尾。
