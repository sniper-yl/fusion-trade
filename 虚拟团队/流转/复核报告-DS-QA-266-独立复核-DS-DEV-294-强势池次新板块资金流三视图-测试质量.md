# 复核报告：DS-QA-266 · 独立复核 DS-DEV-294（强势池/次新/板块资金流三视图）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DEV-294（索引 #617）交付件 + 取证 `data/dsdev294/` + QA 独立 curl/SQL 复算 + 构建回归
**对应复核单**：R11 DS-QA-266（PM-1284 于 2026-12-11 派发；判据唯一源＝开发派单 `派单-DS-DEV-294-强势池/次新/板块资金流三视图-开发.md` §三 E1~E5 + R1~R5）
**复核时间**：2026-12-11 09:03 (+0800)
**独立性声明**：QA 不采信交付内「R11 不适用 / PM 核对闭环」表述（与索引 #617「待复核·R11 适用」冲突，按 PM-1284 与 05§四标准 R11 执行）；全部结论由 QA 独立 curl 三接口、只读 SQL 直连、独立 build、导航回归得到；QA 未写库、未改代码/交付件、未代签 PM close。

---

## 结论：**PASS（放行）**

| 维度 | 结论 |
|---|---|
| E1~E5 正向门槛 | 全过 |
| R1~R5 反向门槛 | 全拒（红线 0 触碰） |
| 约束边界 | 0 违反（改动 4 文件 / 3 只读接口 / 无新建表 / 无写库 / 无 commit） |

**一层结论**：三视图（强势池 strongpool / 次新 newstocks / 板块资金流 sectorflow）全部落盘并接线，QA 独立 curl 三接口响应与开发取证逐项一致，只读 SQL 直连独立复算同值，纯 GET 只读（minute_ro / prod_ro 均 `mode=ro` + `query_only=ON`）。

**二层结论**：改动严格限于白名单 4 文件（web/server.py / web/src/api.ts / web/src/components/views/sec-three.tsx / web/src/components/DashboardView.tsx）；新增 hunk 零写 SQL、零 `CREATE TABLE`/`INSERT`/`UPDATE`/`DELETE`/`to_sql`；无新建表、无写库、无 commit；每处标注「5 分钟 K 线近似·非逐笔派生」并在 dist 产物命中。

**三层结论**：build EXIT=0、086R 导航 80 OK/0 BAD；空态「—」不补 0、禁 mock；行业数 32（31 具名 +「未分类」桶）与 gain_pct 极端值经独立复算确认为源数据特征（非本单造假），列登记项随单挂账不阻断。

---

## 一、独立实证（QA 自跑命令与原样输出）

### E1 三视图落盘（4 文件 + 首行声明）
```
$ git status --short -- web/server.py web/src/api.ts web/src/components/views/sec-three.tsx web/src/components/DashboardView.tsx
 M web/server.py
 M web/src/api.ts
 M web/src/components/DashboardView.tsx
?? web/src/components/views/sec-three.tsx
```
交付件首行 `# 交付：DS-DEV-294 · 强势池/次新/板块资金流三视图（开发）`；路由 3 个 GET（server.py L2181/2234/2263）、api.ts 三方法（L157/160/163）、三组件挂载（DashboardView.tsx L521-523）、nav_modules 三子页 `str/ns/sf`（L1690-1692）。E1 通过。

### E2 三接口实测可读 + 口径标注（QA 独立 curl）
```
$ for u in '/api/v2/strongpool?limit=5' '/api/v2/newstocks?limit=5' '/api/v2/sectorflow?limit=5'; do curl ...; done
strongpool: asof=2026-11-09 count=5 source=min_bar 5m·非逐笔 vs=未验证·仅供研究参考
           first={"code":"sh880099","name":"—","total_amount":2924476316672.0,"up_bars":18,"down_bars":29,"up_ratio":0.375}
newstocks:  asof=2026-11-09 count=5 source=min_bar5m·非逐笔 first sh880036 cum_gain=3.99 gain_pct=39900.0
sectorflow: asof=2026-12-10 count=32 source=stock_l4·非逐笔 first 电子 net_inflow=10686111201.0 ni_yi=106.86
```
三接口响应与 `data/dsdev294/probe_raw.json` 逐字段一致（asof/count/source/items[0] 关键字段）。PROD md5 复核前后均 `c3a9ac83448bad88002e2d581258f07e`（未写）。E2 通过。

### E2 只读 SQL 直连复算（QA 自写，不采信 sql_verify.json 自报）
```
$ .venv/bin/python -c "（minute_ro/prod_ro，query_only=ON）..."
MINUTE_MAXDATE 2026-11-09 QUERY_ONLY 1
SP_TOP [('sh880099',2924476316672.0,48,18),('sh204001',2321314906112.0,48,16),...]
NS_TOP [('sh880036',0.01,4.0,39900.0,48),('sh880046',0.01,1.0,9900.0,48),...]
SECTOR_MAXDATE 2026-12-10 N_IND 31
SF_TOP [('电子',10686111201.0,497),('通信',2987238050.0,122),('机械设备',2691746616.0,541)]
```
QA 独立复算的 strongpool top / newstocks top / sectorflow top 与接口响应逐值一致，验证数值来自真实库（非伪造）。E2 通过。

