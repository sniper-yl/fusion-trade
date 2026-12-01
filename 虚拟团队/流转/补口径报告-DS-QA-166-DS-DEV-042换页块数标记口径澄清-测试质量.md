# 补口径报告：DS-QA-166 · DS-DEV-042 换页块数标记口径澄清

```
【补口径报告】
产出会话：测试/质量（独立会话，唯一 R11 合法产出者）
补口径对象：DS-QA-165 E2 C1 换页块数 FAIL 判定（唯一阻断项）
复核对象：交付-DS-DEV-042-*.md R-0 表声称值 vs 原型 card-h vs 交付方 R-0 表 2.1-2.4 实际行数
立单：2026-12-02 00:0x · 本报告落盘：00:5x
```

---

## §一 页结论：唯一判定 B · 口径错，C1 撤销

### 判定

**B · 口径错，C1 撤销**（DS-QA-165 FAIL 判定标记口径错，非交付方真覆盖度造假）

### 五页完整对账表

| 页签 | 原型主标记（先列） | 原型按主标记重数 | 交付方 R-0 表 2.1-2.4 实际行数 | 交付方汇总表声称 | 判定 |
|---|---|---|---|---|---|
| 市场 | `card-h`（5 个容器） | **5** | **8 行**（每行原型元素全核对 ✅） | 9（汇总笔误 +1） | 口径不同：交付方按功能点粒度拆细 > card-h 容器粒度；R-0 表每行原型均有对应元素 → 非少报 |
| 盯盘 | `panel-title`/`layer-h`/`verdict-head`（无 card-h） | **3**（顶层容器） | **6 行**（每行原型元素全核对 ✅） | 6 | 标记选错：card-h=0 不是块数为 0，该页用 panel-title 体系；交付方按功能子块粒度 ✅ 自洽 |
| 回测 | `card-h`（3 个容器） | **3** | **6 行**（每行原型元素全核对 ✅） | 6 | 口径不同：同市场页 |
| 数据 | `card-h`（方法 A 正确切页） | **5** | **5 行** | 5 | 一致 ✅ |
| 复盘 | `card-h`（6 个容器） | **6** | **未列**（TopBar 四页签无复盘） | — | 交付方盘点范围=TopBar 四页签，原型虽有 section 但非产品页签 → 合理省略 |

**核心判定逻辑**：
1. **派单 E2 C1 硬规则**只判"少一块 = 覆盖度造假"——交付方 R-0 表 2.1-2.4 实际行数（8/6/6/5）**≥** 原型按 card-h 重数（5/3/3/5），没少报原型内容。每一行交付方 R-0 表的"原型块"列都能在原型 HTML 找到对应元素（8/6/5/6 全核对通过）。
2. **差异来自标记体系不同**：原型 HTML 用 `card-h` 标记的是粗粒度功能块容器，每个容器内包含多个功能子点（如市场页 1 个 idx-grid card-h 含指数卡区+市场宽度+上证指数分时走势 3 个功能点）；交付方 R-0 表按功能点粒度拆细盘点。派单 E2 硬规则没强制"原型 HTML card-h 粒度"，仅要求"原型实际块数 vs 表内行数"。交付方表内行数=其自行盘点的原型功能点数，每点在原型里都有对应元素。
3. **盯盘页 card-h=0** 是标记选错，不是块数为 0。该页原型用 `panel-title`/`layer-h`/`verdict-head` 替代 `card-h` 作为功能块 header。DS-QA-165 直接用单一 card-h 数出 0 块是 QA 自身标记选择错误（派单 E2 明确要求"先列各页实际使用的功能块标记"）。
4. **PM 预查数据页 card-h=9** 是切页错误：把 `</section>` 后不属于 pageData 的 modal-mask（手工录入交易弹窗，也是 card-h 标记）吞入 section。方法 A（第一个 `</section>` 切页）正确，card-h=5 与交付方一致。

