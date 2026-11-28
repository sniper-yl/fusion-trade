# 交付：SL-DE-131 · gbbq 解析链路 Ubuntu 可用 + gbbq.csv 刷新 + 与 stock_xdxr_event 交叉校验（数据工程）

> **产出会话**：数据工程　**单号**：SL-DE-131（守门人 SL-259 派发，P0）
> **台账回合**：DE-208（落盘前 grep 自证：DE 段水位 207，DE-208 未占用）
> **线别**：策略线（SL-*，单号角色段 DE ✓ 公共条款 §八）
> **执行范围**：派单 §一 A–D 四项；§五 禁止事项全程遵守

---

## 【交付】

**任务对应**：SL-DE-131（§一 A 路径可配置 / B 产物刷新 / C 交叉校验 / D 依赖口径，串行 D→A→B→C）

**线别**：策略线

**改了什么**（git 改动文件清单，均未 commit，结案由守门人统一提交）：
| 文件 | 改动 |
|---|---|
| `scripts/tdx_parse_a4_gbbq.py` | A 项：SRC/OUT 去 Windows 盘符硬编码，改 `--src/--out` 参数 + `TDX_HQ_CACHE_DIR`/`TDX_GBBQ_OUT_DIR` 环境变量；SRC 缺失 fail-closed 报错退出；OUT 缺省 `<仓库根>/data/tdx_parsed/A4_gbbq`（仓库相对可移植）。改动明细见 §A |
| `scripts/slde131_xdxr_crosscheck.py` | **新增**：C 项交叉校验脚本（只读，零写库），证据落 `data/slde131/crosscheck.json`，可复跑 |
| `data/tdx_parsed/A4_gbbq/gbbq.csv` + `manifest.json` + `base_map_lines.txt` | B 项产物（13,943,239 B / 1,996 B / 104,441 B；`data/` 不入 git） |
| `data/slde131/crosscheck.json` | C 项取证（可复跑输出） |

**怎么验收**（可运行、可复核的具体步骤）：
```bash
# 1) A 项 fail-closed：不带参数应报错退出
.venv/bin/python scripts/tdx_parse_a4_gbbq.py          # → error: 未指定 gbbq 源目录
# 2) B 项复跑（幂等重建产物，约 33s）
.venv/bin/python scripts/tdx_parse_a4_gbbq.py --src /home/super/tdx_data/new_tdx/T0002/hq_cache
# 3) C 项复跑（只读生产库 mode=ro+query_only，exit 0=PASS / exit 3=异常停手）
.venv/bin/python scripts/slde131_xdxr_crosscheck.py
# 4) 源二进制指纹核对
md5sum /home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq   # 预期 ed40a7453efcf60b82bb6d34548dc607
```

**自查结果**：上述 4 步全部实测通过（见 §B/§C 实测记录）；生产库零写（全程 `file:...?mode=ro` + `PRAGMA query_only=1`）；未 commit/push。

---

## 三必答

**数据口径声明**：本轮**未动任何数据清洗/填充逻辑**。gbbq 仅为「除权发生标记」的事实型第一手源（数据字典 §九 9.1，单源可入）；逐股比率数值仍归 `stock_xdxr_event`（东财登记源），两源独立未合并。产物仅是 CSV 数据清单 + manifest，**未写生产库任何表**，未触碰 adj_factor 口径（硬规矩 11：未引入第三套复权口径，gbbq cat1 每 10 股参数量纲按 AD-013 不与 cat2/5 股本单位混用）。

**指标来源声明**：本轮**未动任何指标计算**，未触碰 `indicators/`、双管线代码与判据文件；LOCKED_CONFIG/锁死判据零改动。

**未成交/未执行记录**：不涉及回测/信号；全程只读+解析，无交易动作。

---

## §A · 事项 A：路径硬编码治理（改动行清单）

