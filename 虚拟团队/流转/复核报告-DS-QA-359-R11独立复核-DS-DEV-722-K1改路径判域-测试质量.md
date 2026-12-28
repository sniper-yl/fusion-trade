# 复核报告：DS-QA-359 R11 独立复核 DS-DEV-722 K-1 改路径判域 · 测试质量 · 第 3 次

【复核报告】
产出会话：测试/质量（独立会话，接续 · R11 唯一合法产出者）
复核对象：DS-DEV-722（#733，attempt 4）｜ 对应复核单：`虚拟团队/流转/派单-DS-QA-359-独立复核-DS-DEV-722-K1改路径判域-测试质量.md` ｜ 本报告 mtime 晚于复核单与被复核交付件，R11.1 时序成立

> **单号** DS-QA-359｜**索引** #734｜**角色** 测试/质量（QA）｜**性质** R11 独立复核（纯只读）
> **被复核单** DS-DEV-722（#733）**attempt 4**｜**复核时 HEAD** `b258b58`｜**施工基线** `d93f942`（`139a8fd` 与 `d93f942` 两目标文件无差异）
> **复核范围** 按派单 R10：补核 C2/C3 与 E6；C1、C4–C10 及 R8 delta 沿用 attempt 2 已过结论，本会话仍对全部判据独立复跑取样
> **结论** **PASS**

## 一、复核结论

| # | 判据 | 结果 | 说明 |
|---|---|---|---|
| C1 | 四件齐 + 五要素指纹 | **PASS** | attempt-4 取件实算指纹与派单 R9/R10 逐行一致：交付 4371B/`caac5be8…`、patch 33890B/`73753097…`、DONE 251B/`61408050…`（stage=dev/attempt=4）+ 证据 8 件（E1/E1b/E1c/E2/E3/E4/E5 沿用 R9，E6 621B/`c40a60fd…` 按 R10）（E1） |
| C2 | patch 解出物 | **PASS** | `git apply --numstat` = 2 文件：`scripts/queue_ticket.py`（M，212/33）+ `orchestrator/v1/tests/test_dev722_k1_path_domain.py`（new，382/0）；无第三文件；无 `queue_monitor.py` / `data/` / 台账本体（E2、E5-c） |
| C3 | clean 树独立 apply | **PASS** | clean 基线 `d93f942` 独立提取后 `git apply --check` rc=0 → `git apply` rc=0；解出两文件与主仓工作区 `cmp` 逐字节一致（rc=0）；新测 **30 passed / 0 failed**（E2） |
| C4 | K-1 判域三态 | **PASS** | 实跑三态：①SL 票正文含 `data/` 与 `SL-*` 单号 + patch 目标 `src/factors/` → 仅告警、0 失败；②纯文档无 patch → 不拦；③DS 票 patch 目标命中 `data/**` / `config/*_connector.json` / `src/factors/` → 判失败；三态全部按设计口径（E3） |
| C5 | 契约兼容 | **PASS** | `check_delivery` 签名与基线 `d93f942` 逐字一致（无破坏性变更），调用方 `scripts/queue_monitor.py:673` 兼容；`_patch_target_paths` 覆盖 `diff --git` / `---` / `+++` / rename / copy，rename/copy 目标路径纳入判域；`_patch_target_paths_via_git` 对 attempt-4 patch 返回 2 个目标路径（E3、E5） |
| C6 | 线别豁免 | **PASS** | `ticket_line()` 对齐 `orchestrator/v1/state_map.py::line_section`：`DS-*`→DS、`SL-*`→SL、其余 UNKNOWN；SL 票正文提及 `SL-*` 单号与 `data/` 路径仅告警不失败（E3、E5-d） |
| C7 | 零写库与零越界 | **PASS** | patch 白名单仅 2 文件；全流程不写 `data/`、不写生产库；复核产物仅落 `_queue/outbox/DS-QA-359.3/` 与 `/tmp` 临时目录 |
| C8 | 回归 | **PASS** | 双树 0 FAILED：clean 树（`d93f942`+patch）63 passed / 3 skipped（skip 因 clean 工作树无 `_queue` 真实样本，属环境性）；主仓 71 passed（含 dev721）（E4） |
| C9 | 报告格式 | **PASS** | 首行 `# 复核报告：DS-QA-359`；`## Evidence Matrix` 七列实值；结论 PASS |
| C10 | 独立性 | **PASS** | 不采信交付件 §三/§四 自述与 PM 粗评结论；全部由本会话独立复跑（clean 提取 apply、cmp、pytest、沙箱判域、双树回归） |