### E3 渲染与原型一致 / 缺值「—」
- 三视图卡片 `Card size="small"` + Ant Design Table，与 DashboardView sec 子页既有卡片风格一致。
- 缺一律 DSH「—」：`name`（stock_meta 无 sh880xxx 记录→「—」）、`ipo_date`（无记录→「—」）；空态文案「强势池无数据（库内无逐笔）——如实空态，禁 mock」等。
- 每处标注「5分钟K线近似·非逐笔派生」；QA 独立在 dist 产物计数 `'5 分钟 K 线近似'=1 / '非逐笔派生'=1 / '强势池'=2 / '次新'=2 / '板块资金流'=3 / '未验证'=3`（标注确已进产物）。E3 通过。

### E4 build + 交互不回归
```
$ cd web && npm run build          → BUILD_EXIT=0, ✓ built in 22.63s（仅 chunk>500KB 既有警告）
$ node evidence_verify_086r.mjs    → NAV_EXIT=0, OK=80 BAD=0
```
E4 通过。

### E5 取证齐全
`data/dsdev294/` 七件非零（probe.py / probe_raw.json / sql_verify.py / sql_verify.json / server.py 157KB / 及交付件）；query_only=ON 双保险。E5 通过。

### 反向门槛 R1~R5（全拒）
- **R1 写库**：本单新增 hunk `git diff -U0 | grep '^+' | grep -iE 'create table|insert into|update set|delete from|to_sql'` → 零命中；四文件写 SQL 仅 server.py 4 处既有代码（L107/114/327/478，属 six_step_write/postclose_runs 等本单前既有），非本单引入 → 拒。
- **R2 并发**：三接口纯 GET 只读，无 proc_lock/写库占用 → 拒。
- **R3 触清单外/schema**：改动严格 4 文件，无新建表（`sqlite_master` 三视图相关零新增）、无 schema 变更 → 拒。
- **R4 禁 mock 正确值**：空态返回空数组 + `verification_status=未验证`，name/ipo_date 缺记录显示「—」不补 0 → 拒。
- **R5 越权策略线**：仅只读推进 gate 未过数据域，未触策略线写路径 → 拒。

---

## 二、登记项 / 观察（不阻断）

1. **交付内「R11 不适用」表述不采信**：开发派单 §零/§一/§五写「R11 不适用（PM 核对闭环）」，与索引 #617 明确「R11 适用·QA 复核（Dev 任务标准 R11）」冲突；按 PM-1284 与 05§四「有代码改动必派 R11」，本单按标准 R11 独立复核，QA 不采信该自述但不因该表述本身判为不通过（属交付表述错误，随单登记请 PM/开发后续更正）。
2. **sectorflow 行业数 32 vs 31 具名**：QA 独立 SQL `count(distinct sw_l1)=31`，接口返 32——多出的 1 个是代码 `r["industry"] or "未分类"` 把 `sw_l1` 为 NULL 的记录归入「未分类」桶（`net_inflow=2996381, up_count=0`），属真实数据的诚实归类非造数；口径差异随单登记。
3. **newstocks gain_pct 极端值（39900% / 9900% 等）**：QA 独立复算源自分钟库 `sh880036 fo=0.01→lc=4.0 = 39900%`、`sh880046 fo=0.01→lc=1.0 = 9900%`（`(lc-fo)/fo×100` 忠实计算，非接口造假），系源分钟库 sh880xxx 标的 first_open 极低（0.01 元）导致放大；接口已标注「5分钟K线近似·非逐笔派生 / 未验证·仅供研究参考」，属数据口径/展示治理范畴，不阻断本单（数据源能力核实归 DS-DE-294）。
4. **probe_raw 与 sql_verify 中 newstocks ta 字段数值不同**：系不同取样（接口 `ta=SUM(amount)` 全字段 vs sql_verify 抽样写法），QA 独立复算与接口响应一致，不影响接口正确性；随单登记。

---

## 三、边界声明

- 复核前 8788 web 服务离线，QA 拉起服务（仅环境准备，不改代码/数据）；复核后 PROD md5 未变、分钟库只读。
- QA 全程只读（`mode=ro` + `query_only=ON`），未写库、未造数、未改交付件/取证。
- QA 未改索引 #617、未改流水、未改台账主表、未动他人回合；台账仅自落 QA-259 回合。
- QA 自落 `sessions/qa/DONE_DS-DEV-294.md`（front-matter task_id/stage/role=qa），R11 待办卡移入 `state/todo/done/`。
- QA 不判结案、不代签 PM close；PM 结案评审须对照本报告 PASS 结论。用户视觉确认属结案门。

---

*测试/质量 · 2026-12-11 · DS-QA-266 · DS-DEV-294 R11 独立复核 PASS*