| 位置 | 原文 | 现文 |
|---|---|---|
| 原 L19-20 | `SRC = Path(r"D:\new_tdx\T0002\hq_cache")` / `OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\A4_gbbq")` | 删除；改为 `resolve_paths()`（argparse `--src/--out` > 环境变量 > 默认），优先级与 fail-closed 语义写进 docstring |
| docstring | — | 补 SL-DE-131 可配置化说明 + Ubuntu 侧运行示例 |
| imports | — | 增 `argparse`/`os`；REPO_ROOT/DEFAULT_OUT 常量 |

- 派单 §一.A 建议「纳入《48脚本硬编码路径清单》」：**未检索到该清单文件**（`scripts/`、`虚拟团队/` 下均无），按派单备选口径「如无该清单，不强制新建，仅在本单脚本内完成可配置化」执行，登记为遗留供 PM 决策是否立项统一治理。
- py_compile 通过；fail-closed 实测：不带 `--src` 运行 → `error: 未指定 gbbq 源目录`，退出非 0。
- 脚本调用方检索：`tdx_parse_a4_gbbq` 无其他调用方（一次性探针脚本），CLI 变更无下游影响。

## §B · 事项 B：gbbq.csv 刷新（manifest 摘要）

| 字段 | 值 | 对照 |
|---|---|---|
| 源路径 | `/home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq` | Ubuntu 侧 11-27 同步副本 |
| 源 bytes | **5,653,409** | = 同步核验值 ✓ |
| 源 md5 | `ed40a7453efcf60b82bb6d34548dc607` | = 同步核验值 + 本轮实测 ✓ |
| rows | **194,945** | 11-09 旧产物口径 194,318（+627） |
| **date_max** | **20261208** | ≥ 20261127 ✓（超出部分为**未来预登记事件**：gbbq 本就含已公告未实施事件，数据字典 §二「未来事件不参与截断、不写库」口径已覆盖，不参与任何 as-of 判定） |
| date_min | 19900301 | 与旧产物同起点 |
| category=1 | 64,135 | 旧口径 63,916（+219）；白名单口径（market∈{0,1}）61,795 |
| unique_codes | 6,346 | 旧口径 6,338 |
| market 分布 | 0=117,058 / 1=69,576 / 2=8,311 | market=2（北交所 920xxx）白名单外不纳入（#92 已裁定） |
| CSV bytes | 13,943,239 | utf-8-sig，11-29 00:32 落盘 |
| reader | pytdx.reader.GbbqReader（官方解密键内置，未自研）✓ | 派单 §一.D 红线遵守 |

前置说明：派单记「gbbq.csv 现为 11-09 产物」——实测 `data/tdx_parsed/` 整个目录在迁移后**已不存在**（全仓 find 无任何 gbbq.csv），本单为**全新生成**而非覆盖，验收效果等同（产物落派单指定路径，下游 `dsde125_backfill.py` 的 `GBBQ_CSV` 常量路径恢复有效）。

## §C · 事项 C：与 stock_xdxr_event 交叉校验（P0，R1 约束）

**结论：PASS，未触发 R1 停手**。证据 `data/slde131/crosscheck.json`（可复跑）。

| 校验 | 内容 | 结果 |
|---|---|---|
| 库侧基准 | `stock_xdxr_event` 总行数 / 最晚 ex_date | **51,219 行 / 2026-11-27** = 派单前置值，逐位一致 ✓ |
| P0-1 新鲜度 | manifest date_max ≥ 20261127 且源 md5 = 同步核验值 | ✓ |
| P0-2 增量窗口 11-21~11-27 | 库内实施分配事件（dsde125 口径）41 条，沪深白名单 37 条 | **37/37 全命中 gbbq cat1 ±3 日，miss=0** ✓；bj 4 只白名单外只记录 ✓ |
| P0-3 回归窗口 11-09~11-20 | 76 条（= dsde125 块A「76 个除权事件」口径完全吻合），沪深白名单 74 条 | **74/74 全命中，miss=0** ✓；bj 2 只只记录 ✓ |
| INFO 反向（不判定） | gbbq cat1 11-01~11-27 有记录而库内同日无任何事件 | 74 条，样本含 ETF（159xxx 基金）等——两源覆盖面差异属预期，仅记录 |

