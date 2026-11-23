# 交付：DS-DE-102 · 席位标签字典与机构画像/游资映射展示层落地（数据工程·写库）

> **单号**：DS-DE-102（系统线数据工程段）
> **承接角色**：数据工程（真独立会话，非子代理）
> **交付时间**：2026-11-19 16:1x
> **台账回合**：DE-110（前最大 DE-109）
> **对应索引**：#280
> **执行流程**：DS-DE-008 **六步写库流程全过**（备份→副本验证→主库写入→前后指纹→diff→新锚点）
> **状态**：✅ **已交付·写库落地完成（不升 admission / 不进验证库 / 不判 gate / 不解锁 / 不自动合并券商营业部）**

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单为**写库落地**（非探源）。建 2 张新表 + 写 1 张既有空表，定位**档②辅助判断展示参考层**（DS-DE-100 §5.2 用户裁定）：① `stock_lhb_seat_label_dict`（席位→标签字典，318 行＝B7 社区 317 + 机构专用 1）；② `stock_lhb_inst_portrait_daily`（机构席位画像单日快照，38 行，派生聚合自 `stock_lhb_seat`）；③ `stock_lhb_hm_map`（游资名录席位→游资昵称映射，写入 127 行，source=manual）；④ `stock_lhb_seat_alias` **保持 0 行**（券商营业部别名归一须人工+证据，本单不自动合并，AR-025 E6）。机构画像识别口径严格用 DS-DE-098：`seat_name='机构专用'→institution`。**未升 admission（4 表 registry 全 `advice: pending`）、未进验证库、未判 gate、未解锁 DA-SYS-05、未自动合并券商营业部**。 |
| **指标来源** | ① 机构画像＝对生产库 `stock_lhb_seat`（660 行单日 2026-11-11，`single_source_official`）的派生聚合（`SUM(CASE WHEN direction='buy' THEN net_amt ELSE -net_amt END)`，DE-098 §四.3 口径），非新抓数据；② 席位标签字典/游资映射＝`data/de100/b7_seat_yyb_map.json`（317 条社区民间估算库，source csv `youzi-seat-label-collection-2026-06-24`），**打"民间估算"标签后**入作参考起点；③ 机构专用＝交易所官方标识（非民间估算）。as-of＝2026-11-19。 |
| **未成交记录** | ① **`stock_lhb_seat_alias` 仍 0 行**（券商营业部别名归一须人工+证据，本单不自动合并，AR-025 E6 反例玉兰路；如需归一另单人工审）；② **未灌 hm_map 作权威名录**（无审核规则，仅作民间估算展示层，127 行全标 source=manual＋民间估算）；③ **未补 252 万全量历史**（跨期画像待全量，AR-025 §十一 另单）；④ **未抓具体游资/机构身份**（交易所不披露，不臆造）。 |

---

## 一、核心结论（先说结果）

**一句话**：席位→标签字典、机构席位画像展示层、游资名录映射展示层**三块已建表落地**，全走六步写库、全打免责标、**全 `advice: pending` 不升 admission**；机构画像单日快照与 DE-098 逐条吻合，**单日聚合机制成立、跨期待全量验证**（DS-QA-035 C-1）；券商营业部别名归一**本单不自动合并**（AR-025 E6），`seat_alias` 保持 0 行。

| 块 | 落地结果 |
|---|---|
| **① 席位→标签字典** | ✅ 新建 `stock_lhb_seat_label_dict` **318 行**：B7 社区民间估算 317（`hotmoney_nickname` 127 + `quant` 190）+ 机构专用 1（`exchange_official`）。每条带 `confidence`（A-高→high / B-中→medium / C-低→low）、`evidence`、`disclaimer`。 |
| **② 机构席位画像展示层** | ✅ 新建 `stock_lhb_inst_portrait_daily` **38 行**（单日 2026-11-11 快照）。识别口径 `seat_name='机构专用'`、聚合口径同 DE-098；**单日净买入 TOP5 与 DE-098 逐条吻合**（sh.688801 +6.764 / sh.688498 +4.469 / sz.002384 +3.845 / sz.001339 +1.766 / sz.002086 +1.765，单位亿元）。 |
| **③ 游资名录映射展示层** | ✅ 写入既有 `stock_lhb_hm_map` **127 行**（仅 B7 游资类真昵称映射，`hm_name`＝游资本尊、`seat_name`＝券商营业部全称，source=manual＋民间估算标）。与 ②**不混**——机构专用不入 hm_map（实测 0 行，机构≠游资）。 |
| **④ 全表/展示层免责标** | ✅ 100% 覆盖：label_dict 0 缺失、hm_map 0 缺失（全含"民间估算"）、inst_portrait 0 缺失（全含"单日聚合机制成立·跨期待全量验证"）。 |

---

## 二、业界参考与本项目处置（派单必填栏回填）

