# 派单：DS-DEV-296 · D1-A 行业轮动象限接真数据

> **单号**：DS-DEV-296｜**索引**：#620｜**立单回合**：PM-1301｜**结案预取**：PM-1302
> **派发角色**：PM｜**承接角色**：开发
> **任务性质**：前端数据接线（代码改动）｜**优先级**：P0｜**立单时间**：2026-12-11
> **上游来源**：`方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md` §8.9 D1-A；`派单依据-D1-ABC批次-2026-12-11.md` §1/§2.1

## §零 前置状态核实
- 索引实行：#618 DS-DEV-295 已结案（PM-1300）；#619 DS-PM-001 已结案。
- 顾问方案：A 类改造——数据/接口已在库或后端，前端未接线，UI 显示 DSH 占位。本批为纯数据接线，不新增采集、不写库、不改业务逻辑。
- 后端已有 `/api/sector/quad`（server.py L2065-2066，mode=ro），无需改后端。

## §一 任务目标
`web/src/components/DashboardView.tsx` 的「行业轮动象限」卡片（quad 图），从 `buildOption={() => null}` 硬编码空态，改为接 `/api/sector/quad` 真数据渲染散点（31 个行业，横=5日涨幅、纵=资金流）；点击点位可看明细；删除"库内无"错误空态文案。

## §二 范围（白名单）
1. 前端 `DashboardView.tsx`：quad 卡片 buildOption 从 null 改为接 `/api/sector/quad` 真数据渲染散点；删除"库内无"错误 emptyText。
2. `web/src/api.ts`：若 `/api/sector/quad` 调用封装不存在则新增（或走既有 fetch 模式）——dev agent 复核。
3. 红线：数据只读（后端已保证 mode=ro）；禁 mock；不改后端；不写库；不改业务逻辑。
4. LazyChart 组件契约：`buildOption: () => Record<string, unknown> | null`（L23），改动时注意类型兼容。

## §三 验收门槛
- [ ] E1 quad 图渲染出 31 个行业的散点（横=5日涨幅、纵=资金流）。
- [ ] E2 点击点位可看明细。
- [ ] E3 "库内无"错误空态文案已删除。
- [ ] E4 数据只读（mode=ro），无 mock，无写库，无业务逻辑改动。
- [ ] E5 086R 视觉回归不退化（如适用）。
- [ ] R1~R4 反例门槛（参 DS-DEV-295 §三-B 格式）。

## §四 R11 适用性
R11 适用（代码改动，05 §四）。预取 DS-QA-269（dev agent 落盘后 PM 派 R11）。

## §五 排除
不改 `.bak*`、data/既有/生产、凭证、策略线、web/tmp/D:/、无关工作区；不 sweep pre-existing changes；仅限本单范围文件。