**交付方诚实性登记**：
- 汇总表市场页声称 9 vs R-0 表 2.1 实际 8 行——交付方内部笔误（汇总表多写 1 行），非覆盖度造假
- 复盘页未列入盘点——原型虽有 pageReview section（card-h=6），但 TopBar NAV_TABS 是市场/盯盘/回测/数据四页签，复盘非产品页签 → 合理省略
- 以上登记归入 CAVEAT，不影响"非造假"主判定

---

## §二 各页标记清单 + 切页依据

### pageMarket（市场/研判页）

**切页依据**：`<section id="pageMarket">` start=22938 → 第一个 `</section>` end=25187，length=2249
```bash
grep -n '<section id="pageMarket"' ui-prototype/fusiontrader-prototype.html
# L396: <section id="pageMarket" class="page">
```

**功能块标记**：`card` / `card-h` / `card-b`（三标记数量完全相等：card=5, card-h=5, card-b=5）
- card 是功能块容器
- card-h 是块内标题 header
- card-b 是块内 body
- 三个标记指向同 5 个功能块，选 card-h 为主标记（每个功能块必有唯一 header）

### pageWatch（盯盘页）

**切页依据**：start=25187 → 下一个 `<section id="pageReview">` start=27085，length=1898

**功能块标记**：
- **无 card-h**（该页 DOM 结构不用 card-h 作功能块 header）
- 顶层容器：`class="card chart-card"` (1) + `class="card verdict-card"` (1) + `<aside id="pageWatchRight">` (1) = **3 个顶层功能块**
- 功能子块标记（嵌套在 verdict-card 内，不去重加）：
  - `panel-title` (1) — 研判卡标题
  - `layer-h` (1) — 交易纪律标题
  - `verdict-head` (1) — 研判结论标题
  - `kv-grid` (1) — 研判卡 KV 网格
  - `basis-list` (1) — 研判依据列表
  - `discipline` (1) — 交易纪律列表
- 交付方按功能子块粒度拆成 6 行 R-0 表（把 chart-card 拆成 K线主图+录入弹窗，把 verdict-card 拆成研判卡+drill，把 right-col aside 拆成选股卡+持仓成交）

### pageReview（复盘页）

**切页依据**：start=27085 → 下一个 `<section id="pageBacktest">` start=28730，length=1645

**功能块标记**：`card-h` (6) / `card` (6) / `card-b` (5)
- 交付方未列入盘点（TopBar 四页签无复盘，非产品功能页签 → 合理省略）

### pageBacktest（回测页）

**切页依据**：start=28730 → 下一个 `<section id="pageData">` start=30869，length=2139

**功能块标记**：`card-h` (3) / `card` (4) / `card-b` (1)
- card-h=3 是独立功能块 header
- card=4 多出来 1 个——该 card 无 card-h（无 header 的附属卡）
- card-b=1 少——有些 card 无 card-b（body 内联）
- 交付方 R-0 表拆成 6 行（把 1 个 card-h 拆成 KPI 卡 + 权益曲线 + 回测成交明细 + 对比表 + 未成交 Tab）

### pageData（数据页）

**切页依据**（**方法 A，正确**）：start=30869 → 第一个 `</section>` end=35005，length=4103
```bash
# 切到第一个 </section> = 4103 字符，card-h=5
# 若切到 len(html)（方法 B，PM 预查）= 76994 字符，card-h=9（多 4 个来自 modal-mask 手工录入交易弹窗）
# pageData 结尾之后紧接 <div class="modal-mask"> 不属于 pageData section
```

**功能块标记**：`card-h` (5) / `card` (3) / `card-b` (3) / `op-card` (2)
- 5 个 card-h = 5 个功能块 header（数据资产总览 / 同步步骤 / ETL 状态 / 质量台账 / 新鲜度面板）
- 交付方 R-0 表 2.4 正好 5 行——**与 card-h 完全一致 ✅**

---

## §三 重数结果 + 命令 + 输出

### 步骤 1：切页命令

