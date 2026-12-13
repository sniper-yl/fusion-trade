---
task_id: DS-DEV-308
stage: dev
role: dev
---

# 完成回执：DS-DEV-308（dev 阶段，角色 dev）· 因子表现表返工

- 交付件：`虚拟团队/流转/交付-DS-DEV-308-因子表现表返工-开发.md`（首行合规，影响面回执 + 逐列口径 + 三必答齐全）
- 台账：回合 DEV-077
- 改动文件（未提交）：`web/server.py`（纯新增 67 行 `/api/factors/performance`，只读 prod_ro，既有端点删除行=0）、`web/src/api.ts`（+28 `factorsPerformance()`）、`web/src/components/WatchView.tsx`（因子表现卡 + factor 抽屉 + 取数路径；移除 panorama 取数）
- 实测：E2 全新上下文（selectedCode 空）26 行=count、extra「最新记录 · 记录于 2026-11-27T09:52:07 · 未验证 · 仅供研究参考」；E3 页面/端点/独立 SQL 三方逐因子 26/26 一致；E4 8 列表头不变、「滚动 60 日」卡内 0 命中、研究视图 Note + caliber_note + verification_status 在位；E5 抽屉全字段对拍（含 1,170B monotonicity 原始 JSON）；E6 DB MD5 前后一致；E7 同页 7 卡在位、/api/panorama 仍 200、console 0、build EXIT=0
- 反例：R1 只取截面口径 / R2 显示原值不平均不改列名 / R3 只读 MD5 一致 / R4 失实文案清零 / R5 未越界放开 / R6 未动因子相关性卡
- 数据口径：逐列见交付件 §三（类别/覆盖率/延迟 无源恒「—」；IC均值=最新一条截面原值非滚动均值，Note 写明）；未动清洗/填充/重算、未写库、缺失「—」未填 0
- 指标来源：`factor_validation_results` 单端点，未接 indicators/、未引入第三套复权口径
- 遗留：CAVEAT 6 条——①类别无源；②覆盖率/延迟无源；③「IC均值」列名保留但值为最新一条原值；④页面级 grep「R-C1/不上前台」仍命中 3 处全在 304 的因子相关性卡（禁碰区块，按禁碰优先）；⑤新端点需重启 8788 加载（已按原命令重启，health 200）；⑥3 行 b3_pointintime 部分字段 NULL 显「—」
- 边界：未 commit/push，未 `git add .`；未改既有端点；未写复核报告；未动 304 区块
- 结论：交付完成，待 PM 受理 + 亲跑三方比对 → R11 DS-QA-283 → 结案评审（结案预取 PM-1344）
