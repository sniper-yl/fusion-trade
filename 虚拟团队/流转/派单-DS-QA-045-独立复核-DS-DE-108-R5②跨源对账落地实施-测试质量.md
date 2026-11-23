# 派单 · DS-QA-045 · 独立复核 DS-DE-108 R5② 跨源对账落地实施（测试/质量 · 系统线）

> **单号**：DS-QA-045（QA 段前最大 DS-QA-044；落盘前 `grep` DS-QA-045=0 自证，只增不复用）
> **线别**：系统线
> **性质**：R11 独立复核（真独立会话，非 PM/守门人/架构/开发/数据工程自兼，非编排子代理）
> **承接角色**：测试/质量
> **依据**：`裁定-DS-AR-049` §四/§五；`01-红线与约束.md` R1/R4/R5/R11；启动提示词【R11 独立复核】；用户 15:3x 指令「确认结果、粗评、派复核单」

---

## 一、复核对象

| 项 | 路径 | mtime |
|---|---|---|
| 派单 | `流转/派单-DS-DE-108-R5②跨源对账落地实施-数据工程.md` | 14:40:20 |
| 交付件 | `流转/交付-DS-DE-108-R5②跨源对账落地实施-数据工程.md` | 15:30:56 |
| 建表脚本 | `scripts/dsde108_create_snapshot_table.py` | 15:12:36 |
| 快照作业 | `scripts/r5_realtime_snapshot.py` | 15:19:11 |
| 对账脚本 | `scripts/de038_parity_check.py` | 15:26 |
| 表 | `data/store_sys_realtime.db.realtime_daily_snapshot` | 2728 行 |
| 对账报告 | `data/de038/parity_report_2026-11-20T15-27-30plus08-00.json` | — |
| 留痕 | `data/dsde108/`（备份 db/py + snapshot_summary ×2） | — |

---

## 二、复核要点（裁定 §五.4 + PM 粗评 C-1）

### A. 常规五项（裁定 §五.4 明示）
1. **跨源比对逻辑**：`de038_parity_check.py` 第 1~4 项是否为真实 A（realtime_daily_snapshot）vs B（stock_daily post_close）逐标的同 code 同 trade_date 比对，非静态硬编码 `EXEMPTED_N1`；四项阈值直采 R5（close 0.1%/indicator 0.5%/adj 0.1%/信号零容忍）未放宽。
2. **NOT_RUN 语义**：单侧缺失/共同键=0/adj_factor NULL 如实标 NOT_RUN，不补默认、不计 MISMATCH、不冒充 PASS。
3. **生产库零写**：`fusiontrader.db` 全程 `mode=ro`（mtime 14:17:57 早于派单 14:40），只写 `store_sys_realtime.db`+`scripts/`。
4. **`src/indicators/` md5 未变**：最新 mtime 11-13，作业期 15:19 未改，桥接层零改、零旁路公式（唯一入口 `compute_realtime_indicators`）。
5. **状态集合无 `EXEMPTED_N1` 残留**：仅 `PASS/MISMATCH/NOT_RUN/EXPECTED_GAP`；历史 11-13 批次存档不改、引用带"豁免期历史"限定词。

### B. C-1 核心关注点（PM 粗评不自行裁定，转复核 + 提请架构口径）
- **事实**：裁定 §五.1 首跑门槛要求"四项跨源对账出 `PASS/MISMATCH` 实测值（NOT_RUN 项如实列明）"；本次对账报告四项 1~4 **全部 `EXPECTED_GAP`**（B 侧 post_close 当日无数据、B_rows=0），第 5/7 项 PASS、第 6 项 EXPECTED_GAP。**无任何一次真实跨源数值比对发生。**
- **PM 粗评判断**：交付方如实标注管道滞后、未造假、未冒充 PASS，**机制三件套本身真实达标**；但 §五.1"四项出 PASS/MISMATCH 实测值"字面门槛未满足。
- **根源（供复核分析）**：①裁定 §四.5 规定 de038 为**盘后 T+1 批跑**，本次 11-20 当天 15:27 跑，B 侧 T+1 数据尚未入库→物理上无法出跨源实测值；②裁定 §四.3 引入 `EXPECTED_GAP`（数据管道滞后期如实标注）与 §五.1 门槛措辞（PASS/MISMATCH）存在文本张力。
- **复核任务**：独立判断 EXPECTED_GAP 标注是否合规、是否掩盖真实 MISMATCH；**明确是否需 T+1（11-21）B 侧数据入库后补跑 de038 才能满足首跑门槛**。口径裁定权在架构——复核报告只给事实与建议，**不自行裁定 §五.1 口径是否满足、不自行裁定 R5 死线是否闭环**。

