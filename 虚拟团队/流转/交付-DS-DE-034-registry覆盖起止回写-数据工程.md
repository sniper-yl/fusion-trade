# 交付 · DS-DE-034 · data_source_registry 覆盖起止回写（数据工程）

> **承接角色**：数据工程（独立执行，`PM-099 §六`；本单交付后 PM 粗评 + 附随独立复核）。
> **依据**：`架构判定-阶段0-轮次02-架构.md` §四 遗留② + `数据字典.md` L118 + `DS-DE-008` 六步安全通道。
> **执行**：2026-11-12 21:04 ~ 21:35（含一次回滚重做，见 §六）。

## 〇、首屏人话版（给决策者）

**一句话**：`data_source_registry` 这张「数据源登记表」里，有 **7 行**覆盖起止是空的，本次按「**只有 baostock 补，6 个候选源一律不补**」的区分补上了；**另外 9 行一个字节都没动**。

**这意味着什么**：
- **baostock**（数据源）：它的覆盖区间之前空着，现在填上「**声明值** 1990-12-19 ~ 2026-11-12」——这是**官方声明**（baostock 官网写股票日/周/月 K 线覆盖 1990-12-19 至今），**不是我们实测出来的**，所以在登记表里**明确标注「声明值·未实测」**，状态仍保持「已声明未核实」（`declared_unverified`），**没有升级成「核实通过」（ok）**——因为 baostock 目前连不上、没法实测。
- **DATA-033~038**（6 个候选源）：**一律没有填**覆盖区间，**保持空（NULL）**，只在备注里写明「覆盖起止待实测后填」——因为这些源还没有实测数据，不能瞎填一个区间假装有覆盖（R1 禁造数）。
- **另 9 行**（tdx_local、trade_calendar、stock_meta 等）：**完全没动**。

**要不要做下一步**：**不用做**。本单是一次「登记表补注记」的收尾动作，已经完成。后续若 baostock 恢复可连、或候选源完成实测，再单独回写。

---

## 一、三必答字段

| 字段 | 回答 |
|---|---|
| **是否完成** | 是（仅回写 `data_source_registry` 覆盖起止 + notes 注记；写库走 DS-DE-008 六步） |
| **是否越权** | 否（只碰 `data_source_registry` 一行/表；未改 `src/`；未碰策略线/验证层/gate；未判准入；脚本落 `scripts/`） |
| **是否需后续** | 是（未测完部分）——baostock `cover_end` 本为官方「至今」的滚动概念，登记日取值；候选 6 源覆盖起止待实测后填（notes 已标明）；baostock 实测/状态升级待其恢复可连（DEV-003） |

---

## 二、关键区分（本单核心，未搞错）

用户指令明确：**16 行里 7 行覆盖起止为空，只分三类处理**，绝不混同：

| 类别 | 行数 | 处置 | 禁止 |
|---|---|---|---|
| **baostock**（core） | 1 | **补**「声明值」cover_start/cover_end + notes 写明「声明值·未实测」 | quality_status **不得**升 `ok`（维持 declared_unverified） |
| **DATA-033~038**（candidate） | 6 | **不补** cover，保持 NULL；**只** notes 回写「覆盖起止待实测后填」 | **禁强填** cover_start/cover_end |
| **其余 9 行** | 9 | **零改动**（一个字段都不碰） | — |

---

## 三、声明值来源（联网核实，非自造）

**baostock 覆盖区间声明值**，按 `PM-083`/`PM-098`（禁「没去找就下结论」+ 技术问题须联网核实），实测 baostock 官网官方声明：

- **baostock.com 首页「数据范围说明」**（V0.8.9，2024/05/31）：股票数据 **日/周/月 K 线，时间范围 1990-12-19 至今**；
- **A股K线数据 API 文档**：`query_history_k_data_plus`「能获取 1990-12-19 至当前时间的数据」；`start` 参数**为空时取 2015-01-01**（即数据字典 §二「查询起点＝全历史」所指的**漏史陷阱**）。

