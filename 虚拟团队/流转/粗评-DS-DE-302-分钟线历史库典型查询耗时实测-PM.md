# 粗评：DS-DE-302 · 分钟线历史库典型查询耗时实测（只读基线）（PM 亲跑）

- 单号：DS-DE-302｜索引 #796｜派单回合 PM-1833｜粗评回合 PM-1837（2027-01-02）｜承接角色：数据工程｜粗评人：PM
- 交付：outbox `DS-DE-302.1`（attempt 1，de 主进程代 seal，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论「只读基线已取得：4 条查询跑通无卡死，最长 Q2 2266 ms，DB 前后 size/mtime 一致」经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 交付 10,751 B / `a338a5c3b62e3626bce9d08fab380ba3`；patch 11,247 B / `fb472d3d1070920ee52e554e0f2190f1`；流转根交付同 MD5 | ✅ |
| evidence_gen --check | rc=0（生成器产物，标记/指纹/摘要一致） | ✅ |
| evidence_precheck | 放行：Evidence Matrix 逐项产物/size/MD5/rc 机检通过 | ✅ |
| 交付件首行 | `# 交付：DS-DE-302 · 分钟线历史库典型查询耗时实测（只读基线） · 数据工程` | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 E1–E7 + `解释器` 行（3.14.10）；产物在 `_evidence/DS-DE-302/probe/` E1–E7.log | ✅ |
| patch 基线 | 干净 HEAD 导出 + `patch -p1` 通过，唯一声明文件 = `虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md`（10,752 B / `b716ed12c47197349e6d9e7749120380`） | ✅ |

## 二、PM 亲跑（粗评）

| 项 | PM 实测 | 与交付一致 |
|---|---|---|
| DB 只读事实 | `stat data/store_str_minute_history.db` = 104,071,122,944 B（96.92 GiB）/ mtime 1798708015，与 E1/E7 一致 | ✅ |
| Q1a 单股 5 日 1m | 3.1 ms / 5 行（交付 1.9 ms / 5 行） | ✅ 同量级 |
| Q1b 单股 3 月 1m | 31.2 ms / 1 行（交付 24.3 ms） | ✅ 同量级 |
| Q2 全市场单日聚合 | 3133.7 ms / 5,590 code（交付 2266.0 ms / 5,590） | ✅ 同量级（IO 波动） |
| Q3 sync_state | 0.6 ms / 2 行（交付 0.4 ms） | ✅ |
| 索引/EXPLAIN | E2 记录 `sqlite_autoindex_min_bar_1` (code,freq,trade_date,bar_time) + `idx_min_bar_trade_date`；Q1a 走索引、Q2 走索引+TEMP B-TREE | ✅ 与交付一致 |
| 只读保证 | 连接 `mode=ro` + `PRAGMA query_only=1`；PM 亲跑同样只读，DB size/mtime 未变 | ✅ |

## 三、形式代改登记

- **流转根缺 patch 与实测报告**（sealed outbox patch 声明 `虚拟团队/流转/实测报告-DS-DE-302-…md`，但流转根未落该文件、也无流转 patch）→ PM 处置：
  1. 以干净 HEAD 应用 outbox patch 生成 `虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md`（10,752 B / `b716ed12c47197349e6d9e7749120380`）；
  2. 复制 outbox patch 至 `虚拟团队/流转/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch`（11,247 B / `fb472d3d1070920ee52e554e0f2190f1`）；
  3. 在流转 `交付-DS-DE-302-分钟线历史库典型查询耗时实测-数据工程.md`（10,905 B / `8cea4226c75bc6372723feea27a5544f`）单号行后插入 `> **patch**：\`虚拟团队/流转/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch\`（11,247 B / MD5 fb472d3d1070920ee52e554e0f2190f1）`。
  - outbox 原件字节未动（交付 10,751 B / patch 11,247 B 与 manifest 一致）。

## 四、Caveat（均非阻断）

1. **库大小口径差异**：实测 96.92 GiB 与 AGENTS 记「迁移基线 81.4 GiB」不同（库已增长）；交付已标为不确定项，不影响查询耗时结论。
2. **Q2 耗时随 IO 波动**：交付 2266.0 ms、PM 复跑 3133.7 ms，同量级（秒级），远低于 10–15 s 预算。
3. **5m 全市场单日聚合未实测**（交付已声明用 1m 代表最细粒度）。
4. **基线 tree=dirty**（674 项并行会话改动），本单零 tracked 写入。
5. 拆库判据量化仅给「库 > 200 GiB 或明显变慢」方向性阈值，属建议非结论。

## 五、受理链与下一步

- ①受理：`sign accept` PM-1837（结论行 L11 识别通过）。
- ②粗评：本文件 PASS 阻塞 0 → `sign review`。
- ③R11：派 DS-QA-395（#800）独立复核（只读验收；C1–C8 + R1–R3）。
- ④结案：待 QA 报告到账后按五步签 close。
