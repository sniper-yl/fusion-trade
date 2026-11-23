# 复核报告 · DS-QA-069 · 独立复核 DS-DE-136（L3 五档盘口落地）（测试/质量）

- 复核角色：**测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
- 复核对象：交付-DS-DE-136-L3五档盘口落地-数据工程.md（mtime 2026-11-22 22:57:15）
  + `src/data/realtime/{quote,fivelevel,fivelevel_store}.py`
  + `tests/test_l3_five_level.py` + `data/dsde136/`
- 复核依据：复核单-DS-QA-069（PM-465，七关注点 C-1~C-7）、裁定-DS-AR-059 追加项A/B
- 复核时间：2026-11-22 23:xx
- 取证：`data/dsqa069/`（qa_c1_c2_c3.json、qa_c5_c7.json + 两个取证脚本，全部可重跑）

## 总评：**PASS_WITH_CAVEAT**

七关注点六项独立验证全过，核心防线（C-2 sanity 档序断言）经构造错序 fixture 实测确认**真在位、真能拦截**；C-7 四项遗留全部如实、无夸大隐瞒。唯一 caveat：**dry-run 留痕（dryrun_evidence.json）腾讯侧 3 行缺 `volume_unit` 顶层标注**——库中对应行 `volume_unit=hand` 正确、交付件 §三 表格也已标注腾讯量单位=手，仅落盘留痕对象漏记该字段，属留痕轻微不完整，非数据错误、非口径错误，不阻塞验收。

---

## C-1 · StockQuote 五档字段扩展（块 A）—— 独立计数坐实 ✅

- `dataclasses.fields` 独立计数：五档字段合计 20 = **新 16**（bid2~5_price/volume、ask2~5_price/volume）+ **旧 4**（bid1/ask1 price/volume 全保留）
- `to_dict()` 独立计数 = **31** 字段（原 15 + 新 16），16 个五档字段全部在位
- 与交付件 §二声明（16 新、31 总）一致，QuoteSource 三值口径未动

## C-2 · sanity 档序断言（块 B 核心防线）—— 构造错序 fixture 实测拦截 ✅

**独立构造 6 组 fixture 直调 `check_five_level_sanity`**（非仅读代码，实测拦截）：

| fixture | 预期 | 实测 |
|---|---|---|
| 正确档序（bid 递减/ask 递增/bid1≤ask1） | 放行 | ✅ pass=true，violations=[] |
| bid3=10.90 > bid2=10.83（买档递增） | 拦截 | ✅ 检出"bid3=10.9 > bid2=10.83（买档应递减）" |
| bid1=11.00 > ask1=10.50 | 拦截 | ✅ 检出"bid1=11.0 > ask1=10.5（买一应<=卖一）" |
| ask2=10.85 < ask1=10.90（卖档递减） | 拦截 | ✅ 检出"ask2=10.85 < ask1=10.9（卖档应递增）" |
| 整档买档倒挂（bid1 最低） | 拦截 | ✅ 4 条违规全部逐档列出 |
| 缺档（price=0 的档位） | 跳过不误报 | ✅ pass=true，violations=[] |

**字段数下限断言（防"固定下标、上游加列静默错位"）独立验证**：
- 腾讯短串（10 字段 < 30）→ 报错"腾讯字段数不足(10<30)，无法定位五档（防错位）"，ok=False ✅
- 新浪短串（7 字段 < 32）→ 报错"新浪字段数不足(7<32)，无法定位五档"，ok=False ✅
- 正常腾讯 fixture → 解析通过、sanity_pass=true，bid1=10.86/bid5=10.8/ask5=10.91 ✅

结论：档序断言**真的在位且真能拦截错序**，缺档跳过逻辑（仅 price>0 参与比较）不误报，双保险防线成立。

## C-3 · 库侧独立核查 —— 零污染 + 仅写 sanity_pass=True 行 ✅

- **生产库 md5 独立复算**：`data/fusiontrader.db` = `4c3164482ca10697ed6edaf883afd650`，与交付声明 before/after 一致，**生产核心库未被污染**
- **实时库只读查询**（`store_sys_realtime.db` mode=ro）：`realtime_five_level_snapshot` 共 **9 行**（3 票 × 3 源），**全部 `sanity_pass=1`**，无任何违规行入库
- **单源标记在位**：vendor ∈ {tencent, sina, tdx}，source=realtime，volume_unit 正确标注（tencent/tdx=hand、sina=share）
- 抽查数值：600000 三源 bid1=10.86/ask1=10.87/bid5=10.8/ask5=10.91，三源完全一致

## C-4 · 单测独立复跑 ✅

