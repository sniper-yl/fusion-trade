# 复核报告 · SL-QA-025 · 独立复核 SL-DE-077（registry 策略线 admission 复签写库）

产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
复核对象：SL-DE-077 ｜ 对应复核单：`复核单-SL-QA-025-独立复核-SL-DE-077-测试质量.md` ｜ 本报告 mtime：2026-11-18 15:0x

> **独立性声明**：本报告全部判定基于本会话独立重跑取证（QA 自写脚本 `data/slqa025/qa_verify.py` → `data/slqa025/qa_evidence.json`），指纹重算为 QA 按 `table_fingerprint` 口径自写实现，**未复用守门人/数据工程脚本输出、未采信守门人粗评（台账 SL-128）与交付件自述作为任何 V 项结论依据**。全程只读：生产库与备份库均以 `file:...?mode=ro` 连接，未执行任何写语句，产物隔离至 `data/slqa025/`。

---

## 〇、R11 三机械校验（复核前置自证）

| 校验 | 结果 |
|---|---|
| mtime 正序：交付 12:59:02 < 复核单 14:47:53 < 本报告（15:0x 落盘） | ✅ 实测 `ls -l --time-style=full-iso` |
| 首屏署名「产出会话：测试/质量（真独立会话…）」 | ✅ 本文件首屏 |
| 可复跑证据 ≥5 类命令 | ✅ §六 列 6 类 |
| 零越权：只读连接、未改 registry/交付件/留痕/样本外 | ✅ 取证脚本全部连接串 `mode=ro` |

---

## 一、功能与测试

- 本单为生产库元数据同步单（无新代码/新测试），功能验证＝库状态验证，见 V1~V5。
- 全量测试未重跑（本单无 `src/` 变更，361 passed 基线证据沿用 SL-QA-024 同日 14:5x 实测——其后无代码提交，V5 schema 全等佐证库结构未动）。
- 功能缺陷：**无**。

---

## 二、V1~V6 逐项独立复核

### V1 目标行落库状态 → **PASS**
只读直查生产库 `data_source_registry`（QA 自跑 SELECT）：
- `DA-CMN-15-validation`：`quality_status = "admission: admitted"`；notes 尾部含「SL-125 复签 admitted (PM-FIX-011 达标)」「双源对拍(东财 vs 巨潮) 100.0%」「DS-DE-077 于 2026-11-18 执行」✅
- `DA-CMN-16-validation`：`quality_status = "admission: admitted"`；notes 尾部含「SL-125 复签 admitted」「双源对拍(东财 vs 新浪) 97.37%」「DS-DE-077 于 2026-11-18 执行」✅
- **重复追加检测**（QA 补充项）：两行 notes 中「SL-125 复签 admitted」出现次数均 **=1**——四次运行尝试（1249/1251/1254/1257）未造成注记重复写入生产库 notes。

### V2 写库前状态与变更范围 → **PASS**
以备份库 `data/de077/backup_de077_20261118_125725.db`（mode=ro）vs 生产库做**逐行逐字段 diff**（QA 自写，27 行 × 7 列全对拍，非抽样）：
- 变更行数 = **恰 2 行**（`DA-CMN-15/16-validation`），其余 25 行 7 列全部零变化，无第三行被动 ✅
- 每行变更字段 = **仅 `quality_status` + `notes` 两字段**，kind/cover_start/cover_end/frequency 零变化 ✅
- notes **纯追加**：生产 notes 以备份 notes 为完整前缀（startswith 实测 True×2），原前缀一字未丢 ✅
- **before 反证成立**：备份库中两目标行 `quality_status` 均为 `admission: pending`（写入前状态如实）✅