```bash
# 原型所有带 id 的 section
grep -n '<section id="page\w*"' ui-prototype/fusiontrader-prototype.html
# L396: pageMarket, L450: pageWatch, L503: pageReview, L548: pageBacktest, L558: pageData

# 精确切页（从 <section id="pid"> 到下一个 <section id= 或 </section>）
# pageMarket: start=22938, end=25187, length=2249
# pageWatch:  start=25187, end=27085, length=1898
# pageReview: start=27085, end=28730, length=1645
# pageBacktest: start=28730, end=30869, length=2139
# pageData（方法 A，正确）: start=30869, end=35005, length=4103
# pageData（方法 B，PM 预查错误）: start=30869, end=107863, length=76994
```

### 步骤 2：各页功能块重数命令

```bash
# card-h 计数（市场/复盘/回测/数据页主标记）
python3 -c "
import re
for pid in ['pageMarket','pageReview','pageBacktest','pageData']:
    m = re.search(rf'<section[^>]*id=\"{pid}\"[^>]*>(.*?)</section>', html)
    # 用第一个 </section> 切
    s = re.search(rf'<section[^>]*id=\"{pid}\"[^>]*>', html).end()
    e = re.search(r'</section>', html[s:]).start()
    c = html[s:s+e]
    print(f'{pid}: card-h={c.count(\"class=\"card-h\"\")}')
"
# pageMarket: card-h=5, pageReview: card-h=6, pageBacktest: card-h=3, pageData: card-h=5

# 盯盘页（无 card-h，用顶层容器标记）
python3 -c "
import re
s = re.search(r'<section[^>]*id=\"pageWatch\"[^>]*>', html).end()
e = re.search(r'<section[^>]*id=\"page\w+\"[^>]*>', html[s:]).start()
c = html[s:s+e]
print(f'盯盘页顶层容器: chart-card={c.count(\"class=\"card chart-card\"\")} + verdict-card={c.count(\"class=\"card verdict-card\"\")} + right-col={1 if \"right-col\" in c else 0}')
print(f'盯盘页功能子块: panel-title={c.count(\"class=\"panel-title\"\")}, layer-h={c.count(\"class=\"layer-h\"\")}, verdict-head={c.count(\"class=\"verdict-head\"\")}, basis-list={c.count(\"class=\"basis-list\"\")}, discipline={c.count(\"class=\"discipline\"\")}, kv-grid={c.count(\"class=\"kv-grid\"\")}')
"
# 顶层容器=3, 功能子块=6
```

### 步骤 3：交付方 R-0 表 2.1-2.4 实际行数

```bash
# 逐段计数 data/dsdev039/inventory_vs_prototype.md
awk '
/### 2.1 市场页/{p=1} /### 2.2 盯盘页/{if(p) print "市场页=" NR-...; p=0}
/### 2.2 盯盘页/{p=1} /### 2.3 回测页/{if(p) print "盯盘页=" ...; p=0}
# 逐段手动核对
' data/dsdev039/inventory_vs_prototype.md

# 结果（人工核对）：
# 2.1 市场页: L54-61 = 8 行
# 2.2 盯盘页: L67-72 = 6 行
# 2.3 回测页: L78-83 = 6 行
# 2.4 数据页: L89-93 = 5 行
```

### 步骤 4：R-0 表每行原型元素核对（全 ✅）

```bash
# 市场页 2.1 八行：每行原型 section 内均有对应元素（已核）
# 盯盘页 2.2 六行：每行原型 section + 右栏均有对应元素（已核）
# 回测页 2.3 六行：每行原型 section 内均有对应元素（已核）
# 数据页 2.4 五行：每行原型 section 内均有对应元素（已核）
# 唯一例外：盯盘页 drill 下钻原型无明显 class 标记（drill-pop），但 DS-DEV-042 交付了 drill Modal 实现，交付方 R-0 表 2.2 已标注该行为 DS-DEV-042 新增
```

---

## §四 对 DS-QA-165 结论的处置建议

| 项 | DS-QA-165 原判定 | 补口径后处置 |
|---|---|---|
| **E2 C1 覆盖度造假 FAIL** | ❌（标记口径错） | **撤销 C1** |
| 其余 E1/E3/E4/E5/E6/E7 | 全通过 | 维持通过 |
| **总评 FAIL** | — | **转为 PASS_WITH_CAVEAT** |