| 项 | 内容 |
|---|---|
| **【照搬】** | 席位→标签字典（机构专用/游资昵称/量化/营业部）；机构席位画像（按票聚合机构净买入/参与度/方向结构）；游资名录席位→游资昵称映射；免责标注。业界通用做法。 |
| **【适配】** | ① 机构画像识别口径**严格用 DS-DE-098**（`seat_name='机构专用'→institution`），不自创；② 字典借 B7 社区库 317 条作**起点**，**打"民间估算"标签**、每条留 `evidence`，**不自动合并券商营业部**（AR-025 E6）；③ B7"游资标签库"与 `hm_map`"游资昵称映射"**视为不同物**——字典装全量标签、hm_map 只装游资本尊↔席位真映射；④ 单日快照**显式标"单日聚合机制成立、跨期待全量验证"**（DS-QA-035 C-1）；⑤ 全表打免责标。 |
| **【不采纳】** | 凭空生成席位别名/机构标签（R1 禁造数）；把游资名录当机构画像（不同维度）；把单日快照冒充跨期画像（C-1）；**自动合并券商营业部席位**（禁止"城市名+路名相似"合并，AR-025 E6 玉兰路反例）；把"民间估算"写成"官方"；升 admission / 进验证库。 |

---

## 三、DS-DE-008 六步写库留痕

| 步 | 动作 | 结果 |
|---|---|---|
| **1 写前备份** | `data/de102/backup_20261119_160852.db` | ✅ **3990.4 MB**，md5 见 trace |
| **2 副本验证** | `mode=ro` 连备份库核写前状态 | ✅ seat_alias **0**、hm_map **0**、seat **660**、无 label_dict/inst_portrait、registry **43** |
| **3 主库写入** | 建 2 表 + 写 3 表 + registry upsert | ✅ label_dict 318、hm_map 127、inst_portrait 38、registry 43→**47** |
| **4 前后指纹** | 写入前/后各取全表行数＋registry 内容 md5 | ✅ `fp_before` / `fp_after_final` 留 trace |
| **5 差异核对** | 备份库 vs 生产库逐表 diff | ✅ **恰 4 表变化**（见下），seat/seat_alias/OOS 零偏离 |
| **6 新锚点** | `data/fingerprint_after_de102.json` | ✅ md5 `5606ed44b2ea9e404ded9d449d22808e` |

**步骤5 diff（恰 4 表变化，零越权）**：

| 表 | before | after | 说明 |
|---|---|---|---|
| `data_source_registry` | 43 | **47** | +4（3 新表 + seat_alias 登记说明） |
| `stock_lhb_hm_map` | 0 | **127** | 游资名录映射（民间估算） |
| `stock_lhb_inst_portrait_daily` | 无 | **38** | 机构画像单日快照（新建） |
| `stock_lhb_seat_label_dict` | 无 | **318** | 席位标签字典（新建） |
| `stock_lhb_seat` | 660 | **660** | **未动** ✅ |
| `stock_lhb_seat_alias` | 0 | **0** | **未动**（不自动合并，AR-025 E6）✅ |

---

## 四、验收清单逐项（派单 §四）

| # | 验收项 | 结果 |
|---|---|---|
| 1 | 首屏署名「数据工程真独立会话」+ 三必答 | ✅ 见 §〇 |
| 2 | 字典表建表 + 六步 + registry/fingerprint 更新 | ✅ label_dict 318 行；六步全过；registry 47；新锚点已写 |
| 3 | 机构画像展示层 + DE-098 口径 + 免责标 | ✅ inst_portrait 38 行；口径严格 DE-098；TOP5 逐条吻合；免责标齐 |
| 4 | 游资名录映射展示层 + 共用字典 + 免责标 | ✅ hm_map 127 行（源自同一 B7 起点）；免责标齐 |
| 5 | 全表/展示层免责标"民间估算·非官方·仅展示·不进验证·不构成指认" | ✅ 三表 0 缺失；机构画像另加"单源官方·不构成买入依据·单日聚合机制成立·跨期待全量验证" |
| 6 | 单日机制成立/跨期待全量验证显式标注（C-1） | ✅ inst_portrait 全 38 行 disclaimer 含"单日聚合机制成立·跨期待全量验证"；未冒充跨期 |
| 7 | B7 317 条打"民间估算"标 + 不自动合并券商营业部 | ✅ 317 行 source=`community_b7_folk_estimate`＋免责标；seat_alias 0 行（未合并） |
| 8 | 零越权（不升 admission/不进验证库/不判 gate/不解锁/不灌造数） | ✅ 4 表 registry 全 `advice: pending`；seat 660/seat_alias 0 未动；每条标签带 evidence 非凭空 |

---

## 五、免责标文本（落地口径，供守门人/架构定稿参考）

| 表/展示层 | 免责标 |
|---|---|
| `stock_lhb_seat_label_dict`（游资/量化部分，317 行） | `民间估算·非官方·仅展示·不进验证·不构成指认` |
| `stock_lhb_seat_label_dict`（机构专用 1 行） | `机构席位画像·派生聚合·单源官方·仅展示·不进验证·不构成买入依据·机构具体身份不可得·单日聚合机制成立·跨期待全量验证` |
| `stock_lhb_hm_map`（游资名录映射，127 行） | `游资名录·民间估算·非官方·会迁移·仅展示·不进验证·不构成指认` |
| `stock_lhb_inst_portrait_daily`（机构画像，38 行） | `机构席位画像·派生聚合·单源官方·仅展示·不进验证·不构成买入依据·机构具体身份不可得·单日聚合机制成立·跨期待全量验证` |

