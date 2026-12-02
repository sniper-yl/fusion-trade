# 交付：DS-DE-248 · 定时抽查双轨收口（dsde119 下线流通市值抽查段，仅保留复权抽查）

> **单号**：DS-DE-248（索引 #522 / 派发回合 PM-866）　**角色**：数据工程　**线别**：系统线
> **任务性质**：执行（最小改动 · 单文件）
> **执行时间**：2026-12-02 09:47~09:52
> **状态**：✅ 已交付 —— E1~E7 全过、C1~C4 全过

---

## §一 覆盖范围（R-1~R-5）

| # | 要求 | 结果 |
|---|---|---|
| R-1 | mktcap 段改 `RETIRED`，不再调用 `neodata_market_cap()`；summary 增 `mktcap_retired`；errors 只统计复权异常；控制台不再出现 `mv=ERROR` | ✅ 已改（含删除死的 NeoData 连接器与 mktcap 抽查函数） |
| R-2 | 复权抽查零改动（12 只 / 0.1% / 365 天 / TTL / AUDIT 判据） | ✅ 常量分配行 diff = 0；实跑 12/12 COMPARED |
| R-3 | `data/dsde119/` 既有 run json / marker / cache 不改不删 | ✅ 历史 run md5 与 marker 未变；cache 原为空、本次新增 12 个缓存文件（脚本正常行为） |
| R-4 | `--force` 实跑一次，附命令+输出 | ✅ `run_20261202_094944.json`，exit 0 |
| R-5 | 自造 C1~C4 反例并留证 | ✅ 全过（`data/dsde248/exit_tests.txt`） |

---

## §二 执行结果

### E1 · 代码层去 NeoData

```
$ grep -c 'neodata_market_cap(' scripts/dsde119_monthly_spotcheck.py
0
```

`RETIRED` 字面在位：L11 文档、L134 连接器段注释、L253 `sources.mktcap`、L277/L279 mktcap 分支。**函数定义与调用一并删除**（`neodata_market_cap`、`spotcheck_mktcap` 已无任何调用方，属死代码），故 grep 为 0 行而非「仅剩定义」。

### E2 · 运行层 exit 0（= C1 当前实况）

`config/neodata_connector.json` 不存在的前提下：

```
$ .venv/bin/python scripts/dsde119_monthly_spotcheck.py --force
  sz.301096(small): adj=COMPARED mv=RETIRED
  ...
  sh.603132(large): adj=COMPARED mv=RETIRED
[SUMMARY] {"compared": 12, "audit": 0, "not_run": 0, "errors": 0, "mktcap_retired": 12, "total_codes": 12}
[DONE] run_20261202_094944.json
EXIT=0
```

stdout **无 `mv=ERROR`**；`summary.errors=0`、`mktcap_retired=12`。

### E3 · 复权未削弱

新 run json：adjust **12/12 = COMPARED**（无 NOT_RUN / ERROR）；`thresholds` 仍为 `rel_diff_audit=0.001 / event_jump=0.0005 / window_days=365`。
`git diff -U0 | grep -E '^[-+](REL_THRESHOLD|N_PER_TIER|WINDOW_DAYS|EVENT_JUMP|SINA_CACHE_TTL_SEC)[[:space:]]*='` → **(none)**（diff 里出现的 `REL_THRESHOLD` 只是被删掉的 mktcap 函数体内引用，常量定义未动）。

### E4 · 历史未动

```
$ md5sum data/dsde119/run_20261202_013354.json
9f678850d6bfccc1397caecdaccc7838   # 与改动前 09:47 采集一致
$ cat data/dsde119/last_run_month.txt
2026-12                            # 未变
```

### E5 · 边界未越

```
$ git diff --name-only
config/monitor_tasks.yaml               # 本单前既有（mtime 2026-12-01 10:40，13 行，与本单无关）
scripts/dsde119_monthly_spotcheck.py    # 本单唯一改动
```

### E6 · 三必答

见 §三。

### E7 · 隔离

`git status` 中 `?? data/` = 0；未 `systemctl start/stop/enable/disable`、未改 unit/timer、未 sudo、未写库、未 git add/commit/push。

### 反例 C1~C4

| # | 反例 | 实测 |
|---|---|---|
| **C1** | NeoData 配置不存在（当前实况） | **EXIT=0**，`mv=RETIRED` ×12，无 ERROR ✅ |
| **C2** | monkeypatch `sina_factors` 抛错（复权外部源异常） | adjust=ERROR ×12 → `errors=12` → **[FAIL] exit 1** ✅（mktcap 下线未吞掉复权失败） |
| **C3** | `--scheduled` 且 `last_run_month=2026-12` | `[SKIP] 本月已跑` → **EXIT=0** ✅ |
| **C4** | `stat` 对比 dsde122 与交易所源 | mtime 仍为 2026-11-28 10:18 / 10:17（与 09:47 基线一致）✅ |