故取值：
- **cover_start = `1990-12-19`**（官方声明起点）
- **cover_end = `2026-11-12`**（= 本单登记日；官方「至今」是**滚动概念**，非固定值，故取登记日并如实注明「官方『至今』为滚动概念」）
- **声明性质**：官方声明值，**非实测**；notes 写明「本值未实测（baostock 现挂死，SL-009 §二组1；DEV-003 待实测），quality_status 维持 declared_unverified 不升 ok」。

---

## 四、DS-DE-008 六步安全通道落地

| 步 | 动作 | 证据 |
|---|---|---|
| 1 **备份** | 完整文件备份（纯净副本＝回滚锚点） | `data/de034/backup_20261112_213404/fusiontrader.db`（3,561,607,168 B，md5 `49eb094e45d1ebb92fb2c166ec1c23cc`） |
| 2 **副本验证** | 从纯净备份**另复制**验证副本执行写入，验证通过且**不改备份本体** | `data/de034/copy_verify_20261112_213420/fusiontrader.db`；验证：baostock cover=1990-12-19~2026-11-12、status 仍 declared_unverified；candidate 6 行 cover 仍 NULL；9 行零改动 |
| 3 **前后指纹** | 逐表行数 + 内容 md5 前后对照 | `fingerprint_before_de034.json` / `fingerprint_after_de034.json`；**仅 `data_source_registry` 1 表变化**（rows 16→16、md5 变），**其余 23 表全等** |
| 4 **回滚预案** | 备份可回滚 | manifest 记回滚命令：`cp data/de034/backup_20261112_213404/fusiontrader.db data/fusiontrader.db`；**已实测一次回滚成功**（见 §六） |
| 5 **只碰目标表** | 仅写 `data_source_registry` | 指纹 diff 证实仅此表变化，无越界 |
| 6 **新锚点** | 本单写入后指纹锚点 | `data/fingerprint_after_de034.json`（24 表，data_source_registry 16 行/md5 `a2b9f9bc…`） |

---

## 五、16 行改动前后逐行对照

> 依据：`data/de034/registry_diff_de034.json`（before/after 全字段，可靠）。表内显示关键字段；`NULL` 表示空值。

| # | name | kind | cover_start 前→后 | cover_end 前→后 | quality_status 前→后 | 变动 |
|---|---|---|---|---|---|---|
| 1 | tdx_local | core | 1990-12-19 | 2026-11-06 | ok | **零改动** |
| 2 | **baostock** | core | **NULL → 1990-12-19** | **NULL → 2026-11-12** | declared_unverified → declared_unverified | cover_start,cover_end,notes |
| 3 | trade_calendar | calendar | 2010-01-01 | 2026-12-31 | ok | **零改动** |
| 4 | stock_meta | metadata | 1990-12-10 | 2026-11-03 | ok | **零改动** |
| 5 | stock_st_history | metadata | 2024-11-04 | 2026-10-30 | ok | **零改动** |
| 6 | share_capital | metadata | 2009-12-28 | 2026-11-04 | ok | **零改动** |
| 7 | daily_market_cap | derived | 2010-08-06 | 2026-11-06 | ok | **零改动** |
| 8 | universe_snapshot | derived | 2024-11-29 | 2026-10-30 | ok | **零改动** |
| 9 | DATA-033 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 10 | DATA-034 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 11 | DATA-035 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 12 | DATA-036 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 13 | DATA-037 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 14 | DATA-038 | candidate | NULL → **NULL** | NULL → **NULL** | declared_unverified | notes |
| 15 | stock_daily | core | 2010-01-04 | 2026-11-06 | ok | **零改动** |
| 16 | stock_st_period | metadata | 2010-02-08 | 2026-11-04 | admission: system_only | **零改动** |

**汇总**：16 行，**改动 7 行**（baostock 补声明值 + 6 candidate notes 注记）、**零改动 9 行**。