### V3 六步留痕齐全 → **PASS**
`data/de077/` 实测在位：备份 ×4、副本 ×4、`fingerprint/before(×2)+after+diff`、新锚点 `data/fingerprint_after_de077_20261118_125725.json`：
- diff 报告：`n_changed=1`、`changed_tables=["data_source_registry"]` ✅
- before md5 = `96f3b974f3960907260f8d2e672a0ea0`、after md5 = `d7335738c92353e6c7d384971833d76e`、rows=27 前后不变 ✅（与复核单预期值逐字一致）
- 新锚点内容 == after 指纹文件（JSON 深比较 True）；锚点文件 md5 `c319598862f714587995adfe68e6e40c` 与交付件 §自查3 声称一致（实测非采信）✅
- **四次运行尝试的留痕自洽性**（QA 补充项）：`fingerprint_before_125426` == `fingerprint_before_125725`（全等），且 4 份备份文件抽样内容指纹全部相同——证实前三次运行止于副本验证、生产库在 12:57 写入前状态从未变过，与 V2「备份=写入前快照」互相咬合 ✅

### V4 指纹口径一致性 → **PASS**
- QA **自写实现**原口径（`ORDER BY name` 七列、`str(x or "")`、换行拼接 md5；实现独立于守门人脚本，仅照口径描述重写）：当前生产库 registry md5 实测 = `d7335738c92353e6c7d384971833d76e` == 锚点 ✅
- 备份库同口径重算 = `96f3b974f3960907260f8d2e672a0ea0` == 留痕 before 指纹 ✅（留痕 with 实物双向对拍闭合）
- 其余 33 表行数与锚点**逐表零偏离** ✅
- 口径警示备案：本次 QA 附跑 `select *` 口径重算恰与原口径同值（该表 schema 列序=七列且无额外列），故对本表两口径不冲突；但按复核单警示仍以原口径为判定依据，本条仅留档防止后续回合误读「select * 必假阳性」为普适规律。

### V5 未越权边界 → **PASS**
只读实测：
- `DA-CMN-14-validation`（DATA-050 业绩预告）、`DA-CMN-17-validation`（DATA-053 回购明细）均仍 `admission: pending`，未被顺手改动 ✅
- 4 条 exhibit 行（DA-CMN-14~17-exhibit）均仍 `admission: system_only` ✅
- `sqlite_master` 表数 = 34（生产=备份），生产 vs 备份全部建表 SQL 逐条全等——无新表、无 DDL 变更 ✅
- OOS 封存完好：`stock_daily` max(trade_date) = `2026-11-06`、行数 14,196,628 与锚点一致 ✅
- 本复核全程未触样本外、未写任何库。

### V6 交付件表述合规 → **PASS**
- 越位表述 grep「守门人已判|由本单复签|复签权|判定 admitted」：**0 命中**。交付件口径＝「按守门人复签结果落笔」（§改了什么/§自查均如此表述），执行与决策分离清晰 ✅
- 三个必答字段实测齐全（数据口径声明/指标来源声明/未成交未执行记录，grep 命中 3/3），且内容如实（元数据同步、不动 R1 填充逻辑、不动指标）✅
- SL-126 移交要求（六步逐项）对账：备份→副本验证→主库写入→前后指纹→差异核对→新锚点，交付件 §自查 1~5 逐条有对应实测产物（V3 已验实物在位与数值一致）✅
- ⚠️ 附注（见 §五 F-1）：交付件 §怎么验收3 写「其余 26 表 md5 全等」，实际锚点口径为**其余 33 表行数对齐、md5 仅对 registry 计算**（其余表锚点值为 `SKIPPED`）。「26 表」数字与口径均不准，但 QA 独立按正确口径重算结论为真（零偏离），属数字级表述瑕疵，不影响结论。

---

## 三、红线与约束（独立复核逐条）

| 红线 | 判定 | 依据（本会话实测） |
|---|---|---|
| R1 不造数 | **通过** | 本单仅改 2 行元数据（quality_status/notes），行情/财务数据零写入（V2 全表 diff + V4 其余 33 表行数零偏离实测）；notes 追加内容为复签注记非数据值 |
| R3 样本外 | **通过** | OOS 完好实测（V5） |
| R7 实测证据 | **通过** | 本报告全部 V 项 QA 重跑；「六步全部通过」不采信自述、逐实物核验 |
| R11 不越权 | **通过** | 本报告由测试/质量独立产出；写库执行方=数据工程、复签决策方=守门人，职责链合规（SL-126 越权教训后的纠偏路径成立：先有 SL-125 守门人复签裁定，后落库） |
| R2/R4~R6/R8~R10 | 不适用/通过 | 无回测、无指标变更（V4 指纹仅 registry 变、indicators 文件 mtime 未动）、无检验格新增（R6 +0/+0，本单纯元数据）、无交易执行 |

