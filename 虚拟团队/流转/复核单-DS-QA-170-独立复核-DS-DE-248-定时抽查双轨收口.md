# 复核单：DS-QA-170 · 独立复核 DS-DE-248（dsde119 下线流通市值段）

> **复核单号**：DS-QA-170　**索引**：#525　**台账回合**：PM-868
> **派发角色**：PM（系统线）　**承接角色**：测试/质量（独立会话）
> **复核对象**：`交付-DS-DE-248-定时抽查双轨收口-dsde119下线流通市值段-数据工程.md`（DE-252，2026-12-02 09:47~09:52）
> **性质**：R11 独立复核（改动了月度自动作业的判定与输出语义）

---

## §零 前置

- [x] `pre_dispatch_check.sh DS-QA-170` **EXIT=0**
- [x] `DS-QA-170` / `QA-170` 台账与索引 0；#525 空闲
- [x] 交付件已受理：PM 粗评 PASS（PM-868），以下 E1~E7 为粗评独立实测结论，需复核方**重新独立验证，不得采信自述**

## §一 复核对象与改动范围

| 项 | 内容 |
|---|---|
| 唯一改动文件 | `scripts/dsde119_monthly_spotcheck.py`（+13 / −74） |
| 改动内容 | mktcap 段改 `RETIRED`；删除 `neodata_market_cap()`、`spotcheck_mktcap()`、`SRC_MV_EXT`、NeoData `CFG`；summary 增 `mktcap_retired`；复权抽查零改动 |
| 不该动 | `dsde122_monthly_spotcheck.py`、`config/dsde122/exchange_source.json`、`REL_THRESHOLD=0.001`、样本/窗口、unit/timer、历史 run json / marker |

## §二 必核项（E1~E7，逐条命令+输出）

| # | 必核 | 判据 |
|---|---|---|
| **E1** | 去 NeoData | `grep -n 'neodata_market_cap(\|spotcheck_mktcap(\|SRC_MV_EXT' scripts/dsde119_monthly_spotcheck.py` = 0；`RETIRED` 在位 |
| **E2** | 实跑 exit 0 | 独立执行 `--force` → exit 0；`summary.errors=0`、`mktcap_retired=12`；stdout 无 `mv=ERROR` |
| **E3** | 复权未削弱 | 新 run json adjust 12/12 COMPARED/AUDIT；`thresholds` = 0.001 / 0.0005 / 365；`git diff` 常量定义零改动 |
| **E4** | 历史未动 | `md5sum run_20261202_013354.json` = `9f678850d6bfccc1397caecdaccc7838`；`last_run_month.txt=2026-12` |
| **E5** | 边界未越 | `git diff --name-only` 仅 `scripts/dsde119_monthly_spotcheck.py`（`config/monitor_tasks.yaml` 为 12-01 10:40 既有改动，须证明与本单无关） |
| **E6** | 三必答 | 交付件 §三 三项齐备且与源码/运行结果一致 |
| **E7** | 隔离 | 未写库（库 size/mtime/md5 前后一致）、未 sudo、未启停 unit/timer、未 `git add`、`data/` 未入库 |

## §三 自造反例（≥4，禁止只用交付方用例）

| # | 反例（在临时目录/临时副本执行，禁改仓库文件） | 期望 |
|---|---|---|
| **B1** | 将 `neodata_connector.json` 置于缺失态运行 `--force` | exit 0、`mv=RETIRED`、无 ERROR |
| **B2** | 临时副本中 monkeypatch `sina_factors` 抛错 | adjust=ERROR、`errors>0`、**exit 1**（不得被 RETIRED 吞掉） |
| **B3** | `--scheduled` 且 `last_run_month=2026-12` | `[SKIP]` exit 0（月度门槛未回归） |
| **B4** | 临时副本把 `REL_THRESHOLD` 改 0.01 并注入 0.005 偏差样本 | 应判 AUDIT/不判 COMPARED（证明阈值仍生效）；跑完删除临时副本，**仓库文件不得变动** |
| **B5** | `stat`/`md5sum` 对比 `dsde122`、`exchange_source.json`、`fusiontrader.db` | 全未变 |

## §四 只读与取证约束

- ✅ 只读复核：**不得修改**被复核文件、**不得写库**、**不得 `git add/commit/push`**、**不得启停 unit/timer**
- ✅ 报告落 `虚拟团队/流转/复核报告-DS-QA-170-独立复核-DS-DE-248-定时抽查双轨收口-测试质量.md`
- ✅ 取证落 `data/dsqa170/`（不入 git）
- ✅ 台账 **QA 段自取号 `QA-170`**，落盘前 `grep -c '^## 回合 QA-170'` 自证 = 0
- ✅ 结论按「事实 / 推断 / 未知」三层；每条附命令+输出；**禁用「N/N 通过」模糊表述**
- ✅ 与交付件声明不符之处：登记 **CAVEAT**，不直接一票否决，处置权归 PM

## §五 结论与后续

- PASS / PASS_WITH_CAVEAT / FAIL，逐项给证据；
- FAIL 仅限：红线触碰（改库/改文件/造数）、E1~E7 任一不成立、或反例反向触发；
- 复核完成后报 PM，由 PM 结案（预取 **PM-869**）。

## §六 执行提示词

```
① 身份：FusionTrader 虚拟团队 · 测试/质量（独立会话）
② 任务：执行 DS-QA-170 —— 独立复核 DS-DE-248（dsde119 下线流通市值段）
③ 性质：R11 独立复核（只读）
④ 口径：以《复核单-DS-QA-170-独立复核-DS-DE-248-定时抽查双轨收口.md》§二、§三、§四 为准；必核 E1~E7（去 NeoData / --force exit 0 / 复权 12/12 且阈值 0.001 未变 / 历史 md5 不变 / diff 单文件 / 三必答 / 零写库零 sudo 零 git add），自造 B1~B5 反例（B4 阈值变异须在临时副本，禁改仓库），结论按事实/推断/未知三层并逐条附命令+输出。
⑤ 产出：报告落 虚拟团队/流转/复核报告-DS-QA-170-独立复核-DS-DE-248-定时抽查双轨收口-测试质量.md；取证 data/dsqa170/（不入 git）；台账取 QA-170（落盘前 grep 自证 = 0）。
```
