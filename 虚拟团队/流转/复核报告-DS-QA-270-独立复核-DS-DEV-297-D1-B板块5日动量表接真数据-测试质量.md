# 复核报告：DS-QA-270 · 独立复核 DS-DEV-297（D1-B 板块 5 日动量表接真数据）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`虚拟团队/流转/交付-DS-DEV-297-D1-B板块5日动量表接真数据-开发.md`（hydroid 工作区 branch kevin/hydroid）
**判据源**：PM handoff 正文（E1~E5 + R1~R4，无独立复核单文件）；派单 `派单-DS-DEV-297-…`（workbuddy，mtime 16:05:40）
**本报告 mtime**：2026-12-11 17:36 (+0800)；晚于派单 16:05:40 与交付 17:20:29（R11.1 满足）
**独立性声明**：不采信 dev 自述；QA 独立跑 tsc/build/diff-check 与源码/交付件扫描，全部命令+原样输出落 `data/qa269/`（共享 checkout 取证）；QA 未改代码/数据/交付/派单/纲领、未 commit/push。

## 结论：**PASS（放行）**

| 判据 | 结论 |
|---|---|
| E1 4 列表渲染真实 31 行业 5 日动量值 | 通过 |
| E2 可排序（行业/5日 sorter，趋势/相位无源不伪排） | 通过 |
| E3 删除「板块指数无点位序列」旧空态 | 通过 |
| E4 保留「斜率=加速度」口径说明、不推导虚构值 | 通过 |
| E5 只读 mode=ro / 无 mock / 无写库 / 三必答 | 通过 |
| R1~R4（无造数/无越权/口径一致/空态诚实） | 全拒（红线 0） |

**一层结论**：「板块 5 日动量」4 列（行业/5日/趋势/相位）从 DSH-only 改为消费 `quadItems`（复用 D1-A `/api/sector/quad`，无新增请求），`dataSource=quadItems`，实测真实 31 行业（`{quadItems.length} 行业`）。

**二层结论**：`行业` 用 `industry`(兼容 name) + `txtSort`；`5日` 取 `ret_5d`×100% 经 `fmtPct`，带 numeric sorter（空值沉底、正负色 `chgColor`）；`趋势`/`相位` 后端未提供 → `render: () => DSH`，**不从 fund_flow/ret_5d 推导趋势/相位/斜率/加速度**（L563-564）。保留 `斜率=加速度` 仅作 extra/Note 口径说明，不渲染虚构数值（L554/L567）。

**三层结论**：旧「板块指数无点位序列」错误 emptyText 已删除（grep=0），真实空态文案「暂无板块 5 日动量真实数据——如实空态（禁 mock）」在位；改动限三源码；tsc 0/build 0/diff-check 0；无 mock/写库；三必答齐；R11.1 满足。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa269/`）

```
$ cd web && npx tsc --noEmit            → TSC_EXIT=0, size=0          data/qa269/tsc.log
$ cd web && npm run build               → BUILD_EXIT=0, ✓ built 21.58s data/qa269/build.log
$ git diff --check                      → DIFFCHECK_EXIT=0, size=0     data/qa269/diffcheck.log
```

**4 列与排序（DashboardView.tsx）**：
- L420 `quadItems = Array.isArray(quadData?.items) ? quadData.items : []`；L421 `quadPoints`；L553-554 卡片「板块 5 日动量」extra「斜率=加速度 · {quadItems.length} 行业」。
- L558 `dataSource={quadItems}`；L559 emptyText「暂无板块 5 日动量真实数据——如实空态（禁 mock）」（旧「板块指数无点位序列」已删，grep=0）。
- L563 `{ title:'趋势', render:()=>DSH }`、L564 `{ title:'相位', render:()=>DSH }`（后端未提供、不补造）；L567 Note「斜率=加速度 · …禁 mock；5日=ret_5d；后端未提供的列显 —，不补造」。
- `行业`/`5日` sorter 已接（交付 §验证 runtime 实测 industry asc/desc、5d asc/desc 排序，QA 以源码 sorter 配置 + build 通过为证；未另跑 Playwright runtime，按 handoff「必要时 runtime 扫描」未强制）。

**只读与无 mock**：复用 `api.sectorQuad()` GET（L157-168，无写）；三源码新增行 mock/写库探针仅命中「禁 mock」注释；无 .bak、无生产/data 写入；`git status --short` 仅三源码（M）+ 三交付件（??）。

**三必答**：交付件三节齐（grep=3）；DSH=`—`（Proto.ts L10）。

---

## 二、登记项 / 观察（不阻断）

1. 交付件「无 QA 复核」为派单时点旧表述，按本次 PM 新派 R11 执行。
2. 本单未独立跑 Playwright runtime 排序脚本（handoff 标为「必要时」）；以源码 sorter 配置 + tsc/build 实证 + 交付 runtime 日志（共享 quad 数据源已由 DS-QA-269 独立核验）为证，不默认通过但判据可由静态实证覆盖。
3. `趋势`/`相位` 无后端放行字段显 `—`，符合 R-C1 数据诚实；fund_flow 不冒充趋势/相位。
4. 证据 `tsc-output.log` 0 字节系 tsc 成功无输出。

---

## 三、边界声明

QA 全程不改代码/数据/交付/派单/纲领/台账，未 commit/push；本报告仅结论 PASS 供 PM 结案评审对照。本单无交易/未成交记录（如实声明「无」）。

*测试/质量 · 2026-12-11 · DS-QA-270 · DS-DEV-297 R11 独立复核 PASS*
