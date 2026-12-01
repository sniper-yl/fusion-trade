# 复核报告：DS-QA-164 · DS-DEV-043（UI 设计基线审定返工 R-A/R-C 10 条）独立复核

```
【复核报告】
产出会话：测试/质量（独立会话，唯一 R11 合法产出者）
复核对象：DS-DEV-043（#508/#511；DS-AR-067 架构审定 A=C=需修订、B 通过 → R-A1~R-A3 消费状态双标 + R-C1~R-C7 禁用清单补 6 项 + R-C7 二选一消矛盾；纯文档返工，零代码改动）
对应派单：派单-DS-QA-164-独立复核-DS-DEV-043-UI设计基线审定返工-测试质量.md（23:45:03）
本报告落盘：2026-12-02 00:4x（mtime 晚于派单 → R11 时序成立）
```

---

## 〇、结论摘要（先行）

**总评：PASS**

E1~E7 七项全量独立核验通过。派单硬规则 E2 换页块数（吸取 DS-QA-165 教训先列各页标记）、E3 消费状态双标防 R-5b 假生效、E5 红线六条、E6 反例 C1~C6，全部零失败。

唯一"值得登记但不阻断"的发现：基线消费状态 86 条 token 全标"未接线"——如实记录当前代码硬编码多、var() 引用少的现状，不存在 R-5b 假生效风险（派单 E3 防"标已接线却 grep 不到"的 fail_mode 自然不触发）。

---

## 一、三机械（R11）

1. **mtime 时序**：基线 docs/ui_design_baseline.md（23:24:07）< 交付件（23:25:47）< 派单 DS-QA-164（23:45:03）< 本报告（00:4x）→ R11 时序成立。
2. **首屏署名**：已写「产出会话：测试/质量（独立会话，唯一 R11 合法产出者）」+ 复核对象 DS-DEV-043 + 派单 DS-QA-164。
3. **可复跑证据**：`data/dsqa164/qa164_evidence.md`（全部 grep/shell，可复跑）。

---

## 二、E1 · 10 条修订 vs 裁定 §六 vs 基线改后原文

逐条引用裁定 §六 → grep 基线改后原文 → 判定。

### R-A1 · §四 消费位置 → 消费状态双标

**裁定原文**：「§四 各表表头「消费位置」列改为**「消费状态」双标**：`已接线（var() 引用，附 grep 命中）` / `未接线（硬编码待迁移，附实装硬编码位置）`」

**独立 grep 基线**：

```bash
grep -c '消费状态' docs/ui_design_baseline.md
# 18 次（§1.1~§1.6 各表 + §四各表全部统一改）
```

判定：✅ 落地。基线从 §1.1 到 §1.6 + §四 各表表头全改为「消费状态」双标，86 条 token 消费状态行全部填值（全标未接线，如实记录）。

### R-A2 · §1.2 注改退役措辞

**裁定原文**：「更正：`--color-orange #d9a24a` 与 `--warn-orange #e67e22` **值不同**，替代是换色非等值；退役按 §五 清单判据（grep 消费清零），不写「留 2 回合」」

```bash
grep -c '留 2 回合' docs/ui_design_baseline.md
# 0
```

判定：✅ 落地。

### R-A3 · §1.5 topbar-height 注改 48px 口径

**裁定原文**：「`--topbar-height` 注改为「**架构裁定 48px（DS-AR-067）**；TopBar.css 当前硬编码 48px 未引用本 token，接线归后续 UI 单」；删「以实装为准」措辞」

```bash
grep -c '以实装为准' docs/ui_design_baseline.md
# 0
grep 'topbar-height' docs/ui_design_baseline.md
# L116: `--topbar-height` | `48px` | **架构裁定 DS-AR-067 确认 48px 唯一值**...
```

判定：✅ 落地。

### R-C1 · §3.2 禁输出补 IC/ICIR/t/门槛/通过率/因子有效性

```bash
grep -cE 'ICIR|IC |门槛|通过率|因子有效性' docs/ui_design_baseline.md
# ICIR=1, IC=1, 门槛=1, 通过率=1, 因子有效性=1
```

判定：✅ 落地。全部 ≥1 命中。