完整命令与输出：`data/dsde248/exit_tests.txt`。

---

## §三 三必答

- **数据口径声明**：本轮**未动**任何数据清洗/填充/插值逻辑，**未写生产库**（全流程 `mode=ro`）；只改抽查作业的**分支状态语义**（mktcap：外部源抽查 → RETIRED）。复权抽查口径（12 只确定性选样、0.1% 阈值、365 天窗口、事件跳变 0.05%、sina 缓存 TTL）**零改动**。历史 run json / marker 未改未删。
- **指标来源声明**：本轮**未动**指标计算与双管线口径，未改 `adj_factor`。mktcap 抽查源由「NeoData（已裁撤）」改为 **RETIRED 不再抽查**；流通市值抽查唯一承担方为 **dsde122（17:40，交易所官方 `exchange_official_gbjg`）**，依据 SL-220 / AR-065 v2，本单不新增第三源、不恢复 NeoData、不配置 iFinD。
- **未成交/未执行的处理**：本单不涉及回测/信号，无未成交记录。**未执行项**：未启停 timer、未 sudo、未改 unit；mktcap 段**不再产出可比对结果**（状态如实记 `RETIRED`，不伪造 COMPARED/NOT_RUN）；12 月 `run_20261202_013354.json` 中的 12 条 `mv=ERROR` **作废但原件保留**（R-3）。

---

## §四 边界声明

- ✅ 改动仅 `scripts/dsde119_monthly_spotcheck.py`（单文件）。
- ❌ 未改 `scripts/dsde122_monthly_spotcheck.py`、`config/dsde122/exchange_source.json`（C4 mtime 实证）。
- ❌ 未改阈值/样本数/窗口/AUDIT 判据；未删历史 run json / 台账 / 复核报告。
- ❌ 未改/启停 systemd unit 与 timer；未 sudo；未写库。
- ❌ 未判 gate / admission / OOS / R3 / R6；未写复核报告。
- ✅ 取证落 `data/dsde248/`（`data/` 永不进 git）。

---

## §五 改动文件清单

| 文件 | 状态 | 行号 | 内容 |
|---|---|---|---|
| `scripts/dsde119_monthly_spotcheck.py` | M | L11–13 | 模块文档：mktcap 标注 DS-DE-248 起 RETIRED（依据 SL-220 / AR-065 / dsde122 承担） |
| 同上 | M | L32–38 | 删除已无用的 `urllib.request/error` 导入与 `CFG`（NeoData 凭证路径）常量 |
| 同上 | M | L58–60 | 删除 `SRC_MV_EXT = "neodata_mcp_market_cap"` |
| 同上 | M | L134–135 | 删除 `neodata_market_cap()` 死函数，连接器段注释改为「仅保留复权抽查源 sina」 |
| 同上 | M | L235 | 删除 `spotcheck_mktcap()` 死函数 |
| 同上 | M | L253–257 | `sources.mktcap` 改为 `external=None / status=RETIRED` + 口径注；`summary` 增 `mktcap_retired` |
| 同上 | M | L277–281 | 逐票 mktcap 分支改为静态 `RETIRED`，`mktcap_retired += 1`，不再有 ERROR 分支 |

**取证清单（`data/dsde248/`）**：`run_20261202_094944.json`（R-4 新 run 副本）、`dsde119_fix.diff`（完整 diff）、`exit_tests.txt`（E1~E7 + C1~C4 命令输出）、`acceptance_checks.txt`（E4/E5/E7 机械核对）。

**台账**：本回合 **DE-252**（落盘前 `grep -c '^## 回合 DE-252'` = 0 自证）。

*数据工程 · 2026-12-02 · DE-252 · DS-DE-248 · mktcap 段 RETIRED（NeoData 零调用）· 复权 12/12 COMPARED 零改动 · --force exit 0 · C1~C4 全过 · 单文件改动 · 待 PM 粗评 + R11*

---

> **结案备注（PM-872，2026-12-02 10:1x）**：E5 中“`git diff --name-only` 唯一改动=dsde119”为 **09:47 提交前快照**；实际由 **PM-868**（commit `0424533`，09:55:38）入库，非 DE 自动提交。R11 复核时看到的 `monitor_tasks.py`/`dsde231_postclose_refresh.py` 未提交改动属 **DS-DE-249 在办**（09:55~10:03），非“12-01 既有改动”。以上仅更正归因，结论不变：E1~E7 成立、红线 0。

