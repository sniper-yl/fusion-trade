# 交付 DS-DE-238 · 派生脚本路径可移植化（定位 + 单日跑通）

```
【交付】
任务对应：DS-DE-238（索引 #494）· 派单回合 PM-792 · 线别：系统线
改了什么：
   修改 0 件——派生链脚本路径已全部 __file__ 推导（DS-DE-227 期已落），**未发现盘符硬编码，与 PM 只读核实一致**
   定位 1 轮——只读 grep + 读代码，复现 PM 结论并核查其他路径假设（cwd/共享模块/上游数据），§根因
   单日跑通 1 轮——de080_derive + slde108 dry-run，§二.3
   库改动——0（零写 PROD；md5 全程 7cc9f484…）
怎么验收：派单 §三-A 1-5 + §三-B R1-R3 逐条实测（§一）
自查结果：A1-5 全过（A2「无写死路径」成立因本就无写死）；反例 R1-R3 全过；R11 待 PM 派
数据口径声明：未写库、未造数；de080_derive 只读 PROD + 写中间产物 limit_marks.pkl
指标来源声明：不涉 indicators/（R4）
未成交/未执行记录：不涉交易
遗留/风险：见 §四（顾问"4 个派生脚本"表述与代码现状不符；探针脚本存在盘符但非派生链）
```

> **台账回合**：DE-238（落盘前 grep 自证 0）
> **完成时间**：2026-11-30 16:1x　**性质**：定位为主（零代码改动）→ 是否 R11 由 PM 定（零改动可简化）

---

## 一、验收门槛逐条

### §三-A 正向门槛

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | 完成真实硬编码点定位，或如实写"未发现" | §根因：复现 PM 核实——7 派生脚本（de080_ingest/de059_×3/slde108_×2/dsde227）盘符行数=0，全 `Path(__file__)` 推导；全仓 `C:\Users` 硬编码集中在探针脚本（probe_adjfactor_*/dsde146_*/data_completion_f1），**非派生链** | ✅ 如实写"未发现" |
| 2 | 涉路径脚本一律 `Path(__file__)` 推导，无写死/cwd/盘符/反斜杠 | 7 脚本 ROOT 均 `Path(__file__).resolve().parents[1]` 或 `.parent.parent`；os.chdir=0；data/ 全基于 ROOT 拼接（§根因表） | ✅ 成立（本就无写死） |
| 3 | 服务器单日（如 11-27）跑通 | de080_derive 单日跑通：产出 `data/de080/limit_marks.pkl` 1427 万行（涨停 230356/炸板 74215/连板分布正常），EXIT=0 | ✅ |
| 4 | 全程零写 PROD（md5 前后一致） | de080_derive（只读+写 pkl）、slde108 dry-run、R2 崩溃 前后 md5 全 `7cc9f484…` | ✅ |
| 5 | 交付件写明单日跑通命令+结果 | §二.3：命令 + 行数/日期 | ✅ |

### §三-B 反例门槛

| # | 反例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | 非仓库根执行（`cd /tmp && python de080.py`） | 路径不受 cwd 影响，正确定位 data/ | de080_derive 从 `/tmp` 跑 → 正确落 `data/de080/limit_marks.pkl`（非 /tmp），EXIT=0 | ✅ |
| R2 | 上游数据缺失（pkl/parquet 不存在） | 明确报错不写库，不静默造空派生表 | pkl+parquet 全缺 → de080_ingest **EXIT=1**（ImportError，崩溃在数据准备 L69，写库步骤前），PROD md5 未变、无新 backup/replica | ✅ |
| R3 | 单日跑后核 md5 | 变化（若有写库）与产出对应，无无关改动 | slde108 dry-run 零写，md5 一致；de080_ingest R2 崩溃不写库，md5 一致 | ✅ |

---

## 二、实现细节

### 2.1 派生链盘符复现（与 PM 核实一致）

| 脚本 | 盘符行数 | ROOT 推导 |
|---|---|---|
| scripts/de080_ingest_limit_marks.py | **0** | `Path(__file__).resolve().parents[1]`（L23） |
| scripts/de059_ingest_a.py | **0** | `Path(__file__).resolve().parent.parent`（L17） |
| scripts/de059_ingest_c.py | **0** | `Path(__file__).resolve().parent.parent`（L16） |
| scripts/de059_ingest_d.py | **0** | `Path(__file__).resolve().parent.parent`（L18） |
| scripts/slde108_st_history_incr.py | **0** | `Path(__file__).resolve().parents[1]`（L24） |
| scripts/slde108_market_cap_incr.py | **0** | `Path(__file__).resolve().parents[1]`（L22） |
| scripts/dsde227_derived_refresh.py | **0** | `Path(__file__).resolve().parents[1]`（L28） |

7 脚本路径写法统一（`ROOT / "data" / ...`），零写死、零 cwd 依赖、零盘符。

### 2.2 其他路径假设核查