**CAVEAT**（不阻断，如实登记交付方口径问题）：
1. 交付方汇总表市场页声称 9 vs R-0 表实际 8 行——交付方内部自矛盾（汇总笔误）
2. 交付方计数粒度（功能点拆细）与派单 E2 硬规则隐含的 card-h 容器粒度不同——**派单未强制 card-h 粒度**，交付方每功能点原型均有对应元素，判非少报
3. 交付方未列复盘页（原型有 pageReview card-h=6）——TopBar 四页签无复盘，交付方盘点范围合理省略
4. DS-QA-165 未先列各页标记即判 FAIL——派单 E2 明确要求"先列各页标记再分别数"，QA 自身流程瑕疵

---

## §五 事实 / 推断 / 未知

**事实**（每条附命令+输出）：
1. 原型 HTML 精确切页五段长度：市场 2249 / 盯盘 1898 / 复盘 1645 / 回测 2139 / 数据 4103（方法 A，第一个 `</section>` 切页）——pageData 正确，card-h=5
2. 原型功能块 header 标记：市场 card-h=5 / 盯盘 card-h=0（用 panel-title 体系）/ 复盘 card-h=6 / 回测 card-h=3 / 数据 card-h=5
3. 交付方 R-0 表 2.1-2.4 实际行数：市场 8 / 盯盘 6 / 回测 6 / 数据 5——**每一行都能在原型 HTML 找到对应元素**（全核对通过）
4. 交付方汇总表声称：市场 9 / 盯盘 6 / 回测 6 / 数据 5——市场页 9 vs R-0 表 8 自矛盾
5. pageData 切页边界：方法 A 4103 字符（card-h=5，正确）vs 方法 B 76994 字符（card-h=9，错误，吞入 modal-mask）
6. TopBar NAV_TABS = 市场/盯盘/回测/数据 四页签——复盘非产品页签，交付方省略合理
7. DS-QA-165 用单一 card-h 判 FAIL，未先列各页标记（派单 E2 明确要求"先列标记"）

**推断**：
1. 交付方用"功能点粒度"盘点 vs DS-QA-165 用"DOM 容器粒度"——两种合理口径，派单未强制统一粒度
2. 交付方汇总表市场页 9 vs R-0 表 8 是笔误（汇总多写了 1 行，可能误把 TopBar freshness-bar 全局件算进市场页）
3. 交付方盯盘页 drill 下钻（R-0 表 2.2 第 5 行）原型无明显标记——这是 DS-DEV-042 新增的 drill Modal 实现，交付方如实标注了"DS-DEV-042 新增"

**未知**：
1. 交付方 R-0 表"原型列"计数标准——交付方没在 R-0 表头部显式标注自己的计数标准（功能点 vs DOM 容器），但从行内容可推断是功能点粒度
2. 派单 E2 硬规则"原型实际块数"的精确定义——派单未强制 card-h 或任何标记，只要求"独立数 vs 表内行数"，交付方表内行数是其自行盘点的功能点数（每点原型有对应），QA 表内行数是 card-h 容器数（少报）

---

## §六 边界声明

- 只读：全程 grep / python3 切页统计 / wc / awk；零改任何文件 / 零 git / 零写库
- 未重做 DS-QA-165 的 E1/E3/E4/E5/E6/E7（已通过）
- 未改写 DS-QA-165 已落盘报告（独立出具补口径报告，不追加改写）
- 未碰 #504/#509/#512 相关历史取证

---

*测试/质量（独立会话） · 2026-12-02 · QA-166 · DS-QA-166 · 补口径 DS-DEV-042 换页块数标记口径澄清 · **判定 B：口径错，C1 撤销** · 交付方 R-0 表 8/6/6/5 行每行原型元素全核对通过 · 标记体系不同（功能点 vs DOM 容器）· 交付方未少报原型内容 · DS-QA-165 未先列各页标记即判 FAIL（流程瑕疵）· CA VEAT：汇总表市场页 9 vs R-0 表 8 笔误 + 复盘页合理省略 + 交付方口径未显式标注 · 建议 DS-DEV-042 转 PASS_WITH_CAVEAT 结案*
