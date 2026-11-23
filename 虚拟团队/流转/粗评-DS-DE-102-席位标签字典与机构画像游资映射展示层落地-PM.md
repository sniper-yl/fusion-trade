# 粗评 · DS-DE-102 · 席位标签字典与机构画像/游资映射展示层落地（PM）

> **性质**：PM 只读取证粗评（非独立复核、非质量定级、非结案依据）。R11 独立复核见 `复核单-DS-QA-039-...-测试质量.md`。
> **粗评对象**：`交付-DS-DE-102-席位标签字典与机构画像游资映射展示层落地-数据工程.md`（mtime 16:11:35）+ `data/de102/` 证据 + 生产库 `mode=ro` 重核。
> **派单**：`派单-DS-DE-102-席位标签字典与机构画像游资映射展示层落地-数据工程.md`（#280，PM-360，15:56:48）。

---

## 一、PM 独立只读核验

| 项 | PM 独立实测 | 与交付一致 |
|---|---|---|
| mtime 正序 | 派单 15:56:48 < 交付 16:11:35 ✅ | ✅ |
| `stock_lhb_seat_label_dict` | **318 行**（生产库只读） | ✅ |
| `stock_lhb_inst_portrait_daily` | **38 行** | ✅ |
| `stock_lhb_hm_map` | **127 行**（原 0 → 写入 127） | ✅ |
| `stock_lhb_seat` | **660 行（未动）** | ✅ |
| `stock_lhb_seat_alias` | **0 行（未动，不自动合并）** | ✅ |
| `data_source_registry` | **47 行（原 43 → +4）** | ✅ |
| 生产库 mtime | 16:09:31（DE-102 写库时段） | ✅ |

---

## 二、粗评结论（非定级）

**写库落地合格、粗评通过。**

- 三表建成、六步流程全过、registry 43→47、新锚点 `data/fingerprint_after_de102.json` 已写。
- 机构专用识别口径严格用 DS-DE-098（`seat_name='机构专用'→institution`），单日净买入 TOP5 与 DE-098 逐条吻合。
- B7 社区库 317 条打"民间估算"标、每条带 `evidence`、seat_alias 保持 0 行不自动合并（AR-025 E6）。
- 全表免责标 0 缺失；机构画像显式标"单日聚合机制成立·跨期待全量验证"（DS-QA-035 C-1）。
- 零越权全守住：4 表 registry 全 `advice: pending`、不升 admission、不进验证库、不判 gate、不解锁。

---

## 三、转 R11 关注点

### H-1（核心）：hm_map 写入 127 行是否构成"灌造数"
hm_map 原本 0 行，本单写入 127 行（B7 游资昵称映射，source=manual+民间估算）。需独立裁定：**在无守门人审核规则下写入 127 行是否构成 R1 灌造数？** 交付称"仅作展示参考层、非权威名录"，但写入行为本身是否越权？若守门人未审、写库行为先于审核，则属程序倒置。

### H-2：label_dict 318 行 confidence 字段是否有充分证据
每条标签带 `confidence`（A-高→high / B-中→medium / C-低→low），需独立抽查 confidence 分级的证据链是否充分（B7 社区库 317 条 confidence 是否由数据工程自行评估、有无证据链支撑）。

### H-3：inst_portrait_daily 38 行是否仅代表 2026-11-11 单日
须重核：38 行是否全为 `trade_date=2026-11-11`？单日聚合机制成立、跨期待全量验证标注是否覆盖全 38 行？

### H-4：registry 43→47 新增 4 行的字段是否合规
新增 4 行 registry 条目是否满足 registry 标准字段要求、`quality_status`/`level_tag` 是否标 `advice: pending` 而非 `admitted`？

---

## 四、边界
PM 未写库、未改 registry/源码、未升 admission、未判 gate、未解锁。**gate1 仍 0/23、DA-SYS-05 仍 lock**。质量定级与能否结案归 R11 独立复核；admission/展示口径定稿归守门人/架构另单。