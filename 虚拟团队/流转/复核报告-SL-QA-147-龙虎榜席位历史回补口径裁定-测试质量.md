# 复核报告：SL-QA-147 · 独立复核 SL-AR-041 龙虎榜席位历史回补口径裁定

- **产出会话**：测试/质量
- **单号**：SL-QA-147（#5063，策略线）｜**角色**：测试/质量（QA）｜**性质**：R11 独立复核（纯只读）
- **被复核件**：`虚拟团队/流转/交付-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md` 176 行 / MD5 `9626bae6b3ae0ed1ec7af5c22a4844ee`（复核时复算一致）
- **派单件**：`虚拟团队/流转/派单-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md` MD5 `6fce594133de8e187dda0587f4823b38`（复算一致）；本单派单 `派单-SL-QA-147-…-测试质量.md` 3,889 B / MD5 `a3bec8c41600d2aa0d8eac584c4a50cb`
- **前置**：SL-DE-144（55,017 B / `e074e2fa1220ba8e18f5413b52e11dbe`）、DS-AR-025（55,091 B / `6eb738500922ca680723cc1718b8395e`）、SL-QA-146（18,822 B / `c3d25bb2f40d40815a5e37860e3593c2`）——三件复算均一致
- **台账**：`虚拟团队/05-台账.md` 回合 AR-151（交付件行数/MD5 与实物一致）
- **复核时间**：2026-12-27 16:55–17:05｜**复核方式**：主库只读 URI（`mode=ro&immutable=1`）独立重算 + `/tmp` 独立 DDL dry-run + 逐件 MD5 复算；未写库、未改现役表、未构造因子、未跑回测/OOS、未消耗 R3

---

## 一、结论

- **判定**：**PASS_WITH_CAVEAT**
- **C1–C8**：C1 PASS｜C2 PASS_WITH_CAVEAT｜C3 PASS｜C4 PASS_WITH_CAVEAT｜C5 PASS｜C6 PASS｜C7 PASS｜C8 PASS_WITH_CAVEAT
- **阻断性**：无阻断结案的 CAVEAT。4 条非阻断事项须在 SL-DE-145 开工前落实（见 §四），其中 CAVEAT-1（uid 后缀示例与首段规则不一致）为唯一需在派单前澄清的口径问题。

---

## 二、逐项复核记录（C1–C8）