### C. R11 三机械校验
1. mtime 正序：派单 14:40:20 < 建表 15:12:36 < 作业 15:19:11 < 交付 15:30:56 < 本报告（复核会话生成时）。
2. 报告首屏署名「测试/质量真独立会话」，非 PM/架构/守门人/数据工程自兼、非子代理。
3. 证据可复跑：报告须指向可复跑脚本/JSON/命令输出（如独立重跑 `de038_parity_check.py`、独立读表与 md5），不采信交付自述。

---

## 三、PM 粗评摘要（供参考，复核须独立取证）

| 粗评项 | PM 只读核实结果 |
|---|---|
| 机制真实性 | ✅ 无造数：`r5_realtime_snapshot.py` 真调 neodata connector（urllib+MCP config），无 random/simulate；表 2728 行、source=realtime/vendor=mcp_neodata、adj_factor NULL（不造 1.0）、3 只残缺 bar 在 summary 记 NOT_RUN 未入表 |
| 零越权 | ✅ 生产库 mtime 14:17 未变、src/indicators mtime 11-13 未变、仅写实时库+scripts |
| 留痕 | ✅ 备份 db md5 `81e3612a…`、备份 py md5 `113e7a0a…`（=改前）；交付记改后库 `4ee15ce6…`（建表时点）vs 实测 `ce4bdd1d…`（作业写入后）——**时点表述不清、非造假**，复核须明示两个时点 |
| mtime 正序 | ✅ 派单 < 建表 < 作业 < 交付 |
| C-1 | ⚠️ 四项全 EXPECTED_GAP，§五.1 门槛字面未满足，口径归架构 |

**PM 粗评档位**：PASS_WITH_CAVEAT（机制落地达标档，C-1 转复核 + 架构裁定）。**粗评通过 ≠ 最终达标**，最终以本独立复核 + 架构口径裁定为准。

---

## 四、零越权 / 边界
复核会话**只读取证 + 追加 QA 段台账回合**；不改任何交付件/脚本/表/库、不写生产库、不判 gate、不触 OOS、不升 admission、不起子代理、不改 PM 粗评文件、**不创建/修改任何 `复核报告-*.md` 之外的文件**。结论三档：PASS / PASS_WITH_CAVEAT / FAIL。**不自行裁定 §五.1 口径与 R5 死线闭环**（归架构/守门人）。

---

## 五、交付物
- 报告：`流转/复核报告-DS-QA-045-DS-DE-108-R5②跨源对账落地实施-测试质量.md`
- 台账：QA 段自取新回合（追加写，不改主表）
- 索引主表：由 PM 回写，复核会话不改

---

## 六、依据链
`裁定-DS-AR-049` §二~§五（契约全文）；台账 AR-049 / DE-127 / PM-395；`派单-DS-DE-108`；`交付-DS-DE-108`；`scripts/dsde108_create_snapshot_table.py` / `r5_realtime_snapshot.py` / `de038_parity_check.py`（实测）；`data/dsde108/` / `data/de038/` 留痕；`data/store_sys_realtime.db` / `data/fusiontrader.db` 只读实测；`01-红线与约束.md` R1/R4/R5/R11；`04-协议格式.md` §0；用户 15:3x 指令。