**notes 回写内容**：
- **baostock**（追加在原有 notes 后）：
  > `… | DS-DE-034(2026-11-12)声明值登记: 覆盖起止=声明值 1990-12-19~2026-11-12。官方声明(baostock.com 首页「数据范围说明」V0.8.9): 股票日/周/月K线 1990-12-19 至今; API query_history_k_data_plus start 缺省 2015-01-01 属漏史陷阱(数据字典§二)。cover_end=登记日(官方「至今」为滚动概念, 非固定值)。本值未实测(baostock 现挂死, SL-009 §二组1; DEV-003 待实测), quality_status 维持 declared_unverified 不升 ok。`
  > **字面补足**（对齐派单 §二 T1 验收1「必须显式标注『覆盖起止=声明值·未实测』」）：再追加 `… | DS-DE-034-字面补足(2026-11-12): 本段即「覆盖起止=声明值·未实测」——cover_start/cover_end 为官方声明值, 非实测; quality_status 维持 declared_unverified 不升 ok。`（终检 baostock notes **含字面「声明值·未实测」**、status 仍 declared_unverified；补足前后指纹 `data/de034/fingerprint_before/after_de034_wordfix.json` diff 仅 registry 1 表）
- **DATA-033~038**（各追加在原有 notes 后）：
  > `… | DS-DE-034(2026-11-12): 覆盖起止待实测后填——candidate 无实测覆盖区间, 本单禁强填, cover_start/cover_end 保持 NULL。`
- **DATA-035 / DATA-036 附加派单 T2 要求的额外备注**（在 DS-DE-034 统一备注后，追加写）：
  - `DATA-035` 追加：`… | DS-DE-034补充(2026-11-12): 源 stock_cyq_em 实测 7 次全败·环境网络不可达, 待网络修复后复测再回填 cover。`（对齐派单 §二 T2「DATA-035 额外标注」）
  - `DATA-036` 追加：`… | DS-DE-034补充(2026-11-12): 接入单 DS-DE-033 在途, 实测后另填 cover。`（对齐派单 §二 T2「DATA-036 额外标注」）
  - 补充写库仍走安全通道：补充前指纹 `data/de034/fingerprint_before_de034_supplement.json` → 写库 → 补充后指纹 `data/de034/fingerprint_after_de034_supplement.json`，**diff 仅 `data_source_registry` 1 表变化**，其余 23 表全等；两行 notes 核验含「DS-DE-034补充」+ 首轮「DS-DE-034(2026-11-12)」标记。

---

## 六、执行过程与一次回滚重做（诚实登记，R1/R7）

- **首次写入（21:09）**：生成备份 `backup_20261112_210941` 并在其上直接验证（污染了回滚锚点），随后写生产库——**复核发现 notes 被重复拼接**（`apply_plan` SQL 用 `notes || ?` 又把完整新值二次拼接）。
- **发现**：21:1x 复核 16 行对照时，见 baostock/candidate notes 长度异常（baostock 超 1000 字符）且原内容出现 2 次。
- **回滚**：从**纯净备份** `backup_20261112_210941`（首轮备份，md5 与写前一致）`cp` 覆盖生产库，生产库 md5 恢复 `49eb094e…`（与写前一致），**首次写入完全撤销**。
- **修复**：`apply_plan` 改为 notes **直接赋完整新值**（build_plan 已基于原 notes 追加标记），不再 `notes || ?` 拼接；备份流程改为**另复制验证副本**（备份本体保持纯净回滚锚点）。
- **重做（21:34/21:35）**：全新纯净备份 `backup_20261112_213404` + 独立验证副本 `copy_verify_20261112_213420`（验证通过，**notes 无重复**）→ 写生产库成功。终检：生产库 7 行 notes **全部无重复**（baostock 560 字符、candidate 163~257 字符），指纹 diff 仅 registry 变化。
- **教训**：写库 SQL 的字符串拼接须在副本验证阶段验证内容形态（不只看断言），不能只看「断言通过」就写生产；已验证副本补做了 notes 无重复检查。

---

## 七、验收判据（对照 DS-DE-008 六步 + 本单要求）