| # | 判据 | 结果 | 独立复核方法与结论 |
|---|---|---|---|
| C1 | 四项裁定逐条有结论、四列齐全 | **PASS** | 逐节核 §一 裁定表 + §二 细则：seat_uid 基 / AR-025 续期 / 席位类型枚举 / DDL 四项均有「结论 / 依据 / 风险 / 对 SL-DE-145 硬约束」四列，无「视情况」；§二.1–§二.4 与 §一 一一对应 |
| C2 | seat_uid 规则可执行，冲突/伪码/O-2 处置一致 | **PASS_WITH_CAVEAT** | 规则唯一：`S+OPERATEDEPT_CODE`；机构专用码 0→`S0`；伪码 `10000128629`/`99999`→NULL 且行保留；空码→NULL 计入未归一；同码异址（10140801 厦门文康路/杏林东路）不拆 uid、走 alias relocate/manual；O-2（10066490 平安证券(机构专用席位)）→`S10066490`+brokerage，与我独立复算的 QA-146 E6 证据逐字一致。**CAVEAT-1/6 见 §四** |
| C3 | 续期规则不引入前视、alias 现 0 行实测 | **PASS** | 法人合并换新 uid、历史行禁止回填（防未来事件注入）；迁址/更名不换 uid；alias `valid_from/valid_to` 左闭右开时点匹配；0.5% 未归一门槛与 DS-AR-025 §四 一致；alias_type 分工覆盖 identity/normalize/rename/relocate/merger/entity_change/manual。实测 alias 表 0 行（只读复算） |
| C4 | DDL dry-run 证据成立 | **PASS_WITH_CAVEAT** | 独立 `/tmp/sqa147_dryrun.db` 重跑 §三 DDL：19 列、五要素主键（code/trade_date/reason/direction/rank）、5 索引+autoindex；首跑 4 行、重跑仍 4 行；负例 4/4 拒收（as_of≤trade_date、机构专用错标、rank 越界、北交所码）；`seat_uid` 查询走 `idx_lhb_seat_hist_uid_date`。§三 与 `/tmp/slar041_ddl.sql` 归一化后**逐字节一致**（E5 MD5 `633f809ec7ccd73d549bc61fa05cfd1f` / 3,300 B 精确匹配）。**CAVEAT-3 见 §四** |
| C5 | 验收判据可执行/可证伪 | **PASS** | §五 列 11 条，逐条可执行、可证伪（覆盖率/行数对账/uid 唯一性/伪码计数/as_of 抽样/多原因组数/未归一占比/alias 流程/零写现役表/回滚演练/幂等重跑）。标题「≥8 条」与实际 11 条不符，属笔误（CAVEAT-4，不阻断） |
| C6 | 只读零越权 | **PASS** | 生产库 `fusiontrader.db`（只读 URI）mtime 2026-12-25 22:36:57（早于交付 12-27 16:39）；`stock_lhb_seat_history` 不存在于生产库；现役 seat 9,418 行 / alias 0 行与交付声明一致；`src/` 无因子构造、无回测/OOS 产物 |
| C7 | 编号/索引/台账一致 | **PASS** | 索引 #5062 = 待复核、#5063 = 已派发；台账 AR-151 回合标题/交付件 MD5/行数与实物一致；交付件声明的派单/DE-144/AR-025/QA-146 四件 MD5 全部复算一致 |
| C8 | 证据矩阵机检与未决登记 | **PASS_WITH_CAVEAT** | `orchestrator.v1.orchestrator.validate_evidence_matrix` 返回 `(True, [])`；E4 产物 `/tmp/slar041_dryrun.db` 的 size/MD5/mtime 与声明精确一致；E5 内容在 `/tmp/slar041_ddl.sql`（MD5 一致）但声明路径不符；E1/E2/E6 声明路径 `~/workspace/sl-ar-041/` 在本机不存在，其实质数值已逐项独立复现（见 §三）。未决问题 §六 已登记 O-4 口径、法人段清单、限流未压测。**CAVEAT-2 见 §四** |

---

## 三、独立验证证据（关键数值逐项对拍）

| 项目 | 交付件声明 | 独立复算（只读主库 / /tmp） | 结果 |
|---|---|---|---|
| `stock_lhb_seat` 行数/交易日/席位名 | 9,418 行 / 15 日（2026-11-11~12-01）/ 1,278 名 | 9,418 / 15（2026-11-11~12-01）/ 1,278 | 一致 |
| `seat_type` 分布 | brokerage 7,514 行（79.8%，1,277 名）/ institution 1,904 行（20.2%，仅「机构专用」1 名） | 7,514 / 1,277 名；1,904 / 1 名 | 一致 |
| 沪深股通误归 | 深股通专用 490 + 沪股通专用 404 = 894 行归 brokerage；另 深股通投资者 8、沪股通 4 | 490 + 404 = 894；8 / 4 | 一致 |
| 历史异名 | 机构投资者 8、机构 4 等归 brokerage | 机构投资者 8、机构 4 | 一致 |
| `buy_amt` 空值 | 2,175 行 | 2,175 | 一致 |
| `as_of ≤ trade_date` | 0 行 | 0 | 一致 |
| `stock_lhb_seat_alias` | 0 行 | 0 | 一致 |
| hm_map | 127 行 / 50 hm_name；席位名精确命中 47/127 | 127 / 50；`hm_map.seat_name` 精确命中 47/127 | 一致 |
| portrait | 38 行 / 1 日（trade_date 2026-11-11，as_of 2026-11-19） | 38 / 1（2026-11-11，2026-11-19） | 一致 |
| label_dict | 318 行 | 318 | 一致 |
| 五要素主键唯一性 | 新表 PK；现役表可平迁 | 现役表按五要素分组重复组 = 0；rank 全在 1~5；无 bj. 行 | 一致 |
| DDL dry-run | 4 行→重跑 4 行；负例 4/4 拒收；19 列/5 索引；uid 走索引 | 同左（独立 `/tmp/sqa147_dryrun.db`） | 一致 |
| §三 DDL vs dry-run DDL | E5 `ddl_draft.sql` 3,300 B / `633f809e…` | 归一化（去注释/空白）逐字节一致；`/tmp/slar041_ddl.sql` 同 MD5/同 size | 一致 |
| 零写库 | 现役三表零触碰 | 生产库 mtime 12-25 22:36:57；无 history 表；行数未变 | 一致 |
| 引用指纹 | 派单 4,393 B `6fce5941…`；DE-144 55,017 B `e074e2fa…`；AR-025 55,091 B `6eb73850…`；QA-146 18,822 B `c3d25bb2…` | 四件复算全部一致 | 一致 |
| 证据矩阵机检 | `(True, [])` | `validate_evidence_matrix` → `(True, [])` | 一致 |

