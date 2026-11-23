# 交付：DS-DE-008 · registry stock_lhb_hm_map 复签写库（system_line_auxiliary）（数据工程·写库）

> **承接角色**：数据工程（真独立会话，非子代理）
> **交付时间**：2026-11-19 17:3x
> **台账回合**：DE-115（前最大 DE-114）
> **依据裁定**：`裁定-SL-180-hm_map游资名录审核规则与复签-守门人.md`（守门人出具 hm_map 审核规则 + 127 行逐项审核通过 + 复签 `admission: system_line_auxiliary`）
> **执行流程**：DS-DE-008 **六步写库流程全过**（备份→副本验证→主库写入→前后指纹→差异核对→新锚点）
> **状态**：✅ **已交付·registry 元数据复签完成（hm_map 127 行表数据零改动）**

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单**仅改 registry 元数据**——`data_source_registry` 中 `stock_lhb_hm_map` 行 `quality_status`：`advice: pending`→**`system_line_auxiliary`**（SL-180 复签的档②展示层终态），并补全 `notes`（档②定位/民间估算/六要素免责标/无 score 方向/E6 兼容/复签依据）。**`stock_lhb_hm_map` 表 127 行数据零改动**（行数/source/note/表结构均未动）。 |
| **指标来源** | 复签依据＝守门人 `SL-180`（§六 127 行五项审核逐条通过、复签 `system_line_auxiliary`，非 `admitted`）；口径先例＝`SL-177` 资金流族 `system_line_auxiliary` 终态语义；原始写入＝`DS-DE-102`；档②定位＝`DS-DE-100` §5.2 用户裁定；E6 兼容＝`AR-025` §六。as-of＝2026-11-19。 |
| **未成交记录** | ① **hm_map 127 行表数据未动**（本单仅 registry 元数据复签，符合 SL-180 §七.3）；② **未升 `admitted`**（SL-180 §三.3 明确档②展示层非验证层，`admitted` 仅用于进验证层 A 类双源数据）；③ **未判 gate、未解锁 DA-SYS-05、未触 OOS/B 族、未动 DA-STR-12**；④ 其余 `stock_lhb_*` registry 行（seat_label_dict/inst_portrait_daily/seat_alias）**未被误改**（仍 `advice: pending`，待各自复签）；⑤ 展示层 UI 补 caption「本页排序不构成买入依据」归开发另单（SL-180 §七.4）。 |

---

## 一、核心结论（先说结果）

**一句话**：守门人 SL-180 已出具 hm_map 审核规则、127 行逐项审核通过并复签 `system_line_auxiliary`；本单走 DS-DE-008 六步把 registry 该行 `quality_status` 从「悬空的 `advice: pending`」收敛为「终态 `system_line_auxiliary`」，**hm_map 127 行数据零改动**，全流程留痕可复跑。

| 项 | 结果 |
|---|---|
| **registry 复签** | ✅ `stock_lhb_hm_map`：`advice: pending`→**`system_line_auxiliary`** |
| **数据零改动** | ✅ hm_map 127 行未动；source 全 manual、note 全含「民间估算」、无 score/方向列 |
| **六步留痕** | ✅ 备份 3990.7 MB + 副本验证 + 前后指纹 + diff + 新锚点 md5 `17c48949…` |

---

## 二、写前五项审核复核（复跑守门人 SL-180 A-1~A-4）

本单在写库前独立复跑守门人 §六五项审核（A-5 为本单动作），确认 127 行合规、可复签：

| # | 审核项 | 复跑实测 | 判定 |
|---|---|---|---|
| A-1 | source 标记全覆盖 | **127/127** 行 `source=manual` | ✅ |
| A-2 | 免责标六要素 | **127/127** 行 note 含「民间估算」 | ✅ |
| A-3 | 无 score/方向列 | 表结构无 score/direction/signal | ✅ |
| A-4 | 无自动合并营业部 | 仅游资本尊↔席位一对一精确映射（SL-180 §五已裁 E6 兼容） | ✅ |
| A-5 | admission 标记 | 写前 `advice: pending`→本单复签 `system_line_auxiliary` | ✅ |

**五项全过 → 满足 SL-180 §2.3 复签条件，执行写库。**

---

## 三、DS-DE-008 六步写库留痕