约束 C1~C8：本单不涉及技术栈/存储口径/模块变更，SQLite 元数据更新符合 C2；无新依赖（C8 符合）。

**数据抽查（R1 项）**：抽查对象＝变更 2 行全量 + 未变更 25 行全量（27/27 逐字段，超过 ≥20 条建议样本量），无填充/插值迹象（本单无数据值写入）。
**指标抽查（R4 项）**：不适用（未动指标代码）。**口径校验抽查（R5 项）**：registry 口径以原口径独立重算 md5 双向对拍替代覆盖。

---

## 四、结论

**放行。** V1~V6 全部 PASS，功能缺陷 0、红线触碰 0、越权 0。变更范围机械锁定为「2 行 × 2 字段 + notes 纯追加」，前状态反证、留痕自洽性、指纹双向对拍三条独立证据链闭合。附注 2 项（§五），数字级/提示级，按复核单 §三不判返工。

闭环后归属照复核单 §五执行：SL-DE-077 闭环与台账回写归守门人；DATA-050/053 第二数值源检索归数据工程、复签守门人另单；DATA-051/052 因子候选由守门人排期，本复核不预启。

---

## 五、附注明细（不打回）

- **F-1**：交付件 §怎么验收3「其余 26 表 md5 全等」表述不准——锚点口径实为 33 表行数对齐（md5 仅 registry）。QA 按正确口径重算，结论不因此改变。下轮交付件沿用口径时修正表述即可。
- **F-2**：`select *` 口径在本表恰与原口径同值（schema 列序=七列、无额外列）。复核单 §V4 的「假阳性警示」对该表本次不构成风险，但警示本身应保留——其它表若列序/列数不同仍会假阳性。留档防后续回合误将「本表两口径等价」推广为普适。

## 六、可复跑证据清单（6 类，全部本会话实测）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe
cd D:/文档/WorkBuddy/FusionTrader

# ① 主取证：V1~V5 全部机械判据（12 项，mode=ro，含备份vs生产 27×7 逐行逐字段 diff、
#    原口径指纹 QA 自写重算、锚点深比较、备份一致性抽样、schema 全等、OOS 检查）
$PY data/slqa025/qa_verify.py        # ALL_PASS: True → data/slqa025/qa_evidence.json

# ② V1 直查（sqlite3 只读）
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name IN ('DA-CMN-15-validation','DA-CMN-16-validation')"

# ③ V3 留痕在位 + 时序
ls -lR --time-style=full-iso data/de077/ data/fingerprint_after_de077_20261118_125725.json

# ④ V3 锚点=after 文件、md5 对交付件声称
md5sum data/fingerprint_after_de077_20261118_125725.json data/de077/fingerprint/fingerprint_after_de077_20261118_125725.json

# ⑤ V5 边界直查（14/17 行状态、exhibit 行、表数、OOS 日期）
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name LIKE 'DA-CMN-1%'; SELECT COUNT(*) FROM sqlite_master WHERE type='table'; SELECT MAX(trade_date) FROM stock_daily"

# ⑥ V6 交付件合规 grep
grep -nE "守门人已判|由本单复签|复签权|判定 admitted" 虚拟团队/流转/交付-SL-DE-077-*.md
```

---

*测试/质量 · SL-QA-025 · 2026-11-18 · 独立复核 SL-DE-077 · 结论=放行（附注 2 项）· 取证产物 `data/slqa025/qa_verify.py` + `qa_evidence.json`（与 `data/de077/` 留痕隔离）*
