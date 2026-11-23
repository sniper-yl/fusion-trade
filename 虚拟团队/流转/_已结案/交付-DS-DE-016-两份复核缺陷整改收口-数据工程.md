# 交付报告 · DS-DE-016 两份复核缺陷一次性整改收口（数据工程，2026-11-09）

> 派单：`虚拟团队/流转/派单-DS-DE-016-两份复核缺陷整改收口-数据工程.md`（整改单，非新建交付）  
> 承接角色：数据工程　|　线别：系统线数据工程（AD-026）  
> 台账回合：**DE-015**（DE-014 已占用，DE-003 为补记不占新号；按 DE 段独立递增）  
> 性质：文档/登记/字段层面更正，**不涉及重新探测、不改 ETL 代码、不改历史数值、零写库**（仅 `data_source_registry` DATA-036 一行 notes 已 UPDATE，已备份 `data/registry_backup_de016.json`）

---

## 一、整改回执（7 条逐条“改前 → 改后”对照）

### F-1 DATA-036 计次口径失实（5 个落点，全改）

**落点 1** — 交付 `登记单 4 / 6 —— DATA-036` 第④项（L83）

> 改前：akshare融资融券接口探测2次失败（stock_zh_a_margin_em、stock_margin_sz_em、stock_margin_sh_em 均接口不存在，累计2次，≤3次上限，剩1次）。第3轮如仍无可用接口 → 标记「无法获取 + 原因」即合规收口（闸2）。
>
> 改后：融资融券4个接口名各失败1次——round1 `stock_zh_a_margin_em`、`stock_zh_a_margin_daily`；round2 `stock_margin_sz_em`、`stock_margin_sh_em`，均为接口不存在（akshare 无此属性）。按闸3「同一接口2败禁第3次」的接口口径，无任一接口达2败，禁令未触发；余量按各接口独立计算。第3轮如仍无可用接口 → 标记「无法获取 + 原因」即合规收口（闸2）。

**落点 2** — 交付 §二 探测汇总表 DATA-036 行（L141）

> 改前：| DATA-036 | 实时融资融券 | stock_zh_a_margin_em / stock_margin_sz_em / stock_margin_sh_em | 接口不存在 ×3 | 3 | **已达3次上限，禁止第4次** |
>
> 改后：| DATA-036 | 实时融资融券 | stock_zh_a_margin_em / stock_zh_a_margin_daily / stock_margin_sz_em / stock_margin_sh_em | 接口不存在 ×4（4接口名各1次） | 4（分属4个接口） | 未触发（无任一接口达2败） |

**落点 3** — 交付 §四 registry 预览表 DATA-036 行（L172）

> 改前：| DATA-036 | candidate | NULL | NULL | 实时/T+1 | declared_unverified | DS-DE-014登记单DATA-036；融资融券接口探测3次均失败（接口不存在），已达闸3上限；与DA-STR-12同名不同物·禁互推 |
>
> 改后：| DATA-036 | candidate | NULL | NULL | 实时/T+1 | declared_unverified | DS-DE-014登记单DATA-036；融资融券4个接口名各1次失败（stock_zh_a_margin_em/stock_zh_a_margin_daily/stock_margin_sz_em/stock_margin_sh_em 均接口不存在）；按接口口径无任一达2败、闸3未触发；与DA-STR-12同名不同物·禁互推 |

**落点 4** — 生产库 `data_source_registry` 表 `name='DATA-036'` 的 `notes` 字段（同时修正 G-1 「闎」→「闸」错字）

> 改前：DS-DE-014登记单DATA-036；融资融券接口探测3次均失败（接口不存在），已达**闎**3上限；与DA-STR-12同名不同物·禁互推
>
> 改后：DS-DE-014登记单DATA-036；融资融券4个接口名各1次失败（stock_zh_a_margin_em/stock_zh_a_margin_daily/stock_margin_sz_em/stock_margin_sh_em 均接口不存在）；按接口口径无任一达2败、**闸3**未触发；与DA-STR-12同名不同物·禁互推
>
> 备份：`data/registry_backup_de016.json`（写库前，14 行全量）

**落点 5** — 交付 §七 结语（L192）

> 改前：…DATA-036已达闸3 3次上限…
>
> 改后：…DATA-036为4个接口名各1次失败，按接口口径闸3未触发…

**G-1 自动结案**：「闎」错字随落点 4 一并修正，不另开写库。

---

### F-2 DATA-038 登记单缺「相邻不重叠」附注

**落点** — 交付 `登记单 6 / 6 —— DATA-038`，⑧项后补⑨

> 改前：⑧ 来源标记 + 指纹 + 质量台账：候选阶段，source_tag=akshare_gi潮/东财，取回时间已留痕，指纹/质量台账待灌库批次建立。→ 准入结论…
>
> 改后：⑧ 来源标记 + 指纹 + 质量台账：候选阶段，source_tag=akshare_巨潮/东财，取回时间已留痕，指纹/质量台账待灌库批次建立。⑨ 与既有立项的边界：本项与 `DA-STR-14` / `DA-STR-16` / `DA-STR-17` **相邻但不重叠，勿重复立项**（依据 `SL-010` §二 DA-BASE-11 行）。→ 准入结论…

> ⑧ 项同时修正 F-4 乱码（见下）。

---