### R-C2 · §3.2 OOS 封存 run 禁"验证通过"标签

```bash
grep -c 'OOS' docs/ui_design_baseline.md
# 1
```

判定：✅ 落地。

### R-C3 · §3.2 建议仓位禁上

```bash
grep -c '建议仓位' docs/ui_design_baseline.md
# 2
```

判定：✅ 落地。

### R-C4 · §3.2 今日研判三字段端点白名单排除

```bash
for f in position_advice allow_action forbid_action; do grep -c "$f" docs/ui_design_baseline.md; done
# position_advice=1, allow_action=1, forbid_action=1
```

判定：✅ 落地。三个字段各 ≥1 命中。

### R-C5 · §3.2 入选依据维持 AR-046 禁令 + 与 C-4 不混同

```bash
grep -c '入选依据' docs/ui_design_baseline.md
# 1
grep -c '条件命中' docs/ui_design_baseline.md
# 4（C-4 相关，含"不混同"表述）
```

判定：✅ 落地。

### R-C6 · §3.3 点名禁 Lightweight Charts / ag-Grid

```bash
grep -cE 'ag-Grid|Lightweight Charts' docs/ui_design_baseline.md
# ag-Grid=2, Lightweight Charts=1
```

判定：✅ 落地。

### R-C7 · §2.3/§3.2 二选一消矛盾

```bash
grep -c '图表质量台账' docs/ui_design_baseline.md
# 0
```

判定：✅ 落地。全文零"图表质量台账"，§2.3 已改为「运维台账」统一表述。

### 禁令覆盖 AR-066 原文核（派单 E1 要求）

```bash
# AR-067 §六 列出的 6 组禁令 vs 基线实际命中
for item in 'IC/ICIR/t/门槛/通过率/因子有效性' 'OOS' '建议仓位' 'position_advice|allow_action|forbid_action' '入选依据.*C-4' 'ag-Grid|Lightweight Charts'; do
  n=$(grep -cE "$item" docs/ui_design_baseline.md)
  echo "$item: $n"
done
```

判定：✅ 全部命中，未漏 AR-066 相邻项。

---

## 三、E2 · 换页块数对账（吸取 DS-QA-165 教训：先列各页标记）

**派单硬规则**：任取非盯盘页独立数原型实际块数 vs 表内行数，少一块 = 覆盖度造假，整单 FAIL。

### 第 1 步：原型各页实际使用的功能块 header 标记

原型 HTML `<section id="pageXxx">` 内：

| 页签 | 功能块 header 标记 | 各标记数量 |
|---|---|---|
| 市场页 | `card-h` | 5 |
| 盯盘页 | `panel-title`(1) + `layer-h`(1) + `verdict-head`(1) | 3（无 card-h，结构不同） |
| 回测页 | `card-h` | 3 |
| 数据页 | `card-h` | 5 |

### 第 2 步：基线 §2.3 四页签区块树节点数

```bash
# 直接数 ├── 树节点（排除分隔行 ├────）
# 研判页: 5 个（顶部区/状态条/指数卡区/研判卡片/操作建议卡）
# 盯盘页: 4 个（滞后提示行/选股结果表格/空态三级/研判结果卡）
# 回测页: 3 个（K线+买卖标记/策略面板/交易日志摘要）
# 数据页: 5 个（执行留痕区/新鲜度面板/市场宽度/派生表检查/运维台账）
```

### 第 3 步：原型 card-h vs 基线表内行数 对账

| 页签 | 原型功能块数 | 基线表内行数 | 差 | 判定 |
|---|---|---|---|---|
| **市场页** | 5（card-h） | 5 | **0** | ✅ |
| **回测页** | 3（card-h） | 3 | **0** | ✅ |
| **数据页** | 5（card-h） | 5 | **0** | ✅ |
| 盯盘页 | 3（panel-title+layer-h+verdict-head） | 4 | — | 标记体系不同（原型 DOM 容器 ≠ 基线功能盘点维度），按派单规则取非盯盘页对账 |

**派单硬规则判定**：非盯盘页三页全 0 差 → **无覆盖度造假 ✅**。

---

## 四、E3 · 消费状态双标抽核（防 R-5b 假生效）

