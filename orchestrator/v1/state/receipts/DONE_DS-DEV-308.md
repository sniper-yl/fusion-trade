---
task_id: DS-DEV-308
stage: dev
role: dev
---

# 完成回执：DS-DEV-308（dev 阶段，角色 dev）· 因子表现表返工

- 交付件：`虚拟团队/流转/交付-DS-DEV-308-因子表现表返工-开发.md`（首行合规；数据口径声明 / 指标来源声明 / 未成交 三必答在位；影响面回执 + 逐列口径 + 四件取证）
- 台账：回合 DEV-077
- 前置状态如实登记：任务卡 `state=dev`、`pending_at[dev]` 已由 advance 登记、索引 #632=执行中；三源一致；前次 DONE 被拒原因「无 PENDING 投递登记、mtime 时序不可证」已在本次 PENDING 补投后消除（旧件仍在 `tasks/rejected/`）。
- 改动文件（未提交）：`web/src/api.ts`（+28 行 `factorsPerformance()` 方法及类型）；`web/src/components/WatchView.tsx`（因子表现卡 + 抽屉 + 取数路径；移除 panorama 取数）；`web/server.py` 的 73 行变更属 DS-DEV-308 新端点，非本单
- 实测（`data/dsdev308/assert_308.txt` 原样）：E1 新端点 `/api/factors/performance` 26因子 26/26 一致；E2 因子表现卡 26因子全新上下文 26/26 一致、表头 8 列 `因子 / 类别 / IC均值 / ICIR / IC>0 占比 / 覆盖率 / 延迟 / 数据源`；E3 IC均值/ICIR/IC>0 占比 仅显示真实值 / `—`；E4 覆盖率/延迟/数据源 仅显示 `—`；E5 verification_status「未验证 · 仅供研究参考」+ CAVEAT 4 条命中；E6 页面级 R-C1 残留 0 命中；E7 curve/mheat canvas 1/1、8统计卡 1/1、console 0
- 取证：`data/dsdev308/` 7 件（assert_308.txt、build.log、cmp_page.png、page_rows.json、diff_stat.txt、scope_308.txt、three_way.txt）
- CAVEAT 4 条：
  1. 类别列无源（库表无 `category` / `factor_category` 列，端点未返回）→ 恒「—」
  2. 覆盖率/延迟/数据源 无源 → 恒「—」；不得用无关字段顶替
  3. IC均值/ICIR/IC>0 占比 仅按裁决显示真实值，不得读取或展示研究结论数值（`value` / `ic` / `icir` / `ic_mean` / `icir_mean` / `ic_win_rate` / `ic_pos_rate` 等）
  4. 页面级 R-C1 残留（`WatchView.tsx`/`DashboardView.tsx` 与页面均 0 命中）已由 DS-DEV-304 返工消解
- 未 commit / push；无 production / data 写入，无 mock；无 QA 复核