**异常判定规则（机械，写死于脚本）**：P0-1 date_max/md5 不达标、或 P0-2/P0-3 沪深白名单事件出现未命中 → `exit 3` 停手报守门人。本轮两轮运行的定性过程见「碰到什么」。

## §D · 事项 D：Ubuntu 侧 pytdx 依赖口径（实测与派单前置不一致，以实测为准）

| 环境 | Python | pytdx | GbbqReader 导入 |
|---|---|---|---|
| 项目 `.venv` | 3.14.10 | **1.72 已装** | ✓ 实测通过 |
| 系统 `python3` | 3.10.12 | **1.72 已装**（`~/.local/lib/python3.10/site-packages`） | ✓ |
| Windows py 3.14 | — | 1.72 | （派单前置记录，本轮未测） |

- 派单前置「系统 python3 与 .venv 均无 pytdx」与 2026-11-29 00:2x 实测**不符**（两处均已装 1.72）。可能为守门人核查时点/PATH 差异；**本单按实测执行，无需安装**。
- 安装口径备查（若未来环境重建）：`.venv/bin/pip install pytdx==1.72`（`requirements.txt` 已含 pytdx，`AGENTS.md` §五 硬依赖 6 包之一）；禁自研 Gbbq 解密、禁改 pytdx 源码（派单 §一.D）。
- pandas 兼容性：`.venv` pandas 3.1.1 下 GbbqReader 解析 5.65MB 源全量成功（194,945 行，32.5s），无兼容性障碍。

---

## 碰到什么

1. **首轮交叉校验误报 ANOMALY（已定因修复，非数据异常）**：首轮 `crosscheck_gbbq` 风格的匹配把 `pd.read_csv` 读回的 `code` 列推断成 int64（`000957`→`957`），0 开头深市代码全量假 miss，两个 P0 窗口同时报异常。**按 R1 立即停手未写任何数据**，先取证定性：`grep` gbbq.csv 原文确认 `001220/20261120/cat1` 记录在案（数据完好）→ 定因 = 校验脚本解析缺陷 → `dtype={"code": str}` 修复 → 复跑 PASS。产物（gbbq.csv/manifest）全程未受影响，两轮源 md5 一致。
2. **旧产物已不在**：`data/tdx_parsed/` 目录迁移后不存在，B 项按全新生成执行（见 §B 前置说明）。
3. **pytdx 前置记录与实测不符**（见 §D），按实测为准、口径备查。

## 下一步建议（不派单、不判 gate，供守门人/PM 决策）

1. **dsde125_backfill.py:163-164 存在同源缺陷**：其 `crosscheck_gbbq()` 同样 `pd.read_csv(GBBQ_CSV)` 无 dtype + `astype(str)`——历史交叉校验中 0 开头深市代码会全部假 miss（只产生多报 miss，不产生漏报）。该单已结案，本单不顺手修（边界外），建议登记待办由 PM 裁定是否返工注记或修脚本。
2. 索引 #462 行号撞号（DS-DE-220 与 SL-DE-131 双占）归 PM 裁定重排；本交付不改主表。
3. 《48脚本硬编码路径清单》不存在，是否立项统一治理硬编码路径，归 PM。
4. date_max=20261208 含未来预登记事件，属 gbbq 固有形态；下游 as-of 消费方（如 route A 成熟度守卫）沿用数据字典 §二「未来事件不参与截断」即可，无需专门处理。

## 遗留/风险

- `scripts/slde131_xdxr_crosscheck.py` 与交付件、脚本改动均未 commit（结案由守门人统一提交；`data/` 不入 git）。
- 索引主表无 SL-DE-131 状态行（归 PM 回写）；本单状态以台账 DE-208 为准。
- 无其他遗留。三必答齐全；零写库、零指标改动、零判据改动、未判 gate/OOS、未消耗 R3/R6。

---

*数据工程 · 2026-11-29 · SL-DE-131 交付（台账 DE-208）· A/B/C/D 四项全落 · C 项 PASS 未触 R1 · 零写库*