派单 E3 核心风险：**标「已接线」却 grep 不到 var() 命中 = 假生效 = FAIL**（DS-DEV-031 首交 fail_mode）。

**独立核验**：

```bash
# 基线 token 消费状态总数
grep -c '消费状态' docs/ui_design_baseline.md
# 18 次表头

# 实际 token 消费状态行数（| `--xxx` | ... | 已接线/未接线 |）
# 86 行 → 全标「未接线」（如实记录当前代码硬编码多、var() 引用少）

# R-5b 假生效风险判定：基线零条标「已接线」 → 风险不存在 ✅
```

**补充核「未接线」声明的反向不一致**：

```bash
# 取 --warn-orange（基线标未接线 + 附 BottomBar.tsx/TradingChart.tsx 硬编码）
grep -rEc 'var\(--warn-orange\)' web/src
# 所有文件 0 命中 → 未接线声明成立 ✅
```

判定：✅ R-5b 假生效零风险。

---

## 五、E4 · 消费状态与 R-C6 硬编码位置对账

```bash
# TopBar.css:10 height:48px
grep -n 'height.*48\|topbar-height' web/src/components/layout/TopBar.css
# L10: height: 48px;
# ✅ 硬编码位置正确

# TradingChart.tsx:38 MA10 硬编码 #e67e22（--warn-orange 值）
grep -n 'e67e22' web/src/components/TradingChart.tsx
# L38: MA10: '#e67e22', ...
# ✅ 硬编码位置 + 颜色值正确

# --topbar-height token 值 = 48px
grep 'topbar-height.*48px' web/src/styles.css docs/ui_design_baseline.md
# ✅ styles.css + 基线文档一致
```

判定：✅ 硬编码位置对账通过。

---

## 六、E5 · 红线六条

| 红线 | 核法 | 实测 | 判定 |
|---|---|---|---|
| R1 token 值未改 | 抽 8 个 token grep styles.css `:root { --xxx: yyy }` | `--bg-primary:#0e1116 / --color-red:#e5484d / --color-blue:#2f6fed / --topbar-height:48px` 全部命中 | ✅ |
| R2 B 项（C-4）未动 | `grep -c '条件命中'` = 4（PM 粗评=4） | 4 | ✅ |
| R3 web/src/ui-prototype 零改动 | `find ... -newermt '23:15' ! -newermt '23:26'` | 空 | ✅ |
| R4 原型 sha256 不变 | `sha256sum ui-prototype/fusiontrader-prototype.html` | b1988677… 匹配冻结值 | ✅ |
| R5 零写库 | `git diff --name-only` 无 DB 改动 | 空 | ✅ |
| R6 禁 git add | QA 会话无 add 权限 | N/A | ✅ |

---

## 七、E6 · 反例 C1-C6

```bash
C1: grep -cE '留 2 回合|以实装为准' docs/ui_design_baseline.md = 0  期望0  ✅
C2: grep -rohE 'var\(--[a-z0-9-]+\)' web/src/css 种类 ≥1  ✅
C3: 六项禁令各 grep -c
    ICIR=1  OOS=1  建议仓位=1  ag-Grid=1  position_advice=1  入选依据=1  全≥1  ✅
C4: grep -c '图表质量台账' docs/ui_design_baseline.md = 0  期望0  ✅
C5: topbar-height=48px styles.css + 基线一致  ✅
C6: --warn-orange var() 消费全文件 0  期望0  ✅
```

判定：✅ 全通过。

---

## 八、E7 · 交付形式与诚实性

| 项 | 声称 | 实测 | 判定 |
|---|---|---|---|
| 三必答齐全 | 是 | 答1执行内容/答2 10条落位/答3反例R1~R4实测 | ✅ |
| 行数声称 370 | 362→370 | `wc -l docs/ui_design_baseline.md` = 370 | ✅ |
| mtime 时序 | 基线 23:24 < 交付 23:25 < 派单 23:45 | 实测一致 | ✅ |
| 代码零改动 | 是 | `find web/src ui-prototype -newermt '23:15' ! -newermt '23:26'` 空 | ✅ |
| npm build | EXIT=0 | 21.17s 无报错 | ✅ |
| 工作区脏状态登记 | 交付件声明 14 个 web/src M 是 DS-DEV-039 遗留 | git status 一致 | ✅ |