| 步 | 动作 | 结果 |
|---|---|---|
| **1 写前备份** | `data/de106/backup_20261119_173749.db` | ✅ **3990.7 MB**，md5 `3b1c32b55872bc5d6bd85e372108bb6d` |
| **2 副本验证** | `mode=ro` 连备份库核写前状态 | ✅ registry hm_map=`advice: pending`、hm_map 127 行、registry 47 行、A-1~A-3 复核全过 |
| **3 主库写入** | UPDATE registry stock_lhb_hm_map（quality_status+notes） | ✅ `advice: pending`→`system_line_auxiliary`；hm_map 数据不动 |
| **4 前后指纹** | registry 内容 md5 + 全表行数 | ✅ registry md5 `984cf0a7…`→`c3ee7c65…`；registry 仍 47 行 |
| **5 差异核对** | 备份库 vs 生产库逐表 diff + registry 逐行 diff | ✅ **表行数 diff=0**（数据零改动）；**registry 恰 1 行变更**=`stock_lhb_hm_map`；hm_map 127 行 |
| **6 新锚点** | `data/fingerprint_after_de106.json` | ✅ md5 `17c4894958e0305589135ed0b8d74a39` |

> **步骤5 说明**：「表行数 diff=0」指行数级无变化——registry 仍 47 行（仅 stock_lhb_hm_map 一行**内容**变更，由 registry 内容 md5 `984cf0a7→c3ee7c65` 证实）；`stock_lhb_hm_map` 数据表 127 行**完全未动**。这正是 SL-180 §七.3 要求：仅改 registry 元数据、不改表数据。

---

## 四、写后独立复跑核验

| 核验项 | 实测 | 结论 |
|---|---|---|
| registry quality_status | `system_line_auxiliary` | ✅ |
| hm_map 行数 | 127（未动） | ✅ |
| hm_map source 分布 | manual × 127 | ✅ |
| hm_map note 含民间估算 | 127/127 | ✅ |
| hm_map score/direction/signal 列 | 无 | ✅ |
| registry 总行数 | 47（未增减） | ✅ |
| 其余 stock_lhb_* 未误改 | seat_label_dict / inst_portrait_daily / seat_alias 仍 `advice: pending` | ✅ |
| 新锚点 md5 复算 | `17c48949…` 一致 | ✅ |

---

## 五、零越权自证

| 项 | 自证 |
|---|---|
| 前置条件 | ✅ 守门人 SL-180 已出具审核规则 + 127 行复签后才执行 |
| 不升 admitted | ✅ 复签为 `system_line_auxiliary`（档②展示层终态），非 `admitted`（SL-180 §三.3） |
| 不判 gate / 不解锁 DA-SYS-05 | ✅ gate1 仍 0/23、DA-SYS-05 仍 lock |
| 不动表数据 | ✅ hm_map 127 行零改动 |
| 不动 DA-STR-12 / OOS / B 族 | ✅ 未触 |
| 不误改他行 | ✅ 其余 stock_lhb_* 仍 `advice: pending` |
| 不改索引主表 / 不起子代理 | ✅ 未改、未起 |

---

## 六、交付物清单

| 类别 | 路径 |
|---|---|
| 六步脚本 | `data/de106/de106_build.py` |
| 写前备份 | `data/de106/backup_20261119_173749.db`（3990.7 MB） |
| 六步留痕 JSON | `data/de106/de106_trace_20261119_173749.json` |
| 新锚点 | `data/fingerprint_after_de106.json`（md5 `17c48949…`） |
| 交付件 | 本文件 |

---

## 七、可复跑证据（≥5 类）

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① registry stock_lhb_hm_map 写后状态
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name='stock_lhb_hm_map'"
# ② hm_map 数据零改动 + source/note 覆盖
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT COUNT(*),SUM(source='manual'),SUM(note LIKE '%民间估算%') FROM stock_lhb_hm_map"
# ③ 无 score/方向列
sqlite3 "file:data/fusiontrader.db?mode=ro" "PRAGMA table_info(stock_lhb_hm_map)"
# ④ registry 总行数 + 其余 stock_lhb_* 未误改
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name,quality_status FROM data_source_registry WHERE name LIKE 'stock_lhb_%'"
# ⑤ 新锚点 md5
"$PY" -c "import hashlib;print(hashlib.md5(open('data/fingerprint_after_de106.json','rb').read()).hexdigest())"
# ⑥ 六步留痕
ls -la data/de106/
```

---

## 八、移交（不在本单）

- **台账取号 DE-115**（前最大 DE-114），索引主表未改。
- 展示层 UI 补 caption「本页排序不构成买入依据」归开发另单（SL-180 §七.4）。
- 其余 `stock_lhb_*`（seat_label_dict/inst_portrait_daily/seat_alias）仍 `advice: pending`，待守门人各自复签后另单同步。

---

> **依据**：`裁定-SL-180-hm_map游资名录审核规则与复签-守门人.md`（§三.3/§六/§七）；用户 2026-11-19 17:36 执行指令；SL-177（system_line_auxiliary 终态先例）；DS-DE-102（hm_map 原始写入）；DS-DE-100 §5.2（档②用户裁定）；AR-025 §六 E6；DS-DE-008 六步写库（R1/R4/R11）；PM-088；B63-01。**gate1 仍 0/23，DA-SYS-05 仍 lock。**