---

## 四、发现与建议（CAVEAT 清单）

1. **CAVEAT-1（不阻断结案；须 SL-DE-145 开工前澄清）**：§二.1 定义正常码 `seat_uid='S'+OPERATEDEPT_CODE`（无后缀），§二.2 法人合并示例写「合并前 `S10025080-1`、合并后 `S10025080-2`」，同时要求「历史行保留旧 uid、禁止回填新 uid」——首段是否补 `-1` 存在两种读法。建议明确：**首段保持 `S<code>`（无后缀），新法人段用 `S<code>-2`**；或说明 `-1` 仅用于新切分序列，避免 SL-DE-145 对历史行回填后缀而违反防前视条款。
2. **CAVEAT-2（不阻断结案；须归档后可复评）**：Evidence Matrix E1/E2/E6 声明产物在 `~/workspace/sl-ar-041/`，该目录在复核机不存在；E5 声明路径为 `~/workspace/sl-ar-041/ddl_draft.sql`，实际内容在 `/tmp/slar041_ddl.sql`（MD5/size 精确一致）；仅 E4 `/tmp/slar041_dryrun.db` 精确匹配。实质数值已全部独立复现，不构成结论性缺陷，但 E1/E2/E6 原始产物缺失会使后续复评无法复跑证据链，建议由架构把 6 件证据归入 `虚拟团队/流转/` 可复跑路径或在报告中更新实际路径。
3. **CAVEAT-3（不阻断结案；SL-DE-145 实现注意）**：§三「幂等 upsert 模板」写作 `… = excluded.*`，该写法不是合法 SQL（SQLite 不支持 `SET 列=excluded.*` 多列赋值）；dry-run 脚本实际使用逐列 `excluded.<col>` 展开。建议模板改为逐列展开或标注「示意，落地时逐列展开」，避免照抄报错。
4. **CAVEAT-4（不阻断结案）**：§五 标题「验收判据（SL-DE-145，≥8 条）」与实际列出的 11 条不一致，属笔误；判据数量与内容本身满足派单 C5。
5. **CAVEAT-5（不阻断结案；派单侧笔误）**：本单派单 §一 第 3 项把「伪码 0/10000128629/99999、2005 机构带券商码、同码异址」标注为 DE-144 的观察项 O-1~O-4，实际这些观察项来自 QA-146（O-1~O-6）；交付件本身未错误归属（§二.1 仅列现象未标来源），故不构成交付件缺陷，仅建议后续派单引用时注明来源。
6. **CAVEAT-6（不阻断结案；建议补一行注记）**：交付件对码 `0` 的处置是「机构专用聚合 → `S0`、保留行」，而 QA-146 O-1 曾建议「伪码 0 须在席位清洗中排除」。交付件已用「伪码清单（0 除外）」明确排除 0，但未显式说明与 O-1 的差异；建议在台账或 SL-DE-145 派单中补一句「码 0 不作伪码剔除，以本裁定为准」。

---

## 五、R11 适用性说明

- 本单为**只读裁定单**（无代码、无写库、无阈值判据），R11 适用；复核重点为「裁定是否有依据、规则是否可执行、DDL 是否可落地、判据是否可证伪」。
- 复核边界：仅使用 `mode=ro&immutable=1` 只读连接与 `/tmp` 临时库；未写生产库、未改现役表、未复制生产库、未构造因子、未跑回测/OOS、未消耗 R3。
- 判 PASS_WITH_CAVEAT 的理由：四项裁定完整、DDL 与实测数据全部独立复现，无阻断缺陷；4 条非阻断事项均为文档口径/证据归档层面，不影响裁定结论成立。

