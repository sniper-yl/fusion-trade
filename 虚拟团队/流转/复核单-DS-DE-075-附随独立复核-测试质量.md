# 复核单 · DS-DE-075 · 四类新数据 registry 新增 8 行 + 双源对拍 · 附随独立复核（测试/质量）

> **对应交付**：`交付-DS-DE-075-四类新数据registry新增4行与双源对拍-数据工程.md`（数据工程，mtime 2026-11-18 10:45:16）
> **对应派单**：`派单-DS-DE-075-四类新数据registry新增4行与双源对拍-数据工程.md`（#216，mtime 09:46:20）
> **派单回合**：PM-288；**粗评回合**：PM-292（已粗评通过）
> **承接**：测试/质量真独立会话（非 PM/守门人/架构/数据工程/开发自兼、非编排子代理）
> **复核性质**：**本单有写库动作**（生产库 `data_source_registry` 19→27 行）→ R11 必派附随独立复核
> **报告要求**：`复核报告-DS-DE-075-测试质量.md` 落盘；**报告未到账不结案**；PM 禁代写、不起子代理（PM-174/196）
> **状态**：🆕 已派发·待测试/质量承接

---

## 一、复核对象与前置事实（不重述推理）

- **写库动作**：生产库 `data/fusiontrader.db` 表 `data_source_registry` 新增 8 行（19→27），生产库 mtime 10:39:30（写库后更新）。
- **新增 8 行**：`DA-CMN-14~17` 四编号 × 各 2 行（exhibit/validation）＝8 行；`kind=derived`；exhibit=`admission: system_only`、validation=`admission: pending`。
- **PM 独立抽查已确认**（PM-292，供复核对照，但**复核须独立重跑、不采信 PM 抽查**）：registry 27 行；8 新行 name/kind/quality_status 与交付一致。
- **写库六步**：备份 `data/backup_fusiontrader_de075_20261118_103723.db`（3.77GB）→ 副本验证 → 事务 INSERT → 新锚点 `data/de075/fingerprint_after_de075.json` → 一致性抽查 → SL-009 回写。

---

## 二、复核项（V1~V7，逐项独立取证）

### V1 registry 新增 8 行真实性（写库核实）
- 独立只读查生产库：`SELECT COUNT(*) FROM data_source_registry`＝**27**（写前 19）；
- `DA-CMN-14~17` 各 2 行（exhibit/validation）＝8 行，逐行核 name/kind=derived/quality_status；
- 编号映射正确：DATA-050=14 / 051=15 / 052=16 / 053=17；**DA-CMN-13 未占用**（分钟线库预留）。

### V2 分层与来源标记合规（R5 / PM-088）
- exhibit 行=`system_only`、validation 行=`pending`（每行单 level_tag，无混填）；
- `kind=derived`（加工型 A 类）；
- **禁令核查**：8 行 notes **不得出现「双源交叉验证通过」**；不得出现「交易所下发」虚假主张（除非在禁令/排除语境中引用）。

### V3 双源对拍证据（策略线 validation 闸）
- 独立读 `data/de075/verify_dual_source.json`：股东户数 100.0%/差异 0%、限售解禁 97.37%/差异 2.63%，均 20 票×3 期、≤5%；
- **对拍口径独立复核**：限售解禁"聚合+单位对齐"是否合理（东财股 vs 新浪万股×10000、按解禁日聚合）；
- **业绩预告/回购单源判定复核**：PM-083 检索证据链是否成立（同花顺/新浪/巨潮确无数值接口）——若检索有遗漏须打回。

### V4 as-of 解析（L23 前视）
- 050=pubDate / 051=pub_date / 052=exec_date / 053=board_date（缺失取公告日）；
- **052 限售解禁**：cover_end 含未来排期（2028-10-11），确认系统线展示用最新值不涉历史回填、策略线历史逐期 as-of；**未来日期禁作因子**（前视检查）；
- 053 回购 as_of=公告日（源无决议日）无前视。

### V5 写库六步与新锚点（DS-DE-008 / AR-002）
- 备份文件存在且可读（registry=19 行）、副本验证记录、事务 INSERT；
- **新锚点** `fingerprint_after_de075.json`：33 表、registry 27 行 md5；确认其余 32 表行数与写前一致（**零写库外污染**）；
- `daily_market_cap` 14,155,022 / `share_capital` 205,774 与既有基线一致（未动 A 族 DATA-048）。

### V6 零越界自证
- 未判 gate/admission（validation 行维持 pending、复签权归守门人 PM-FIX-011）；
- 未改 DDL/因子/阈值；未占 DA-CMN-13；未动 A 族 DATA-048；
- 未创建/修改任何 `复核报告-*.md`（R11）。

### V7 边界
- 复核**只读**：不写生产库、不改 registry、不判 admission、不代守门人复签、不触样本外、不改码。

---

## 三、可复跑证据要求（报告 §六 须列）

| 项 | 复跑方法 |
|---|---|
| V1 registry 行数 | `python -c` sqlite ro 连接 `SELECT COUNT(*) FROM data_source_registry`（27）；列 DA-CMN-14~17 各 2 行 |
| V2 来源标记 | 查 8 新行 notes，grep 禁令词（双源交叉验证通过/交易所下发）＝0 命中（排除禁令语境） |
| V3 对拍 | `cat data/de075/verify_dual_source.json`；必要时抽 1~2 票 akshare 复算一致率 |
| V5 指纹 | `cat data/de075/fingerprint_after_de075.json`；逐表行数对比写前基线 |
| V6 零越界 | 生产库 mtime、registry 结构未变、DA-CMN-13 未占用 |

---

## 四、打回条件（任一即打回）

1. registry 实际行数 ≠ 27 或 8 新行缺失/字段错误；
2. 出现「双源交叉验证通过」/「交易所下发」虚假主张；
3. 业绩预告/回购单源判定检索证据链不成立（存在未查的免费数值源）；
4. 052 未来排期未做前视隔离、或缺失侧/未来日期可能作因子；
5. 其余 32 表有写库外污染（指纹不一致）；
6. 占用 DA-CMN-13 或改动 A 族 DATA-048。

---

*复核单 · PM 立 · 2026-11-18 10:5x · DS-DE-075 附随独立复核 · 承接：测试/质量真独立会话 · 报告未到账不结案 · 提示词见会话正文*