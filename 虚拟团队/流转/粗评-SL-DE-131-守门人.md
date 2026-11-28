# 粗评 SL-DE-131 · gbbq 解析链路 Ubuntu 可用 + gbbq.csv 刷新 + 与 stock_xdxr_event 交叉校验（守门人）

| 项 | 值 |
|---|---|
| 粗评对象 | `交付-SL-DE-131-gbbq解析链路Ubuntu可用与产物刷新-数据工程.md`（mtime 00:37:05，台账 DE-208，索引 #462） |
| 粗评人 | 守门人（派单方，台账 SL-260 回合） |
| **结论** | **PASS · 通过受理检查与粗评 · 按 R11 必派独立复核（SL-QA-108）** |
| 性质声明 | 本粗评为**守门人自查，非独立复核**，不采信为独立结论 |

---

## 一、受理检查（第一道，只查合规与齐全，不判对错）

| 项 | 实测 | 结果 |
|---|---|---|
| mtime 时序 | 交付件 00:37:05 > 派单 00:23:06；取证 gbbq.csv/manifest/base_map_lines 00:32；crosscheck.json 00:35 | ✅ |
| 首屏（三必答） | 产出会话：数据工程 + 单号 SL-DE-131 + 派发角色守门人 SL-259；数据口径/指标来源/未成交三必答齐全（L40-47） | ✅ |
| 交付物齐全（派单 §四） | 交付件 ✅；脚本改动 tdx_parse_a4_gbbq.py ✅ + 新增 slde131_xdxr_crosscheck.py ✅；产物 gbbq.csv + manifest.json + base_map_lines.txt ✅；取证 crosscheck.json ✅；台账 DE-208 ✅ | ✅ |
| 单号归属（§八） | SL-DE-131 → DE 段 → 数据工程承接 | ✅ |

## 二、粗评（第二道，守门人独立抽查）

1. **A 路径可配置化**：SRC/OUT 去 Windows 盘符硬编码，改 `--src/--out` 参数 + `TDX_HQ_CACHE_DIR`/`TDX_GBBQ_OUT_DIR` 环境变量，SRC 缺失 fail-closed；OUT 缺省仓库相对路径；py_compile 通过；fail-closed 实测（不带 --src → `error: 未指定 gbbq 源目录`，退出非 0）；`tdx_parse_a4_gbbq` 无其他调用方，CLI 变更无下游影响 ✅
2. **B 产物刷新**：源 md5 `ed40a7453efcf60b82bb6d34548dc607` = 同步核验值；rows 194,945（旧 194,318）；date_max=20261208 ≥ 2026-11-27（含未来预登记事件，按数据字典 §二「未来事件不参与截断」合规，不参与 as-of 判定）；category=1 64,135；market=2（北交所）白名单外不纳入 ✅
3. **C 交叉校验 PASS（守门人抽查 crosscheck.json）**：P0-1 freshness ok + src_md5 一致；P0-2 11-21~11-27 37/37 命中 miss=0（bj 4 只只记录）；P0-3 11-09~11-20 74/74 命中（bj 2 只只记录）；**未触发 R1 停手**。首轮 `code` 列 int64 推断导致 0 开头深市代码假 miss，交付件如实登记定因、按 R1 停手未写数据、`dtype={"code": str}` 修复后复跑 PASS——处置合规，未掩盖 ✅
4. **D 依赖口径**：派单前置记录「Ubuntu 无 pytdx」与实测不符（`.venv` 与系统 python3 均已装 pytdx 1.72，GbbqReader 导入通过，5.65MB 源 32.5s 解析成功）。以实测为准、无需安装，安装口径备查（`.venv/bin/pip install pytdx==1.72`，requirements.txt 已列） ✅
5. **红线审视**：零写库（全程 ro+query_only）；未改 LOCKED_CONFIG/锁死判据；未引入第三套复权口径（gbbq 仅「除权发生标记」事实型源，逐股比率归 stock_xdxr_event，两源独立未合并，硬规矩 11 遵守）；未消耗 R3/R6 ✅
6. **遗留已如实登记**：索引 #462 行号双占（DS-DE-220 与 SL-DE-131，归 PM 裁定重排）；《48脚本硬编码路径清单》不存在（归 PM 决策是否立项）；dsde125_backfill.py:163 同源缺陷（历史单已结案，本单不顺手修，登记待办） —— 均不阻塞本单结案评审，交付件 §下一步建议已清晰转述 ✅

## 三、R11 判定（公共条款 §四 适用范围表）

| 判据 | 本单 |
|---|---|
| 有代码改动 / 写库变更 / 阈值或判据实质裁定 | ✅ 三条全中（有代码改动：tdx_parse_a4_gbbq.py + 新增 slde131_xdxr_crosscheck.py；C 项交叉校验为新实质判断；gbbq.csv 直接供 route A 成熟度守卫与 dsde125_backfill.py 消费，指导下游写库） |
| → 必派 R11 | **SL-QA-108**（本回合同派，见派单文件） |

## 四、结案评审（本单）→ **不结案，等独立复核报告**

SL-DE-131 交付件齐全、粗评 PASS，但按 R11 必走独立复核。守门人结案评审须在复核报告到账后（mtime 晚于复核单、首屏三要素、可复跑证据）方可进行。

**下一步**：派 `SL-QA-108` 独立复核（测试/质量），必核 A–D 四项 + C 项 R1 停手逻辑 + 首轮误报定因是否属实；预计 12-01 前完成，给 E-1/SL-DE-130 写库留窗口（12-05 前完成，12-09 全链就绪）。
