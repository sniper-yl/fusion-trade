# 派单：DS-DEV-053 · BottomBar 可折叠+拖拽调高 + panorama 空 code 修复（UI 高度观感 P1）

- 线别：系统线 · 角色：开发 · 索引 #541 · 派发回合 PM-946 · pre_dispatch EXIT=0
- 依据：用户实测反馈「上下高度不够、看起来很怪异」（2026-12-03 远程访问直连后）+ PM 代码实测根因 + 服务日志新发现
- **注**：原骨架任务3 预留号 DS-DEV-053 改锁 **DS-DEV-054**（本单占用 053；见立项单 §三 R7 注记）

## §一 事实与根因（PM 实测）

1. **高度问题**：`.layout-shell { height: 100vh }` + TopBar 48px + **BottomBar 固定 280px（`BottomBar.tsx:12` style 写死，不可折叠不可拖拽）** → 主内容区仅剩 视口−328px（768~900px 屏仅 440~572px）——表格撑爆即滚动，观感怪异。业界（Bloomberg/TradingView）底部面板均为**可折叠+可调高**。
2. **panorama 空 code 422**：服务日志实录 3 次 `GET /api/panorama` 无参数 422（server.py:1018 `def panorama(code: str)` 必填；`api.ts:120` 包装函数带参，说明存在调用点传空 code——需定位）。

## §二 任务目标

1. **BottomBar 可折叠**：折叠/展开切换（点击把手或按钮）；**展开态可拖拽调高**（拖拽边界 120px~视口 60%）；高度记忆（localStorage，刷新恢复）。
2. **默认高度**：默认仍 280px，但**用户首次访问不强制遮挡**——折叠状态可配于 `ui-config.ts`（与 dateAnchor 同开关机制，双源同步 `ui-prototype/ui-config.json` 并登记《原型版本记录.md》）。
3. **panorama 空 code 修复**：定位调用点，空 code 时不发请求（跳过/复用当前选中票）或按设计带默认票；**禁改 server 端必填签名**（前端适配）；console 零 422。
4. **回归**：MainView 主区实际可用高度恢复（折叠态 = 视口−48px）；现有 6 视图渲染零回归（截图/断言对照）。

## §三 执行约束

- 仅改前端：`web/src/components/layout/BottomBar.tsx` + `LayoutShell.css` + 调用点文件 + `ui-config.ts`（双源同步）；**禁改 server.py 签名**、禁改业务数据逻辑
- 视觉规格遵守 DS-DEV-039 基线：暗色、零阴影、圆角≤6；token 用 `var()` 不硬编码
- 构建：`cd web && npm run build`（dist 重新产出，交付件记录新 bundle hash）
- 不碰生产库、不碰在办单（#540 DE-259 索引单先于本单执行窗口需避让——本单纯前端无冲突）
- 不 git commit

## §四 取证与交付

- 交付件首行「# 交付：DS-DEV-053」；取证 `data/dsdev053/`：
  - 折叠/展开/拖拽三态截图（或 DOM 断言：`getComputedStyle` 主区高度对照）
  - panorama 空 code 修复前后 console/network 对照（422 消失）
  - build 产物 hash + `wc -c` 非零自查
- 验收 E1~E4 + 反例 C1（BottomBar 又写死 280 无开关→驳回）/ C2（panorama 仍 422→驳回）/ C3（6 视图回归破损→驳回）
- 台账回合 DEV-0xx（落盘前 grep 自证=0；注意水位 DEV-049，从 DEV-050 起）
- 三必答

R11：预取 **PM-947**（代码改动必派；QA 重点抽验拖拽边界+localStorage 记忆+422 清零）。

*PM · 2026-12-03 · PM-946 · DS-DEV-053 · BottomBar 折叠拖拽 + panorama 空参修复 · 待执行*