> **UI 文案**：本单无前端界面，免责标以**表级 `disclaimer` 字段 + registry `notes`** 形式标准化存储，供展示层/UI 直接取用；文案定稿归守门人/架构另单。

---

## 六、零越权自证

| 项 | 自证 |
|---|---|
| 不升 admission | ✅ 4 表 registry 全 `advice: pending`（直查） |
| 不进验证库 | ✅ 仅建/写展示参考层表，未触验证库 |
| 不判 gate / 不解锁 DA-SYS-05 | ✅ 未判 gate、DA-SYS-05 仍 lock |
| 不灌造数（R1） | ✅ 每条标签带 `evidence`（B7 csv 溯源/AR-025 官方口径），非凭空；机构专用＝官方标识 |
| 不自动合并券商营业部（AR-025 E6） | ✅ seat_alias 保持 0 行；B7 席位名**原文照录**，未做"城市名+路名相似"合并 |
| 单日禁冒充跨期（C-1） | ✅ inst_portrait 全行标"单日聚合机制成立·跨期待全量验证" |
| seat/seat_alias/OOS 未动 | ✅ seat 660、seat_alias 0；OOS 未触 |
| 六步走全、不走捷径 | ✅ 备份/副本/写入/前后指纹/diff/新锚点全在 `data/de102/` |
| 不改索引主表 / 不代写复核 / 不起子代理 | ✅ 仅追加台账 DE-110，未改 `00-任务闭环索引.md` 主表 |

---

## 七、交付物清单

| 类别 | 路径 |
|---|---|
| 六步脚本 | `data/de102/de102_build.py` |
| 写前备份 | `data/de102/backup_20261119_160852.db`（3990.4 MB） |
| 六步留痕 JSON | `data/de102/de102_trace_20261119_160852.json`（备份 md5/写前状态/写入行数/前后指纹/diff/锚点 md5） |
| 新锚点 | `data/fingerprint_after_de102.json`（md5 `5606ed44…`） |
| B7 起点（DS-DE-100 交付，本单只读取用） | `data/de100/b7_seat_yyb_map.json`（317 条） |
| 交付件 | `流转/交付-DS-DE-102-席位标签字典与机构画像游资映射展示层落地-数据工程.md` |

---

## 八、可复跑证据（≥5 类）

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① 三新表行数 + seat/alias 未动
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT 'label_dict',COUNT(*) FROM stock_lhb_seat_label_dict
  UNION ALL SELECT 'hm_map',COUNT(*) FROM stock_lhb_hm_map
  UNION ALL SELECT 'inst_portrait',COUNT(*) FROM stock_lhb_inst_portrait_daily
  UNION ALL SELECT 'seat_alias',COUNT(*) FROM stock_lhb_seat_alias
  UNION ALL SELECT 'seat',COUNT(*) FROM stock_lhb_seat"
# ② 机构画像 TOP5（对拍 DE-098）
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT code,ROUND(inst_net_amt/1e8,3) FROM stock_lhb_inst_portrait_daily ORDER BY inst_net_amt DESC LIMIT 5"
# ③ 免责标覆盖（应全为 0）
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT
 (SELECT COUNT(*) FROM stock_lhb_seat_label_dict WHERE disclaimer='' OR disclaimer IS NULL),
 (SELECT COUNT(*) FROM stock_lhb_hm_map WHERE note NOT LIKE '%民间估算%'),
 (SELECT COUNT(*) FROM stock_lhb_inst_portrait_daily WHERE disclaimer NOT LIKE '%跨期待全量验证%')"
# ④ 不升 admission（应全 advice: pending）
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name LIKE 'stock_lhb_%'"
# ⑤ 新锚点 md5
"$PY" -c "import hashlib;print(hashlib.md5(open('data/fingerprint_after_de102.json','rb').read()).hexdigest())"
# ⑥ 六步留痕
ls -la data/de102/
```

---

> **依据**：派单-DS-DE-102（PM-360，#280）；DS-DE-098 交付件（识别口径/展示口径/免责标，DE-108）；DS-DE-100 交付件 §5.2「✅ 用户裁定」（档②展示层，DE-104）；DS-QA-035 复核报告 C-1 附注（单日机制成立·跨期待全量验证）；`data/de100/b7_seat_yyb_map.json`；AR-025（§六 E6 券商席位不自动合并/§十三机构身份不可得）；DS-DE-008 六步写库流程（R1/R4/R11）；SL-DE-087 六步先例；PM-088（单源标单源）/L23（防前视）/B63-01（前台无研究结论）；用户 2026-11-19 14:5x 裁定。**gate1 仍 0/23，DA-SYS-05 仍 lock。**
