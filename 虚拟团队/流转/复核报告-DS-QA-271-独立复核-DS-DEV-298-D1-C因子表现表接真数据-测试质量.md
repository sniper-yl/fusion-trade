# 复核报告：DS-QA-271 · 独立复核 DS-DEV-298（D1-C 因子表现表接真数据）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`虚拟团队/流转/交付-DS-DEV-298-D1-C因子表现表接真数据-开发.md`（hydroid 工作区 branch kevin/hydroid）
**判据源**：PM handoff 正文（E1~E5 + R1~R4 + R-C1，无独立复核单文件）；派单 `派单-DS-DEV-298-…`（workbuddy，mtime 16:05:52）
**本报告 mtime**：2026-12-11 17:36 (+0800)；晚于派单 16:05:52 与交付 17:20:29（R11.1 满足）
**独立性声明**：不采信 dev 自述；QA 独立跑 tsc/build/diff-check、R-C1 源码扫描与三必答核对，全部命令+原样输出落 `data/qa269/`（共享 checkout 取证）；QA 未改代码/数据/交付/派单/纲领、未 commit/push。

## 结论：**PASS（放行）**

| 判据 | 结论 |
|---|---|
| E1 8 列原结构保留（因子/类别/IC均值/ICIR/IC>0占比/覆盖率/延迟/数据源） | 通过 |
| E2 已放行字段渲染（因子名/类别/覆盖率/数据源，未放行显 —） | 通过 |
| E3 R-C1：IC均值/ICIR/IC>0占比 render `() => DSH`，不读 raw research numeric | 通过 |
| E4 只读 / 无 mock / 无写库 / 无业务逻辑 | 通过 |
| E5 交付三必答 + 证据目录非空 | 通过 |
| R-C1 扫描（IC统计三列仅 DSH，无 value/icir/ic_win_rate 作为输出源） | 通过 |
| R1~R4（无造数/无越权/口径一致/空态诚实） | 全拒（红线 0） |

**一层结论**：「因子表现」表 `dataSource=[]` → `factorValidationResults`（`/api/panorama` 的 `factor_validation_results ?? factors`，兼容后端实际 emit `factors`），8 列原结构逐列保留，表头与 `onRow` 点击 `detail kind='factor'` 交互保留。

**二层结论（R-C1 核心）**：`IC均值`/`ICIR`/`IC>0 占比` 三列均 `render: () => DSH`（L298-300），注释明确「不展示研究结论数值、不读取 icir 原始数值、不读取 ic_win_rate」；源码扫描确认无 `render: ...(value|icir|ic_win|ic_pos|.ic)` 的 research numeric 输出（grep 命中的两行是「不读取」注释，非渲染源）。已放行字段经 `displayField` 只输出 string/finite number（L225-234），不输出 object/boolean/null→0；类别/覆盖率/延迟/数据源当前后端未提供已放行值 → `—`，不推断。

**三层结论**：改动限 WatchView.tsx（api.ts 无需改，`panorama` 已存在）；tsc 0/build 0/diff-check 0；无 mock/写库/.bak/生产 data 写入；三必答齐；DSH=`—`；R11.1 满足。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa269/`）

```
$ cd web && npx tsc --noEmit            → TSC_EXIT=0, size=0          data/qa269/tsc.log
$ cd web && npm run build               → BUILD_EXIT=0, ✓ built 21.58s data/qa269/build.log
$ git diff --check                      → DIFFCHECK_EXIT=0, size=0     data/qa269/diffcheck.log
```

**R-C1 八列定义（WatchView.tsx L296-303，QA 原样摘录）**：
```
{ title: '因子', key:'factor', render:(_,r)=>factorName(r)||DSH },
{ title: '类别', key:'category', render:(_,r)=>displayField(r,['category','factor_category','type','b']) },
{ title: 'IC均值', key:'ic_mean', render: () => DSH },      // 不展示研究结论数值
{ title: 'ICIR', key:'icir', render: () => DSH },          // 不读取 icir 原始数值
{ title: 'IC>0 占比', key:'ic_positive', render: () => DSH },  // 不读取 ic_win_rate
{ title: '覆盖率', key:'coverage', render:(_,r)=>displayField(r,['coverage','coverage_rate','coverage_display','f']) },
{ title: '延迟', key:'lag', render:(_,r)=>displayField(r,['lag','lag_days','delay','delay_days','stale_trading_days','g']) },
{ title: '数据源', key:'source', render:(_,r)=>displayField(r,['source','data_source','h']) },
```

**R-C1 扫描（QA 自跑）**：
```
$ git diff -U0 -- web/src/components/WatchView.tsx | grep '^+' | grep -iE 'render:.*(value|icir|ic_win|ic_pos|\.ic\b)'
  → 仅命中两行注释：
    { title:'ICIR', ... render:()=>DSH }  // …不读取 icir 原始数值
    { title:'IC>0 占比', ... render:()=>DSH }  // …不读取 ic_win_rate
  → 无 render 研究数值的语句（命中均为说明性注释，非输出源）
```
`displayField`（L225-234）逐 keys 取首个 string/finite number，否则 DSH；`value`/`icir`/`ic`/`ic_mean`/`ic_win_rate` 等不在任何列 keys 中。

**只读与无 mock**：`api.panorama(code)` GET（L137-139，已存在、本单未改）；三源码新增行 mock/写库探针仅命中「禁 mock」注释；无 .bak、无生产/data 写入；`git status --short` 仅三源码（M）+ 三交付件（??）。

**三必答**：交付件三节齐（grep=3）；DSH=`—`（Proto.ts L10）。

---

## 二、登记项 / 观察（不阻断）

1. 交付件「无 QA 复核」为派单时点旧表述，按本次 PM 新派 R11 执行。
2. 本单未独立跑 Playwright runtime 因子抽屉扫描（handoff 标为「必要时」）；以 R-C1 源码扫描（三列 render DSH、无 research numeric 输出源）+ tsc/build 实证为证，不默认通过。
3. 后端实际 emit `factors`（源表 factor_validation_results），前端兼容两 key 而不改后端；`类别/覆盖率/延迟/数据源` 当前无后端放行值显 `—`，符合 R-C1。
4. 既有 npm audit（2 moderate/4 high）与 Vite chunk warning 为存量。

---

## 三、边界声明

QA 全程不改代码/数据/交付/派单/纲领/台账，未 commit/push；本报告仅结论 PASS 供 PM 结案评审对照。本单无交易/未成交记录（如实声明「无」）；`—` 非交易未成交，而是 R-C1/后端未放行所致。

*测试/质量 · 2026-12-11 · DS-QA-271 · DS-DEV-298 R11 独立复核 PASS*
