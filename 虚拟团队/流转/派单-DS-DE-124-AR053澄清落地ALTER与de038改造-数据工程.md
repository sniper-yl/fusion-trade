# 派单 · DS-DE-124 · DS-AR-053 澄清落地：因子表 ALTER + de038 双条件过滤改造（数据工程 · 系统线）

> **单号**：DS-DE-124（PM 统一分配；落盘前全库 grep=0 自证；DE 段前最大 DS-DE-123）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：数据工程（真独立会话，非 PM/架构/测试自兼、非子代理、非代笔）
> **任务性质**：实施（新派单）——承接架构澄清 `裁定-DS-AR-053`（台账 AR-054）§三「ALTER 施工 / de038 改造 → PM 派数据工程」的落地
> **派发时点**：2026-11-21 22:1x
> **前置核查**：`pre_dispatch_check.sh DS-DE-124` EXIT=0（编号 grep=0、索引未占用）
> **架构澄清结论**：Q1 选(乙)版本共存（放弃 B1 CHECK、保留 B3 caliber_version）；Q2 承认 A2 绝对差 0.02 构成 R5 放宽、撤回，macd 统一用相对差 0.001（不放宽）

---

## 〇、一句话说清要干什么

架构已把先前卡住的两处矛盾裁清：**表结构按「版本共存」加 `caliber_version`、不加 B1 的 raw CHECK；阈值撤回绝对差 0.02、全因子统一相对差 0.001**。本单把这两条落地到 `post_close_daily_factors` 表与 `de038_parity_check.py`，并同步改写入管道的列名——**只做结构与判定口径落地，不跑 de038 真实补跑、不写生产业务库、不判 gate**。

---

## 一、任务块 A（必做·表结构 ALTER）：post_close_daily_factors 加版本列 + 两列改名

**改哪个库**：`data/store_sys_realtime.db` 的 `post_close_daily_factors` 表（**实时库，非生产库**）。
**现状实测（PM 已核）**：表存在、2728 行；现有 9 列 `code / trade_date / factor_json / price_caliber / source_tag / hist_rows / as_of / ingested_at / note`；无 `caliber_version`；SQLite 3.50.4（支持 RENAME COLUMN ≥3.25）。

**按架构 Q1-2 DDL 全文执行**（原文照抄，不增不减）：
```sql
ALTER TABLE post_close_daily_factors ADD COLUMN caliber_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE post_close_daily_factors RENAME COLUMN source_tag TO factor_source;
ALTER TABLE post_close_daily_factors RENAME COLUMN note TO audit_note;
CREATE UNIQUE INDEX IF NOT EXISTS ux_post_close_daily_factors_pk
    ON post_close_daily_factors (code, trade_date, caliber_version);
```
**不执行** B1 的 `ck_price_caliber_raw` CHECK（SQLite ALTER 不支持 CHECK，且架构裁定放弃 B1）；本轮**不做** schema rebuild 加 CHECK（架构 §三：未来 hfq 回填前暂缓）。

**必须的连带改造（PM 实质把关补入 · 架构 §三未点破，但不做则写入直接报错）**：
- `scripts/dsde115_post_close_factors.py` L142~161 的 INSERT / UPSERT 语句用旧列名 `source_tag`、`note`，须同步改为 `factor_source`、`audit_note`，VALUES 与 `excluded.*` 引用一并改；L179 run log 的 `"source_tag"` 键按你判断保留或同步改名，但须在交付中说明选择。
- 写入时按架构 Q1-2 的脚本层断言加 `assert price_caliber == 'raw' and caliber_version == 1`（默认 1 即可，不写 hfq）。
- **验收**：ALTER 后 2728 行 `caliber_version` 全为 1、列名改对、唯一索引建成、`factor_source`/`audit_note` 值随 RENAME 自动保留（source_tag 值仍为 `post_close_pipeline_raw`）；**写入管道按新列名 dry-run 一遍证明不报 `no such column`**（不真写库，用副本或 dry-run 模式）；实时库零数据丢失。六步留痕（备份→副本验证→主库→前后指纹→差异→自证），备份可回滚。

---

## 二、任务块 B（必做·de038 改造）：双条件过滤 + 撤回绝对差

**改哪个文件**：`scripts/de038_parity_check.py`（当前 md5 `bc6a564f295e6d9c940dc926789409d0`）。

