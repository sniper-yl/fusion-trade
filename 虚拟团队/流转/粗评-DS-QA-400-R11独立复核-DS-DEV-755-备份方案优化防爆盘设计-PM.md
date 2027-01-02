# 粗评：DS-QA-400 · R11 独立复核 DS-DEV-755（备份方案优化防爆盘·设计单）（PM 亲跑）

- 单号：DS-QA-400｜索引 #808｜派单回合 PM-1850｜粗评回合 PM-1851（2027-01-02）｜承接角色：测试质量｜粗评人：PM
- 交付：outbox `DS-QA-400.1`（attempt 1，manifest 1/1）；复核报告 9,368 B / `a6c572b419d3a44db374114c6fadc69f`（流转根副本同 MD5）
- 结论：**PASS（阻塞 0，无新增 caveat）**；复核结论 `结论：PASS——C1–C7 阻塞判据全 PASS、R1–R3 无违反…无新增缺陷。` 经 PM 独立复核成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 复核报告 9,368 B / `a6c572b4…`，size/mtime/MD5 与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| 报告结论行 | 行首 `结论：PASS——…` | ✅ |
| 三必答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | `evidence_gen --check` rc=0（生成器产物）；`evidence_precheck` 放行；E1–E6 + 解释器行；7 件产物 size/MD5 与矩阵逐件一致（PM 复算全 True） | ✅ |
| 独立证据 | `虚拟团队/流转/_evidence/DS-QA-400-R11/` 在位（E1–E6 + 解释器行 + 脚本） | ✅ |

## 二、PM 亲跑/核对

| # | 项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹 | 交付 11,097 B/`3d735aad…`、patch 27,293 B/`3768d2e0…`、方案 26,248 B/`723d0648…`、粗评 4,678 B/`90b65aa0…` 与 G-4 表一致 | ✅ |
| 2 | 结论与判据 | C1–C7 全 PASS：E1 指纹 7 件一致、E2 patch `apply --check` rc=0、E3 基线独立复跑同口径（df 67.90% vs 方案 67.89% 属盘面自然波动）、E4 A2.1–A2.6 / A3.1–A3.5 / R3 覆盖要素全在场、E5 零执行零触碰（`guard_alerts.log` 6,556 B / `d83f1a04…` / mtime 1798820071 与 PM 粗评时点一致）、E6 格式与矩阵规范 | ✅ |
| 3 | R1–R3 反例 | 全部重跑产物仅写 `_evidence/DS-QA-400-R11/`；outbox/`_evidence/DS-DEV-755/`/粗评件字节未动；disk_watch 隔离 `/tmp` 并清理；未改 scripts/crontab；未 add/commit | ✅ |
| 4 | 生产零触碰 | `data/guard_alerts.log` MD5 `d83f1a04…` / size 6556 / mtime 1798820071 不变；`data/disk_watch_alert.json` 由 5 分钟 cron 刷新属正常 | ✅ |
| 5 | 发现 | 无阻塞缺陷、无新增 caveat；1 条实施期注意（`--warn-gb` 150G≈80.91% 与严格 80%=157.18 GiB 差约 0.91%，方案已定 `--pause-pct=80` 为主判据、150G 仅兼容下限）与粗评 caveat ⑤ 同口径 | ✅ |

## 三、caveat（非阻塞）

- 无新增；沿粗评 §三 6 条（工作区 backup_guard.py 他单 hunk、双删入口归实施单 4、52.4G 仅候选须用户确认、milestone 处置权在 PM、80% 与 150G 口径取舍、证据留档）。
- 实施期注意（QA 发现 1 条，记入报告 §三）：实施单 2 落地 80% 停机须以 `--pause-pct=80` 为主判据、150G 仅作兼容下限，不引入第三套判据。

## 四、形式代改登记（受理人补齐）

- 无（交付件齐全、流转根复核报告副本齐、行首结论行齐、三必答齐、manifest 与 outbox 一致）。

## 五、下一步

- DS-QA-400 结案；被复核单 DS-DEV-755 五步齐随案结案（索引 #807/#808 → 结案，advance 同步卡态）。
- DS-DEV-755 结案后：`DS-NEXT-BACKUP-OPT` 已 dispatched 闭环；依据方案 §四 拆分实施单另派（待用户确认 52.4G 未分类处置后启「条件触发单」；实施单 1–4 可另行请批）。
