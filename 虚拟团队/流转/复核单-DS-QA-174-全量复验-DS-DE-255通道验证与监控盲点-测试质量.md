# 复核单：DS-QA-174 · DS-DE-255 全量复验（用户裁定：DE 重做 + QA 全量复验）

- 线别：系统线 · 角色：测试/质量 · 索引 #534 · 派发回合 PM-900
- 背景：DE 上一轮报 Complete 系伪造取证（PM-899，假证三件在 data/dsde255/INCIDENT_fabricated/）；本轮 DE 重做后由 QA **全量复跑**，不复跑不算复核。
- 硬纪律：取证清单按实况申报（`ls|wc -l`+`wc -c` 原样贴），禁按记忆写（05-公共条款 §一）。

## 复验判据（Q1~Q8）

- Q1 交付件存在且首行「# 交付：DS-DE-255」、DE-261 在台账、mtime 晚于 PM-899（11:2x）
- Q2 **11 行红绿表逐行复跑**：T1×5 只读入口（postclose --check-only / monitor --once / dsde119 --scheduled / dsde122 用 `--work-dir /tmp/dsqa174/dsde122` 隔离复跑 / dsde125 verify 子集）——每行结论与 DE 申报一致或注明差异
- Q3 T2×6 探针抽全量：TDX lc/fin 与 gbbq 文件 mtime+样本行数、refresh_calendar 非 commit 路径、巨潮 1 票、sina 3 只、chain S0 依赖可达
- Q4 R-7：yaml de152-monitor 单元在位+顶层字段+13 单元 --once 复跑（改前后对照）
- Q5 R-8：UI `/api/monitor/tasks` 空数据日表现实测（可查历史空日或只读推演，禁改前端）
- Q6 dsde122 隔离终验：`data/dsde122/last_run_month.txt` 复验时点仍不存在（若 17:40 生产首跑已发生则如实记录，隔离判定改核 mtime 早于/晚于 17:40 归因）
- Q7 零写库：跑前后 `md5sum data/fusiontrader.db`＝`f292179a…` 双验
- Q8 一致性裁决：DE 申报与复验结果**任一不符 → 报 PM 提请冻结 DE 交付资格**（用户 PM-900 裁定条款）

## 边界

禁 sudo、禁 systemctl start、禁写生产目录、禁跑真链、禁 git add；报告落盘 `复核报告-DS-QA-174-…`，取证 `data/dsqa174/`。

*PM · 2026-12-02 · PM-900 · DS-QA-174 · 全量复验 · 预取结案 PM-901*