**做什么**：
1. **第 2 项 B 侧过滤从单条件扩为双条件**：现 `b_factors()`（约 L230~243）SQL `WHERE trade_date=?` 后取回 `price_caliber` 再 `if cal != "raw": continue`——改为 SELECT 增加 `caliber_version`，过滤条件加 `AND caliber_version=1`（对应架构 Q1-5「`price_caliber='raw' AND caliber_version=1`」）。保留现有防御逻辑，不放松。
2. **阈值维持 0.001 不动**：`THRESH["indicator_rel_parity"]=0.001` 保持，**不引入架构 A2 原提的绝对差 0.02**（Q2 已认定为 R5 放宽并撤回）。macd 三项与其余 20 因子统一走 `compare_factor_maps` 的相对差判据，不分层、不豁免。
3. **分母算法保持现状（PM 实质把关·关键）**：架构 Q2-3 称「改用分母下限 1e-6、与现行 `compare_factor_maps` L119 行为一致、零成本撤回」——**PM 核验该表述不实**：现行 L119 实际是 `den = abs(avf) if abs(avf) > 1e-12 else (abs(bvf) if abs(bvf) > 1e-12 else 0.0)`（1e-12 下限 + 双侧回退 + 双侧零视为一致），并非 1e-6 单边下限。因此**本单不按 1e-6 改分母算法**，保持 `compare_factor_maps` 现有一行不动（它已在 DS-QA-047 单测 12/12 + dry-run 0 误报下验证）；撤回 A2 的落地方式就是「不改阈值、不改分母」，而非引入新下限。若你认为必须改分母算法，先停下报 PM 另立口径澄清，不自行引入。
4. **B 侧描述同步**：结果字典 L281 的 `source_tag=post_close_pipeline_raw` 表述随块 A 改名同步为 `factor_source=`（若块 A 选择保留 run log 的 source_tag 键，此处文字仍按表列名写 `factor_source`，避免与表结构矛盾）。

**验收**：de038 在**只读 + 不改报告原文**前提下可跑通（跑的结果文件落 `data/de038/` 新时间戳，不覆盖 11-20 旧报告）；单测证明双条件过滤生效（构造 `caliber_version=2` 的行被排除）；`indicator_rel_parity` 与分母算法逐字未改；md5 变化有 diff 留痕；零写生产业务库、不跑真实 11-23 补跑。

---

## 三、块 C（触发式·本轮不实施）：schema rebuild 加 CHECK

架构 §三列「未来 hfq 回填前暂缓」。本轮**不做**。仅在将来 adj_factor 回填完、要启用 hfq 口径时，由 PM 另立单做 schema rebuild 加 `CHECK (price_caliber IN ('raw','hfq')) / (caliber_version IN (1,2)) / (factor_source IN (...))`。本单不预造 DDL、不改表约束。

---

## 四、硬边界

- **不写生产库业务表**（`data/fusiontrader.db`）：本单只动实时库 `post_close_daily_factors` 表结构与 de038 脚本；全程他表 `mode=ro`。
- **不跑 de038 真实补跑**（11-23 盘后 T+1 链条的事，本单只在只读下验证脚本可跑通 + 单测）；不改 `data/de038/` 11-20 旧报告原文（R7）。
- 不改 `裁定-DS-AR-052` / `裁定-DS-AR-053` 原文（R7 只追加）；不改抽查源四常量 / PM-088 声明 / gate / 计划任务 / admission / OOS。
- 不判 gate（0/23）、不触 OOS、不升 admission（复签归守门人）、不起子代理、不改索引主表。
- **本单 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**：ALTER + de038 改造只是让 11-23 真实补跑具备结构与判定前提；真正闭环仍须「T+1 因子作业落当日因子行 → adj_factor 口径（另链）→ de038 四项重跑 → 另立 R11 → PM 粗评」。

## 五、交付物与落点

- 块 A：ALTER 后表结构自证（列/索引/2728 行 caliber_version=1）+ 写入管道 dry-run 不报错证据 + 六步留痕，落 `data/dsde124/`。
- 块 B：de038 改造 diff + 双条件过滤单测 + 阈值/分母逐字未改自证，落 `data/dsde124/`。
- 台账 DE 段回合号自取、落盘前 grep 自检、不改索引主表。

## 六、依据链

用户 11-21「架构澄清已落盘，如有遗留确认承接者并派无歧义任务」；`裁定-DS-AR-053` §一/§二 Q1-2/Q1-5/Q2-3/§三；台账 AR-054；`裁定-DS-AR-052` §一 A2/B1/B3/C1/C3；实测 `data/store_sys_realtime.db` schema（9 列无 caliber_version、2728 行）、SQLite 3.50.4、`scripts/de038_parity_check.py` md5 `bc6a564f…` L35~42/L119/L230~283、`scripts/dsde115_post_close_factors.py` L142~161；台账 PM-418/419/423/424；`系统线任务派单编号规则.md` §五.2；`01-红线与约束.md` R1/R5/R7/R11。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记。