| 判据 | 结果 |
|---|---|
| baostock 补「声明值」并 notes 写「声明值·未实测」 | ✅ cover=NULL→1990-12-19~2026-11-12；notes 明写「声明值·未实测」 |
| baostock quality_status 不得升 ok | ✅ 维持 `declared_unverified` |
| DATA-033~038 一律禁强填 | ✅ cover 保持 NULL，仅 notes 回写「覆盖起止待实测后填」 |
| 另 9 行零改动 | ✅ 对照 9 行全「零改动」 |
| 写库走 DS-DE-008 六步（备份/副本验证/前后指纹/回滚预案/新锚点） | ✅ §四逐条贴证据；回滚已实测成功 |
| 证据落 data/de034/ | ✅ `registry_rows_before/after_de034.json`、`registry_diff_de034.json`、`fingerprint_before/after_de034.json`、`backup_manifest_de034.json`、纯净备份 + 验证副本 |
| 16 行改动前后逐行对照 | ✅ §五 |
| 脚本落 scripts/ 不落 src/ | ✅ `scripts/de034_registry_cover.py`（src/ 未动） |

---

## 八、编号冲突登记（承接角色不能自主消解，如实上报 PM）

⚠️ **发现 `DS-DE-034` 编号被两份不同派单占用**：

| 索引 | 派单文件 | 任务 | 预计回合 |
|---|---|---|---|
| **#136** | `派单-DS-DE-034-registry覆盖起止补齐-数据工程.md` | **registry 覆盖起止回写**（本单，用户指令对应） | `DE-040` |
| **#138** | `派单-DS-DE-034-龙虎榜建表灌库批次-数据工程.md` | 龙虎榜主表灌数 + 席位三表建表零行 | `DE-040`（撞号） |

- **本单执行的是 #136**（registry 覆盖起止回写），与用户当前指令措辞完全一致（baostock 补声明值 / candidate 禁强填 / 9 行零改动 / DS-DE-008 六步 / data/de034/ / 16 行对照）。
- **#138（龙虎榜建表灌库）是另一独立任务**，共用 `DS-DE-034` 号、且同样预计 `DE-040`——**与 #136 撞号**。两份派单均由 PM 立（`PM-143` 立 #136、`PM-146` 立 #138），编号在 `DS-DE` 派单段实扫时都取 `033+1=034`，未避让。
- **承接角色不擅自改号**（编号归 PM 管）：本单按 #136 完成并交付；#138 的编号冲突、以及 `DE-040` 回合号归属，**请 PM 回合末统一裁定**（建议 #138 改号 `DS-DE-035` 或 DE 回合避让，具体由 PM 定）。
- **本单交付不覆盖 #138 范围**：未建表、未灌龙虎榜数、未碰席位三表；只做 registry 覆盖起止回写。

---

## 九、台账回合

- **台账回合**：**`DE-040`**（用户指令「台账预计 DE-040」）。落盘前 `grep -c '^## 回合 DE-040'` = **0**（可用）；落盘后 = **1**。
- **归属说明**：`05-台账.md` 维护权归 PM；本回合按用户指令由承接角色落盘，PM 回合末复核确认归属。
- **索引**：`00-任务闭环索引.md` 由 PM 回合末回写（本单交付）。
- **日志**：`.workbuddy/memory/2026-11-12.md` 追加数据工程段。

## 九、证据文件清单

- `scripts/de034_registry_cover.py`（执行脚本，落 scripts/）
- `data/de034/registry_rows_before_de034.json` / `registry_rows_after_de034.json`（16 行全字段快照）
- `data/de034/registry_diff_de034.json`（16 行改动前后逐行对照，权威）
- `data/de034/fingerprint_before_de034.json` / `fingerprint_after_de034.json`（24 表前后指纹）
- `data/de034/backup_manifest_de034.json`（备份路径/md5/回滚命令）
- `data/de034/backup_20261112_213404/fusiontrader.db`（纯净回滚锚点，md5 `49eb094e…`）
- `data/de034/copy_verify_20261112_213420/fusiontrader.db`（独立验证副本）
- `data/de034/fingerprint_before_de034_supplement.json` / `fingerprint_after_de034_supplement.json`（DATA-035/036 补充前后指纹，diff 仅 registry）
- `data/de034/fingerprint_before_de034_wordfix.json` / `fingerprint_after_de034_wordfix.json`（baostock 字面补足前后指纹，diff 仅 registry）
- `data/fingerprint_after_de034.json`（新锚点）
- 本交付文件