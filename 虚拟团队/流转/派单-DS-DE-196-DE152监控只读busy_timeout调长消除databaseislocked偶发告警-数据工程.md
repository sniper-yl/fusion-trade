# 派单 · DS-DE-196 · DE-152 监控只读 busy_timeout 调长（消除 `database is locked` 偶发告警）· 数据工程

**派单方**：项目经理（PM）
**承接**：数据工程（真独立会话）
**任务性质**：新派数据工程单（监控可观测性微调·非指标/非前视/非写生产库）
**优先级**：低（偶发噪音消除，非阻断性缺陷）
**派单依据**：DS-DE-161 交付件 §三/§六 移交建议（台账 PM-549 已录）——`database is locked` 偶发告警源于 DE-152 `data_freshness_check` 只读连接 `busy_timeout=10s` 在 RealtimePoll 写库高峰偏短。
**台账取号**：**DE-196**（DE 段当前最大 194＝DS-DE-161，落盘前 `grep -c '回合 DE-196'`=0 自检未撞号、只增不复用）
**索引**：新增一行（PM 本回合登记，承接会话勿改主表）

---

## 一、背景（PM 已取证，承接会话复核后执行）

DS-DE-161 落地 RealtimePoll「每 5 分钟失败自动恢复」后，盘中 RealtimePoll 持续写实时库（`data/store_sys_realtime.db`）。DE-152 监控 `monitor_tasks.py --once` 跑 `data_freshness_check` 时以只读连接查该库，**偶发撞上写库锁**，10s `busy_timeout` 内未等到锁释放即报 `database is locked`，致 `monitor_tasks.py` 整体 `exit=1`（任一 check passed=False 即 exit 1）。DE-161 实测：**重跑即消失＝偶发**，非持续性故障，但属监控噪音、会污染「exit code」这一自动化判据。

**PM 取证（承接会话请独立复核后再动手）**：
- 超时唯一来源＝`scripts/monitor_tasks.py` **L55** `_sqlite_readonly(db_path: Path, query_timeout_s: int = 10)`，函数体 `sqlite3.connect(uri, uri=True, timeout=query_timeout_s)`（`timeout` 即 SQLite `busy_timeout`，防写方短暂锁）。
- **4 个调用点 L363 / L433 / L562 / L615 全部使用默认值 10s、无一传入自定义 timeout**。
- **10s 目前是硬编码默认值、未接入 `config/monitor_tasks.yaml`**（YAML L137 仅有注释提及 busy_timeout，无实际 timeout 配置键）。

---

## 二、任务项

### R-1 只读 busy_timeout 调长（核心）

- 将 `_sqlite_readonly` 的只读查询 `busy_timeout` 由 **10s 调长至 30s**（30s 足够跨过 RealtimePoll 单次写事务；如你有实测依据可提更优值，须在交付件说明理由）。
- **推荐做法（二选一，倾向 ①）**：
  - ① **改默认值**：`def _sqlite_readonly(db_path: Path, query_timeout_s: int = 30)`——最小改动、4 调用点自动受益、行为向后兼容。
  - ② **暴露为 YAML 可配**：在 `config/monitor_tasks.yaml` 增 `sqlite_read_timeout_s`（或类似）键，`monitor_tasks.py` 读入后传给 `_sqlite_readonly`；默认值仍 30s。改动稍大但后续免改码。
- **保持 `mode=ro` 硬边界不变**（DS-DE-154 R-3 红线：只读连库 `file:...?mode=ro`），只调 `busy_timeout`、不改成读写连接。

### R-2 验证

- 复跑 `python scripts/monitor_tasks.py --once`（或项目惯用调用方式）数次，确认：
  - `database is locked` 告警**不再出现**（或显著减少）；
  - `data_freshness_check` 其余检查项**无回归**（stock_daily / stock_l4 / stock_disclosure 新鲜度判定不变）；
  - 记录每次 exit code（注意：exit 仍可能因**无关项**如 `stock_l4` 滞后而为 1——该项属 SL-DE-094 资金流线、与本单无关，须在交付件区分说明，勿误认作本单回归）。
- 若能构造/观察到 RealtimePoll 写库窗口更好；不能则如实说明验证局限（偶发问题本就难稳定复现）。

### R-3 取证

- 改前/改后 `monitor_tasks.py --once` 输出留存（`data/dsde195/`），含 exit code、`database is locked` 是否出现、`data_freshness` 各表判定。
- diff 留痕：改动仅限 `_sqlite_readonly`（及若选②的 YAML+读取处），**不得触碰其他监控逻辑**。

---

## 三、硬边界（红线）

| 边界 | 要求 |
|---|---|
| 不改监控判定逻辑 | ✅ 只调只读连接 `busy_timeout`、不改任何 check 的阈值/判定/告警去重逻辑 |
| 保持 mode=ro 硬边界 | ✅ 不得把只读连接改成读写、不得去掉 `query_only` |
| 不改 DE-155 日线任务 / 其他采集 | ✅ 仅 `monitor_tasks.py`（＋若选②的 YAML） |
| 不写生产库 / 不造数 | ✅ 监控本就只读；不写任何业务库 |
| 不判 gate/admission/OOS | ✅ |
| 不装包 / 不常驻 / 不起子代理 | ✅ |

---

## 四、验收标准

1. `_sqlite_readonly` 只读 `busy_timeout` 已调长（默认 30s，或 YAML 可配且默认 30s），`mode=ro` 不变。
2. 复跑 `monitor_tasks.py --once` 证据留存，`database is locked` 消除/显著减少，`data_freshness` 其余项无回归。
3. 交付件如实区分「本单相关的 locked 消除」与「无关项（如 stock_l4 滞后）仍可能致 exit=1」。
4. 取证 `data/dsde195/` 可复跑、diff 仅限授权范围。

**交付后**：PM 粗评。本单为运维可观测性微调、不碰指标/前视/不写生产库，**是否走 R11 由 PM 按轻量原则定**（倾向轻量复核或 PM 粗评即闭环）。

---

## 五、移交来源

- DS-DE-161 交付件 §六「建议另立单」：`database is locked` 偶发——DE-152 `data_freshness_check` 只读连接 timeout 10s 在写库高峰偏短，建议加严（DE-161 边界不改监控，故另立本单）。
- 台账 PM-549 已录此移交项。

---

*派单 · PM · 2026-11-25 · DS-DE-196 · DE-152 监控只读 busy_timeout 调长 · 提示词见 PM 会话正文（不落盘）*