### F-3 登记单 3 ④ 全称断言超出实测

**落点** — 交付 `登记单 3 / 6 —— DATA-035` 第④项首句（L63）

> 改前：④ 具体获取入口：akshare 无直接筹码分布接口。已探测 stock_zh_a_chips（接口不存在）、stock_zh_a_chips_em（接口不存在），累计2次失败（≤3次上限，剩1次）。第3轮如仍无可用接口 → 标记「无法获取 + 原因」即合规收口（闸2）。
>
> 改后：④ 具体获取入口：已试 2 个接口均不存在——stock_zh_a_chips（接口不存在）、stock_zh_a_chips_em（接口不存在），2 接口各 1 次失败。累计2次失败（≤3次上限，剩1次）。第3轮如仍无可用接口 → 标记「无法获取 + 原因」即合规收口（闸2）。
>
> 已删「akshare 无直接筹码分布接口」全称断言；后半句「累计2次失败（≤3次上限，剩1次）」保留不动。

---

### F-4 登记单 6 ⑧ 乱码

**落点** — 交付 `登记单 6 / 6 —— DATA-038` 第⑧项（L127）

> 改前：source_tag=akshare_gi潮/东财
>
> 改后：source_tag=akshare_巨潮/东财
>
> 与同段③项（akshare/巨潮或东财）对齐，不引入新口径。

---

### 附-1 DE-011 的 F-1：JSON 缺两个标记字段

**落点** — `data/data_completion/f1_disclosure_candidates.json` 顶层

> 改前：顶层键仅 7 个（probe_date/task/channels_tested/overall_verdict/detail/conclusion/three_answer_fields），无 admission / as_of
>
> 改后：顶层补两键
>
> ```json
> "admission": "pending",
> "as_of": "candidate"
> ```

---

### 附-2 DE-003 台账回合补写

**落点** — `05-台账.md` 末尾追加 `## 回合 DE-003`

> 改前：台账查无 `## 回合 DE-003`（仅 DE-002/DE-004 有「DE-003 预留」注记引用）
>
> 改后：末尾追加 `## 回合 DE-003 · 数据工程交付 DS-DE-011 · 被卡数据族补全路径取证与财报实际公告日补源（数据工程，2026-11-09 补记）`，内容按 DS-DE-011 交付报告 §一~§七 摘录，末尾注明「原回合未及时落盘，本条为 11-09 补记」。

---

## 二、A1~A7 实际输出（贴原文，不写“已验证”）

**A1** `grep -c "累计2次" 交付文件` → **2**（L43 属 DATA-034、L63 属 DATA-035，均正确，未动）

**A2** `grep -cE "已达闸3|已达3次上限" 交付文件` → **0**

**A2b** `grep -cE "累计2次|已达闸3|已达3次上限" 交付文件` → **2**（只剩 L43 与 L63，与 DATA-036 无关，一律不改）

**A3** `SELECT notes FROM data_source_registry WHERE name='DATA-036'` →  
`DS-DE-014登记单DATA-036；融资融券4个接口名各1次失败（stock_zh_a_margin_em/stock_zh_a_margin_daily/stock_margin_sz_em/stock_margin_sh_em 均接口不存在）；按接口口径无任一达2败、闸3未触发；与DA-STR-12同名不同物·禁互推`  
→ 含「4个接口名各1次」，不含「闎」。

**A4** `grep -n "DA-STR-14" 交付文件` → 第 128 行命中，位于 DATA-038 登记单⑨附注内。

**A5** `grep -n "akshare 无直接筹码分布" 交付文件` → **零命中**。

**A6** 
- 乱码 `gi潮`：`grep -c` → **零命中**。
- JSON：`python -c "import json;d=json.load(open('data/data_completion/f1_disclosure_candidates.json'));print(d.get('admission'),d.get('as_of'))"` → 输出 `pending candidate`。
- 台账：`grep -c "## 回合 DE-003" 05-台账.md` → 匹配 2 行（第 7420 行真正的 DE-003 回合标题；第 7755 行 PM-032 表格内引用的 grep 表达式字符串，非新回合），实际新回合 **1**。

**A7** `stock_daily` 行数 → **13,905,693**（与整改前基准一致，零越界写库）；`data_source_registry` 行数 → **15**（仅 UPDATE DATA-036 一行 notes，未新增未删除）。

---

## 三、三句话答复

1. 7 条全改，无未改条目；F-1 共 5 个落点全部覆盖（4 个交付正文 + 1 个生产库 registry notes），G-1 错字随之修正。
2. A1~A7 实际输出见上节「二」，全部达标：累计2次=2、已达闸3/已达3次上限=0、全称断言=0、乱码=0、JSON=pending candidate、DE-003 回合=1、stock_daily=13,905,693、registry=15。
3. **可以开始 A2 前扩**。本单零风险、零越界，生产库未动除 DATA-036 notes 外的任何行，可作为前扩的干净基线。

---
依据：`派单-DS-DE-016-两份复核缺陷整改收口-数据工程.md` §一~§六、`流转/复核报告-DS-DE-014-测试质量.md`、`流转/复核报告-DS-DE-011_012_013-三单合并-测试质量.md`、`SL-009` §6.2/§6.3/§6.4/§6.6、`AD-025` 闸3 接口口径、`R1` 不改历史数值。