## 二、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python /tmp/qa359-work/e1.py`（md5sum/stat 复算 attempt4 取件 11 件） | 11 件指纹与派单 R9/R10 逐行一致 | _queue/outbox/DS-QA-359.3/E1-取件指纹复算.log | 1798476678 | 1587 | 15197a26af37191ccc2e8ce2e274f6b4 |
| E2 | `git apply --numstat/--check/--apply` + `cmp` + `pytest -q`（clean 树 d93f942） | numstat 2 文件；check/apply rc=0；两文件 cmp rc=0；新测 30 passed 0 failed | _queue/outbox/DS-QA-359.3/E2-patch解出物与clean树apply.log | 1798476748 | 446 | 18f3c562416beef42801c13868c7c9ea |
| E3 | `python /tmp/qa359-work/check_k1.py` + `pytest -q`（K-1 三态/R8） | 三态按设计口径；rename/copy 目标纳入判域；R8 回归通过；30 passed | _queue/outbox/DS-QA-359.3/E3-K1判域三态与R8对照.log | 1798476801 | 2344 | 406d4991cb7a535ec824adec43684603 |
| E4 | `pytest -q` 双树 dev7xx 回归 | clean 63 passed 3 skipped；主仓 71 passed；0 FAILED | _queue/outbox/DS-QA-359.3/E4-C8回归双树.log | 1798476870 | 369 | 195a0129f7b522ab85ee3b9e57d0faba |
| E5 | `git show` 签名对比 + `grep` 调用方 + `_patch_target_paths_via_git` | 签名一致；调用方兼容；目标路径 2 个；line_section 对齐 | _queue/outbox/DS-QA-359.3/E5-契约兼容与线别口径.log | 1798476919 | 2224 | 1dc6750d1a551e155f51ffcbbf82f42d |

## 三、三必答声明

- 数据口径声明：本复核为纯只读 R11 复核，未读写任何生产库或 `data/` 数据，未引入任何复权/数据口径变更。
- 指标来源声明：不涉及指标代码或指标落库，未触碰 `src/factors/` 与 `indicators/`。
- 未成交·未执行记录声明：未执行任何交易，未写入任何交易/持仓记录。

## 四、独立性声明

- 产出会话：测试/质量（独立会话，接续）。
- 本报告不采信 DS-DEV-722 交付件 §三/§四 自述与 PM-1694 粗评结论；全部结论来自本会话独立复跑（E1–E5）。

## 五、备注与观察

1. 派单 §二 C3 写「预期 16 passed」，attempt-4 新测实际 30 例（382 行），实测 **30 passed / 0 failed**——实际数大于派单预期数，非缺陷。
2. clean 树 3 skipped 系 clean worktree 无 `_queue` 真实样本（环境性），非 FAILED；主仓同套 71 passed。
3. R8 基线漂移注记：现网 `scripts/queue_ticket.py` 按 R8 判 seal，clean 入库基线为 `d93f942`；按 PM-1691 R8 口径验收，不视为越权改动。
4. 新测未含 rename/copy 独立用例；本会话以 `check_k1.py` 独立验证 `_patch_target_paths` 与 `_patch_target_paths_via_git` 对 rename/copy 目标路径的覆盖（E3）。

*QA · 2026-12-29 · 复核 DS-QA-359（R11）*