- **cwd 依赖**：7 脚本 os.chdir=0，全部 ROOT 相对寻址（§根因表），无 cwd 假设。
- **共享模块路径**：6 派生脚本只 import 标准库+pandas，**无本地模块依赖**，不涉共享模块写死路径。编排器 dsde227 用 `sys.executable -u str(ROOT / "scripts" / 子脚本)` 调用，子脚本路径同样 ROOT 推导。
- **src.data 模块盘符**：`grep [A-Za-z]:/ src/data/` 命中皆为 URL（`cn:`/`https:` 正则误报），非路径硬编码。
- **探针脚本盘符**（非派生链，本单不改）：probe_adjfactor_supplement.py、dsde146_gen_*.py、data_completion_f1_disclosure.py、pre_dispatch_check.sh 等含 `C:/Users/.../python.exe` 硬编码——这些是 Windows 期探针脚本，**不在派生链内**，顾问"4 个派生脚本"所指与派生链无关，本单不改（禁为凑数改无关内容）。
- **上游数据路径**：de080_ingest 读 `WORK/limit_marks.pkl`（WORK=`ROOT/data/de080`，ROOT 推导）；de059 读 `ROOT/data/tdx_parsed/...`；均 ROOT 相对，无写死。

### 2.3 单日跑通

```
命令1（R1 cwd 无关性 + 单日跑通）：
  cd /tmp && python /home/super/workbuddy/fusion-trade/scripts/de080_derive_limit_marks.py
结果：EXIT=0；产出 data/de080/limit_marks.pkl（1.9GB，14274887 行）
  涨停 230356 / 跌停 123455 / 炸板 74215 / 连板分布(前3) 0:14044531 1:168278 2:31376
命令2（R3 slde108 增量 dry-run，从 /tmp）：
  cd /tmp && python /home/super/workbuddy/fusion-trade/scripts/slde108_market_cap_incr.py
结果：EXIT=0；DRYRUN 检测 stock_daily>=11-07 共 15 日，daily_market_cap 缺 0 日（派生表已齐平，无需补）
```

派生表当前水位（派单背景"停 11-06"已过时）：

| 派生表 | MAX(trade_date) | rows |
|---|---|---|
| stock_limit_up / stock_lianban | **2026-11-27** | 230356 |
| stock_zhaaban | **2026-11-27** | 74215 |
| daily_market_cap | **2026-11-27** | 14233267 |
| stock_st_history | **2026-11-27** | 2500782 |

派生表已与日线齐平（11-27），本单单日跑通为**幂等重跑**验证（de080_derive 全历史重算覆盖 limit_marks.pkl，slde108 检测无缺日）。批量回补归第 4 件事，本单不做。

---

## 三、取证清单（`data/dsde238/`）

| 文件 | 内容 |
|---|---|
| `r1_cwd_independence_de080_derive.log` | 从 /tmp 跑 de080_derive 全日志（正确落仓库 pkl、EXIT=0） |
| `prod_md5_before_r3.txt` / `prod_md5_after_r3.txt` | slde108 dry-run 前后 md5（均 `7cc9f484…`） |
| `prod_md5_before_r2.txt` / `prod_md5_after_r2.txt` | R2 崩溃前后 md5（均 `7cc9f484…`） |
| `r2_upstream_missing.log` | pkl+parquet 全缺 → de080_ingest ImportError（EXIT=1，写库前崩溃） |

---

## 四、根因（硬编码定位结论）+ 遗留/风险

### 根因
**未发现盘符硬编码**（与 PM 只读核实完全一致）。派生链 7 脚本路径已全部 `Path(__file__).resolve()` 推导（DS-DE-227 期落地），无写死绝对路径、无 cwd 依赖、无盘符/反斜杠。顾问"修 4 个派生脚本的 Windows 盘符硬编码"表述与代码现状不符——派生脚本盘符行数=0，实际含盘符的是派生链**外**的探针脚本（本单不改）。本单定位 + 单日跑通 + 反例验证，确认路径可移植前提已成立，零代码改动。

### 遗留/风险
1. **零代码改动**：路径可移植本就在位（DS-DE-227 期已改 `__file__` 推导），本单未改任何代码。是否适用 R11 由 PM 判（零改动可简化为定位+实测报告）。
2. **探针脚本盘符未改**：派生链外探针脚本（probe_adjfactor_*/dsde146_*/data_completion_f1）仍含 Windows python.exe 硬编码，但这些非派生链、本单边界外，归探针线自行处理。
3. **派生表已齐平**：派单背景"派生表停 11-06"已过时（现 11-27 与日线齐平），单日跑通为幂等重跑验证。批量回补归第 4 件事。
4. **de080_derive 耗时长**：全历史扫 stock_daily 1427 万行，单次 173.8s；pkl 中间产物 1.9GB。这是既有设计（dsde227 期），非本单引入。
5. **原型 sha256**：`b1988677…` 未变；零前端改动。未 git add/commit（PM 结案提交）；`data/dsde238/` 不入 git；未判 gate/admission/OOS。

**依据**：`派单-DS-DE-238-派生脚本路径可移植化-数据工程.md`（PM-792）§一~§五 + PM 只读核实结论；`scripts/de080_*/de059_*/slde108_*/dsde227_derived_refresh.py` 路径写法实测；`data/dsde238/` 实测日志。

*数据工程 · 2026-11-30 16:1x · DS-DE-238 · 定位未发现盘符硬编码（与 PM 核实一致，顾问表述与代码现状不符）+ 单日跑通 de080_derive 1427 万行 EXIT=0 + R1 cwd 无关/R2 上游缺失不造数 EXIT=1/R3 零写 PROD md5 一致 · 验收 A1-5/B R1-R3 过 · 零代码改动 · R11 待 PM 判*