`python -m pytest tests/test_l3_five_level.py -v`（项目解释器，独立会话执行）：**8 passed**，覆盖字段构造/to_dict/三源解析/sanity 正反例/三源对齐，与交付件 §五 声明一致。

## C-5 · dry-run 留痕机械核对 ✅（含 1 处留痕轻微不完整，见 caveat）

- 留痕结构：三票（sh600000/sz000001/sh600519）× 三源（tencent/sina/tdx）共 9 条，**全部 sanity_pass=true**
- **留痕 vs 库中实际行逐条比对**：code、bid1/ask1/bid5/ask5 四档价格 **零不一致**
- 量单位未换算核实：600000 腾讯 493手 vs 新浪 49300股（=493×100，仅标注不换算，R1 合规）
- 三源一致性对拍：三票 bid1/ask1 跨源相对误差全为 0.0
- 时间戳核实：腾讯 20261120161459、tdx HQTime 153002，均为 **2026-11-20 收盘后快照**（非盘中）
- **caveat 坐实**：`dryrun_evidence.json` 腾讯侧 3 行缺 `volume_unit` 顶层标注（库中 hand 正确）；sina/tdx 标注齐全

## C-6 · R11 三机械校验 + 硬边界 ✅

- **mtime 正序**：代码（22:45 quote.py / 22:46 fivelevel.py / 22:49 dryrun 脚本 / 22:53 fivelevel_store.py / 22:55 单测）< 交付件（22:57）< 复核单（23:07），交付先于派单、时序正序
- **首屏署名**：交付件首屏"交付 · DS-DE-136 · L3 五档盘口落地（数据工程）"，复核单署名测试/质量真独立会话
- **证据可复跑**：错序 fixture、单测、md5 复算、只读查库全部本会话独立执行，取证落 `data/dsqa069/` 可重跑
- **硬边界**：`src/indicators/*.py` 源文件最新 mtime=2026-11-13，远早于交付，**未触碰**；未判 gate（0/23）；"双源交叉验证通过"仅作禁写条款出现（交付件 L140），**未作结论声称**；生产库零写坐实

## C-7 · 四项遗留如实性 —— 全部如实，无夸大隐瞒 ✅

| 遗留 | 独立核实 | 结论 |
|---|---|---|
| 东财兜底未实装 | fivelevel.py 无 `parse_eastmoney_five_level`，eastmoney 仅出现在 vendor 注释；降级链实为腾讯→新浪→通达信 | 如实 |
| 盘中实测待交易时段 | dry-run 时间戳确为收盘后快照（16:14/153002），交付件 §十.2 明确"本单不写'盘中实时五档已验证'" | 如实，无冒充 |
| 量单位不统一 | 库中仅 `volume_unit` 标注、未擅自换算（493手 vs 49300股原样并存） | 如实 |
| 采集未接入主作业 | `r5_realtime_snapshot.py` mtime=22:12 当天早时段，早于本次交付代码，主作业未被改动 | 如实 |

---

## W-1（caveat，非阻断）

**dry-run 留痕腾讯侧缺 volume_unit 标注**：`data/dsde136/dryrun_evidence.json` 中 tencent 的 3 条 result 对象无 `volume_unit` 字段（sina/tdx 均有），而库中对应行 `volume_unit=hand` 正确、交付件 §三 映射表也已标注腾讯量单位=手。属落盘留痕的对象结构轻微不完整，不影响入库数据正确性与口径，不阻塞本单验收。建议后续 dry-run 脚本在腾讯侧 result 一并落 `volume_unit=hand`，保持三源留痕结构对齐。

## 独立意见

1. **核心验收点成立**：sanity 档序断言 + 字段数下限断言构成对"上游加列静默错位"的有效双防线，经构造错序 fixture 实测拦截，符合派单 C-2 的核心要求；"仅写 sanity_pass=True 行"的写入纪律在库侧坐实（9 行全 1，无违规行混入）。
2. **盘后 dry-run 的诚实标注**符合 DS-DEV-011 同型 caveat 惯例：dry-run 证明的是"解析/映射/存储/断言链路在真实响应下可跑通"，不证明"盘中实时刷新可用"，边界表述无夸大。
3. **建议**：W-1 留痕标注补齐可由数据工程在下个采集类单顺手落（一行字段），无需单独返工；盘中实测待交易时段首跑复验是后续集成单（接入主作业）的前置验证项，建议 PM 在集成单派单时把"交易时段 sanity 在线拦截复验"写进验收项。

**依据**：复核单-DS-QA-069（PM-465）、R11 独立复核协议、R7 只增不改、01-红线与约束.md R1/R4/R5/R7/N-5、PM-088 禁语、裁定-DS-AR-059 追加项A/B。
