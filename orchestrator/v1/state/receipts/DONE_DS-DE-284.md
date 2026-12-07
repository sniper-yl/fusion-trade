---
task_id: DS-DE-284
role: qa
completed_at: 2026-12-06T13:00:00Z
---

# DONE：DS-DE-284（test，测试质量独立复核 PASS_WITH_CAVEAT）

- 复核件：`虚拟团队/流转/复核报告-DS-QA-228-独立复核-DS-DE-284-adj_factor缺口回补-测试质量.md`（2026-12-06 20:55 落盘，台账回合 QA-228）
- 复核依据：交付 `交付-DS-DE-284-adj_factor缺口回补-数据工程.md`（DE-294）+ 粗评（PM-1086）+ 派单（PM-1082）
- 运行实证（本回执时点复核）：NULL 706,852→**1,573**（3 退市码 R1 禁造数如实）；回补 705,279 行 routeA/k×routeA 同口径（对照码 maxrel=4.48e-11，无第三套口径）；R3 既有 13,594,125 行零改动（2,000 抽样 mismatch=0）；503 修复 load_hfq 活跃股全 OK（sz.000001 派单点名例 4039 行）+ panorama HTTP 200；md5 链 1d06c536→e8b93067；快照 quick_check=ok
- 核心 caveat：14 码既有 610 行口径污染（DS-DE-199 残留）守 R3 未改写（改写需豁免裁定）——与交付 §六.1/粗评裁定一致，建议 PM 另单处置
- 余项口径：3 退市码 phantom 行预存异常建议 PM 登记；派单 §一 通道误引（270=资金流非 adj_factor）建议 PM 修订措辞；k_scale 2 码同口径异锚点如实披露
- 本回执由测试/质量会话按 R11_DS-DE-284.md 指引落盘，结论 PASS_WITH_CAVEAT（红线 0 · 约束 0 · CAVEAT 1）