---

## 三必答声明

- **数据口径声明**：全部判据直读派单/交付件/前置件/台账 AR-151 原文；生产库数据经 `mode=ro&immutable=1` 只读 URI 独立重算；DDL 用 `/tmp` 独立临时库重跑 §三 原文；E1–E7 的 size/MD5 逐件复算；状态只按受控六词识别，不据转述推断。
- **指标来源声明**：行数/分布/主键/索引用 sqlite3 只读查询；DDL 与 `/tmp/slar041_ddl.sql` 归一化比对用 Python 去注释/空白后逐字节比较；证据矩阵用 `orchestrator.v1.orchestrator.validate_evidence_matrix`；引用指纹用 `md5sum` 逐件复算；未出现无来源数字。
- **未成交·未执行记录声明**：本次独立复核未触发任何实盘交易、未写生产库与分钟线库、未起真会话、未构造因子、未跑回测/OOS、未消耗 R3；仅输出本报告与回执到 outbox。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python /tmp/sqa147_gen_evidence.py`（只读主库重算） | seat 9,418 行/15 日/1,278 名；type 7,514/1,904；northbound 894；buy NULL 2,175；as_of 违规 0；alias 0；hm 127/50；portrait 38/1 日；label 318；hm 命中 47/127；无重复五要素组 | /tmp/slqa147/E1_db_probe.json | 1798361711 | 976 | ea0657dbaa127521a759bffc4d7620da |
| E2 | 同上（`/tmp/sqa147_dryrun.db` 独立重跑 §三 DDL） | 19 列；五要素主键；5 索引+autoindex；首跑 4 行、重跑 4 行；负例 4/4 拒收；uid 查询走 `idx_lhb_seat_hist_uid_date` | /tmp/slqa147/E2_ddl_dryrun.json | 1798361711 | 1045 | 589527596a1f0890cca5768f1c4e6e75 |
| E3 | 同上（生产库 stat + 表清单） | 生产库 mtime 2026-12-25 22:36:57、无 `stock_lhb_seat_history`、seat/alias 行数未变、无因子/回测产物 | /tmp/slqa147/E3_zero_write.json | 1798361711 | 227 | cb23fed59cfada931e232b5aa91ee40e |
| E4 | 同上（§三 DDL vs `/tmp/slar041_ddl.sql` 归一化比对） | 归一化后逐字节一致；`/tmp/slar041_ddl.sql` 3,300 B / `633f809ec7ccd73d549bc61fa05cfd1f`；`/tmp/slar041_dryrun.db` 32,768 B / `04532912ee5e09726e1d6f5db346b320` | /tmp/slqa147/E4_ddl_identity.json | 1798361711 | 328 | b953ed2efba95e7ae17d815dbaa17f17 |
| E5 | 同上（`validate_evidence_matrix` + 证据产物存在性） | 机检 `(True, [])`；`scripts/validate_evidence_matrix.py` 不存在（实际闸门为 orchestrator 函数）；E1/E2/E6 声明路径缺失；E4/E5 产物在 /tmp | /tmp/slqa147/E5_evidence_matrix.json | 1798361711 | 432 | 7775faea74b36b6d15f13afb99be45b5 |
| E6 | 同上（逐件 MD5 复算） | 派单 3,889 B `a3bec8c4…`；交付 176 行 `9626bae6…`；DE-144 55,017 B `e074e2fa…`；AR-025 55,091 B `6eb73850…`；QA-146 18,822 B `c3d25bb2…` | /tmp/slqa147/E6_citations.json | 1798361711 | 1156 | 56dde3588bccd39017ab355af982aaf9 |
| E7 | 同上（独立 dry-run 库实物） | 独立重跑库：4 行、5 索引、五要素主键；与 E2 同源 | /tmp/slqa147/dryrun.db | 1798361711 | 32768 | b78e3a0dfa99c8f02516a1cd1964b8a2 |