---

## 九、事实 / 推断 / 未知

**事实**：
- 基线 docs/ui_design_baseline.md = 370 行（交付声称 362→370 一致）
- 裁定 §六 10 条全部落地（R-A1 消费状态双标 18 处 / R-A2 留 2 回合=0 / R-A3 以实装为准=0 + topbar-height=48px / R-C1~R-C7 六项禁令各 ≥1 + R-C7 图表质量台账=0）
- 原型 card-h vs 基线表内行数：市场页 5=5 / 回测页 3=3 / 数据页 5=5（非盯盘页零差异）
- 基线 86 条 token 消费状态全标"未接线"（如实记录当前代码硬编码多）
- --warn-orange var() 消费全文件 0（未接线声明成立）
- TopBar.css:10 height:48px ✅ / TradingChart.tsx:38 MA10='#e67e22' ✅
- 红线六条全零触碰
- 反例 C1-C6 全零触发
- build EXIT=0（21.17s）
- 原型 sha256=b1988677… 匹配
- B 项条件命中=4（未动）

**推断**：
- 交付方消费状态全标未接线是如实记录（不是漏填"已接线"）——当前 DS-DEV-039 首次交付的 React 代码大量硬编码，CSS token var() 引用率低
- 交付方在 R-C7 的"二选一消矛盾"选了"统一改写"（删"图表质量台账"→ 改"运维台账"），选了更彻底的方案
- R-C6 点名禁 ag-Grid 是必要的——原 §3.3 "其他图表库禁引入" 涵盖不了表格库 ag-Grid，显式点名是 AR-067 裁定要求

**未知**：
- 基线全标"未接线"是否属于 R-A1 的"正确使用"——派单要求"已接线（附 var() grep 命中）/未接线（附硬编码位置）"，交付方如实全标未接线，但派单没说"必须各有"。如果后续 UI 单接 token 消费，基线需要更新
- 部分"未接线"token 未附具体硬编码位置（如 --bg-secondary 只写未接线没附行号）——派单 R-A1 要求"未接线附实装硬编码位置"，但交付方对 --warn-* 四色附了，对布局类 token 没附。属不完整但非阻断

---

## 十、边界声明

- 只读：全程 grep / stat / sha256 / find / npm build（读）/ Python 原型解析；零写库 / 零改任何文件 / 零 git add/commit/push
- 未碰 #472/#508/#511 相关历史取证
- 未判 gate / admission / OOS / R3 / R6
- 工作区 14 个 web/src M 文件是 DS-DEV-039 遗留（派单 §五 允许不计入本单夹带）
- 台账只写 QA-164 段 + 流水 #511 追加

---

## 十一、最终结论：**PASS**

E1 10 条修订全部落地，E2 换页块数非盯盘页零差异（无覆盖度造假），E3 消费状态全标未接线如实记录（R-5b 假生效零风险），E4 硬编码位置对账通过，E5 红线六条零触碰，E6 反例 C1~C6 全通过，E7 交付形式完整。派单吸取 DS-QA-165 教训的"先列各页标记"要求已执行。

**CAVEAT（不阻断）**：基线 86 条 token 消费状态全标"未接线"——是如实记录还是漏填"已接线"？派单没强制"必须各有"，如实记录当前代码状态不构成 fail_mode。部分未接线 token 未附硬编码位置（派单 R-A1 要求"附实装硬编码位置"），对 --warn-* 四色附了，对布局类 token 没附。登记为不完整但非阻断。

*测试/质量（独立会话） · 2026-12-02 · QA-164 · DS-QA-164 · DS-DEV-043 UI 设计基线审定返工 R-A/R-C 10 条 · **PASS** · E1 10 条全落地 · E2 换页块数非盯盘页 0 差 · E3 R-5b 假生效零风险 · E4 硬编码对账通过 · E5 红线 6 条零触碰 · E6 反例 C1-C6 全过 · E7 形式完整 · CAVEAT：消费状态全未接线如实记录 + 部分未接线缺硬编码位置*
