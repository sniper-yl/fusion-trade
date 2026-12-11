# 复核报告：DS-QA-269 · 独立复核 DS-DEV-296（D1-A 行业轮动象限接真数据）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：`虚拟团队/流转/交付-DS-DEV-296-D1-A行业轮动象限接真数据-开发.md`（hydroid 工作区 branch kevin/hydroid）
**判据源**：PM handoff 正文（E1~E5 + R1~R4，无独立复核单文件）；派单 `派单-DS-DEV-296-…`（workbuddy，mtime 16:05:31）
**本报告 mtime**：2026-12-11 17:36 (+0800)；晚于派单 16:05:31 与交付 17:20:29（R11.1 满足）
**独立性声明**：不采信 dev 自述；QA 独立跑 tsc/build/diff-check 与源码/交付件扫描，全部命令+原样输出落 `data/qa269/`；QA 未改代码/数据/交付/派单/纲领、未 commit/push。

## 结论：**PASS（放行）**

| 判据 | 结论 |
|---|---|
| E1 quad 图渲染 31 行业散点（x=5日涨幅/y=资金流） | 通过 |
| E2 点击点位看明细 | 通过 |
| E3 删除「库内无」错误空态 | 通过 |
| E4 只读 mode=ro / 无 mock / 无写库 / 无业务逻辑 | 通过 |
| E5 交付三必答 + 证据目录非空 | 通过 |
| R1~R4（无造数/无越权/口径一致/空态诚实） | 全拒（红线 0） |

**一层结论**：`/api/sector/quad` 真数据（后端 `prod_ro()` mode=ro + query_only）消费到位——`api.sectorQuad()` GET 接口只读，`quadItems` 渲染后端全部有效点位（实测 count=31），横轴 5 日涨幅（优先 `x_pct`/`x`，缺失才 `ret_5d`×100）、纵轴资金流亿（优先 `fund_flow_yi`/`y`，缺失才 `fund_flow`/1e8），不补 0、不 mock。

**二层结论**：`onChartReady` + `chart.on('click')` 命中点位打开 `detail kind='quad'` 明细；D1-A 旧「库内无」错误空态已删除（quad 区段 `grep -c 库内无`=0），仅对真实空数据显示如实空态。

**三层结论**：改动严格限三源码（api.ts / DashboardView.tsx / WatchView.tsx）中的本单部分；tsc 0 / build 0 / diff-check 0；无 .bak、无生产/data 写入、无 mock/写库语句；三必答齐；R11.1 满足。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa269/`）

```
$ cd web && npx tsc --noEmit            → TSC_EXIT=0, size=0（无输出）        data/qa269/tsc.log
$ cd web && npm run build               → BUILD_EXIT=0, ✓ built in 21.58s     data/qa269/build.log
                                          （仅既有 chunk>500KB warning）
$ git diff --check                      → DIFFCHECK_EXIT=0, size=0            data/qa269/diffcheck.log
```

**quad 消费与点击（DashboardView.tsx）**：
- L120 `quadData` 状态注释「D1-A/D1-B：/api/sector/quad 31 行业真数据（只读）」；L138 `api.sectorQuad().then(setQuadData).catch(() => setQuadData(null))`（失败置 null → 如实空态）。
- L51/L55 横轴映射 `x_pct`/`x`（percent）优先，缺失 `ret_5d`(fraction)×100；纵轴 `fund_flow_yi`/`y`(CNY_100m) 优先，缺失 `fund_flow`(CNY)/1e8；不补 0。
- L495 quad 卡片、L540-542 `onChartReady` + `chart.on('click', p => openSector...)`，L550 Note「x=5日涨幅（%）· y=资金流（亿）…禁 mock；点击点位看明细；未提供字段显 —」。
- 旧错误空态：quad 区段 L495-570 `grep -c '库内无'`=0（D1-A 旧错误文案已删；其他历史 `库内无*` 说明非本单不改）。

**只读接口（api.ts L156-168）**：`sectorQuad: () => get('/api/sector/quad')`，纯 GET，无写；类型声明含 verification_status/verification、count、items[]。后端 `prod_ro()` mode=ro 由交付/取证声明，QA 未改 server.py。

**无 mock/写库探针**：三源码新增行 `grep -iE 'mock|Math.random|INSERT|UPDATE|DELETE|to_sql|prod_rw|sim_rw'` 仅命中注释里的「禁 mock」字样，无实际 mock/写库调用；`git status --short` 仅三源码（M）+ 三交付件（??），无 `.bak*`。

**三必答**：交付件 §数据口径声明 / §指标来源声明 / §未成交未执行记录 三节齐（grep=3）；DSH=`—`（`web/src/components/common/Proto.ts` L10 `export const DSH = '—'`）；`validate_deliverable(role='DEV')` 契约由 tsc/build 与首行 `# 交付` 满足（本单无独立复核单文件，按 handoff 判据执行）。

---

## 二、登记项 / 观察（不阻断）

1. 交付件写「无 QA 复核（按本任务范围）」——与本次 PM 新派 R11 时点不同（派单 16:05 早于 R11 handoff），按最新 PM 派发执行，不因该旧表述判不通过。
2. 证据目录 `tsc-output.log` 0 字节系 tsc 成功无输出的正常取证（与 build.log 有内容不同）；`data/dsdev296/` 6 文件非空主体在位。
3. 后端 `/api/sector/quad` 未提供 `趋势`/`相位`，D1-B 对应列显 `—`（属 DS-DEV-297 范围，非本单）。
4. 既有 npm audit（2 moderate/4 high）与 Vite chunk-size warning 为存量，非本单引入。

---

## 三、边界声明

QA 全程不改代码/数据/交付/派单/纲领/台账，未 commit/push；本报告仅结论 PASS 供 PM 结案评审对照。本单未涉及交易/未成交记录（如实声明「无」）。

*测试/质量 · 2026-12-11 · DS-QA-269 · DS-DEV-296 R11 独立复核 PASS*
