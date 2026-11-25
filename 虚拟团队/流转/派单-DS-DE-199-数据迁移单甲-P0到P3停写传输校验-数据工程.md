# 派单：DS-DE-199 · 数据迁移单甲：P0-P3 停写、checkpoint、传输 87.4G、校验 → 数据工程

> **单号**：DS-DE-199
> **索引**：#410
> **台账回合**：PM-563（DE 段当前最大 198→199，PM 段当前最大 540→563）
> **派发角色**：项目经理（PM）　**承接角色**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
> **任务性质**：新派数据工程单（P0-P3：停写、checkpoint、传输 87.4G、校验）
> **立单时间**：2026-11-25 14:15
> **优先级**：P0

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

> **⚠️ 必须在派单前完成上表核查，并在此确认：**

- [ ] 白名单检查通过（本单不涉及白名单任务）
- [ ] 索引实行已读，状态确认：主表新增行 #410，无同主题在办单
- [ ] 台账最新回合已读，关键记录：PM-562（QA-110 闭环）、PM-561（DS-DE-160 闭环）、PM-559（DS-GK-002 放行）
- [ ] 交付件/报告 mtime 已读，时间：N/A（本单无前置交付件）
- [ ] 三源一致性确认：☑ 一致（索引新增行、台账新回合、派单文件三源一致）
- [ ] hm_map 专项核查（如涉及）：本单不涉及 hm_map
- [ ] **三源一致性确认**：☑ 一致（不一致则禁止派单）
- [ ] **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
- [ ] **派单人/时间**：PM / 2026-11-25 14:15

---

## §一 任务目标

**一句话**：将本机 Windows `D:/文档/WorkBuddy/FusionTrader/data/` 完整迁移到远端 Ubuntu `kelvin@172.18.56.80:~/workbuddy/fusion-trade/data/`，完成 P0 前置确认、P1 停写+checkpoint、P2 传输 87.4G 数据、P3 全量校验，确立 Ubuntu 为唯一主运行机的数据层基础。

**背景**：
- 本机 `data/` 总量 128 GiB，其中**必迁 87.4G**（81.4G 分钟库 + 5.1G 运行库 + 890MB 证据文件）
- 远端 Ubuntu 已有 3.8G data/、通达信 16.3G 已同步、526G 可用空间
- 迁移后 Ubuntu 确立为唯一主运行机，Windows 侧永久停用写入

---

## §一 PM 已坐实的事实（基线）

| 项 | 实测值 |
|---|---|
| 本机 data/ 总量 | 128 GiB（131,211 MiB） |
| 必迁体量 | **87.4 GiB**（81.4G 分钟库 + 5.1G 运行库 + 890MB 证据文件） |
| 分钟库单文件 | `store_str_minute_history.db` = 87,357,853,696 B (81.4 GiB) |
| 主库 | `fusiontrader.db` 4,042,915,840 B，存在 `-wal` 12,392 B、`-shm` 32,768 B |
| 实时库 | `store_sys_realtime.db` 17,989,632 B，**mtime 2026-11-25 13:54 仍在被写** |
| 远端 Ubuntu | `kelvin@172.18.56.80`，`~/workbuddy/fusion-trade`，526G 可用 |

---

## §二 任务项（按手册 P0-P3 顺序执行）

### P0 · 前置确认（必须完成，缺一不可）

| 项 | 动作 | 验收 |
|---|---|---|
| P0-1 冷备 | **暂缓**：本地 data/ 保留作备份（用户确认），冷备暂缓 | 记录：冷备方式=暂缓/本地保留，完成时间=N/A，备份位置=本地 data/ |
| P0-2 Gitee 公钥 | `ssh -T git@gitee.com` 返回 `Hi partneryl!` | ✅ 已确认通过 |
| P0-3 远端空间 | `ssh kelvin@172.18.56.80 "df -h / | tail -1"` | ✅ 526G 可用 ≥ 150G |

> ⚠️ **冷备暂缓**：用户确认本地 data/ 保留作为备份，短期内不删除。P4 本地清零阶段暂缓，待后续补冷备后再执行。

---

### P1 · 停写与 checkpoint（必须完成，缺一不可）

| 步骤 | 动作 | 验收判据 |
|---|---|---|
| P1-1 停写 | 停用所有 Windows 写入进程：<br/>1. Windows 任务计划（RealtimePoll / monitor / DSDE118 等）停用<br/>2. WorkBuddy 自动化（每小时/每日 15:30）暂停<br/>3. 所有 WorkBuddy 会话（PM、守门人、策略线）全部退出<br/>4. 通达信客户端关闭 | 无写入进程残留 |
| P1-2 验证停写 | `stat data/store_sys_realtime.db` → sleep 300 → 再次 stat，**mtime 完全一致** | 连续 5 分钟 mtime 不变 |
| P1-3 主库 checkpoint | `python -c "import sqlite3; c=sqlite3.connect('data/fusiontrader.db'); print('checkpoint:', c.execute('pragma wal_checkpoint(TRUNCATE)').fetchone()); c.close()"`<br/>`ls -l data/fusiontrader.db-wal` | `checkpoint: (0, 0, 0)`；`-wal` 大小为 0 或消失 |
| P1-4 记录基线 | `stat -c '%s %n' data/store_str_minute_history.db data/fusiontrader.db data/store_sys_margin.db`<br/>`find data -type f \( -name "*.csv" ... \) -not -path "data/spike_qlib_155/*" | wc -l` | 体积与手册基线一致（见下表） |

**基线值（供后续校验对照）：**
```
87357853696  data/store_str_minute_history.db
 4042915840  data/fusiontrader.db
 1374400512  data/store_sys_margin.db
4911  ← 证据文件数
```

> ⚠️ 若 `-wal` 仍非 0，**停下**，说明有连接未释放，回到 P1-1 排查。

---

### P2 · 传输 87.4G（分三段，铁律 3：先 .part 后 mv）

#### P2-A · 分钟线库 81.4G（单文件，最重要）

```bash
cd "D:/文档/WorkBuddy/FusionTrader"
# A-1 本地算校验值
sha256sum data/store_str_minute_history.db | tee /tmp/minute.sha256
# A-2 传输到 .part
scp data/store_str_minute_history.db kelvin@172.18.56.80:/home/kelvin/workbuddy/fusion-trade/data/store_str_minute_history.db.part
# A-3 远端算校验值
ssh kelvin@172.18.56.80 "cd ~/workbuddy/fusion-trade/data && sha256sum store_str_minute_history.db.part"
# A-4 比对哈希，一致则 mv
ssh kelvin@172.18.56.80 "mv ~/workbuddy/fusion-trade/data/store_str_minute_history.db.part ~/workbuddy/fusion-trade/data/store_str_minute_history.db"
# A-5 远端可读性抽查
ssh kelvin@172.18.56.80 'bash -s' <<'REMOTE'
cd ~/workbuddy/fusion-trade
./.venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect('file:data/store_str_minute_history.db?mode=ro', uri=True)
print("pages:", c.execute("pragma page_count").fetchone()[0])
print("sample:", c.execute("select code,trade_date,bar_time,close from min_bar limit 1").fetchone())
PY
REMOTE
```

**验收**：哈希完全一致 → `mv`；远端 `pages: 21327601`、`sample` 打印五元组。

> ⚠️ 若 `scp` 不可用，用 `ssh ... "cat > ..." < data/...` 替代。

---

#### P2-B · 运行库与小目录 5.1G

```bash
cd "D:/文档/WorkBuddy/FusionTrader"
tar -cf - \
  data/fusiontrader.db \
  data/store_sys_margin.db \
  data/store_sys_realtime.db \
  data/store_sys_benchmark.db \
  data/fusiontrader_slim.db \
  data/fusiontrader_sim.db \
  data/factor_registry data/load_guard data/ar037 data/de053 data/sl-dev027 data/factor_admission.csv \
  | ssh kelvin@172.18.56.80 "tar -C ~/workbuddy/fusion-trade -xf - && echo P2B_DONE"
# 远端清理残留 WAL
ssh kelvin@172.18.56.80 "rm -f ~/workbuddy/fusion-trade/data/fusiontrader.db-wal ~/workbuddy/fusion-trade/data/fusiontrader.db-shm"
```

**验收**：输出 `P2B_DONE`，远端文件存在。

---

#### P2-C · 证据文件 890MB / 4,911 个

```bash
cd "D:/文档/WorkBuddy/FusionTrader"
find data -type f \( -name "*.csv" -o -name "*.json" -o -name "*.jsonl" -o -name "*.md" -o -name "*.pdf" -o -name "*.log" \) \
  -not -path "data/spike_qlib_155/*" > /tmp/evidence_list.txt
wc -l /tmp/evidence_list.txt
tar -cf - -T /tmp/evidence_list.txt | ssh kelvin@172.18.56.80 "tar -C ~/workbuddy/fusion-trade -xf - && echo P2C_DONE"
```

**验收**：`wc -l = 4911`，末行 `P2C_DONE`，目录结构保留。

---

### P3 · 全量校验（任一不符即不得进入 P4）

```bash
ssh kelvin@172.18.56.80 'bash -s' <<'REMOTE'
cd ~/workbuddy/fusion-trade
echo "== 体积 =="
stat -c '%s  %n' data/store_str_minute_history.db data/fusiontrader.db data/store_sys_margin.db
echo "== 证据文件数 =="
find data -type f \( -name "*.csv" -o -name "*.json" -o -name "*.jsonl" -o -name "*.md" -o -name "*.pdf" -o -name "*.log" \) -not -path "data/spike_qlib_155/*" | wc -l
echo "== 主库完整性 =="
./.venv/bin/python -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute('pragma integrity_check').fetchone()[0]);print('stock_daily:',c.execute('select count(*) from stock_daily').fetchone()[0])"
echo "== 分钟库 page_count =="
./.venv/bin/python -c "import sqlite3;print('pages:',sqlite3.connect('file:data/store_str_minute_history.db?mode=ro',uri=True).execute('pragma page_count').fetchone()[0])"
echo "== 目录总量 =="
du -sh data
df -h / | tail -1
REMOTE
```

**判据表（全部满足才算 P3 通过）：**

| # | 项 | 期望值 |
|---|---|---|
| 1 | `store_str_minute_history.db` 字节 | **87,357,853,696** |
| 2 | `fusiontrader.db` 字节 | **4,042,915,840** |
| 3 | `store_sys_margin.db` 字节 | **1,374,400,512** |
| 4 | 证据文件数 | **4,911** |
| 5 | 主库 `integrity_check` | `ok` |
| 5 | `stock_daily` 行数 | **14,259,231** |
| 7 | 分钟库 page_count | **21,327,601** |

**任一项不符：停止，不得删除本地任何文件，重传对应文件。**

---

## §三 验收门槛

| 判据 | pass/fail |
|---|---|
| P0-1 冷备记录（暂缓/本地保留） | ☐ |
| P0-2 Gitee 公钥通过 | ☐ |
| P0-3 远端空间 ≥150G | ☐ |
| P1-1 所有写入进程已停用 | ☐ |
| P1-2 停写验证通过（mtime 5分钟不变） | ☐ |
| P1-3 checkpoint 归零（-wal 为 0） | ☐ |
| P2-A 分钟库哈希一致、mv 完成、远端可读 | ☐ |
| P2-B 运行库传输完成、残留 WAL 清理 | ☐ |
| P2-C 证据文件 4911 个、目录结构保留 | ☐ |
| P3 判据表 7 项全绿 | ☐ |

**全部 ☑ 即「验收通过=结案」**，放行提交。

---

## §四 Git 结案提交锁定（派单时锁定，结案人不再改）

| 字段 | 内容 |
|---|---|
| **① 归属线** | 协调线（结案人=PM） |
| **② 预取编号** | PM-563（PM 线当前最大 562+1） |
| **③ 结案判据** | P3 判据表 7 项全绿 |
| **④ 交付物边界** | 仅 `data/DS-DE-199/` 下的校验记录、传输日志、校验报告 |

> 结案提交时仅 `git add data/DS-DE-199/`，禁 `add .` / `add -A`。

---

## §五 执行约束（铁律）

1. **传输前必须停写**（铁律 1）：`store_sys_realtime.db` mtime 连续 5 分钟不变
2. **主库必须 checkpoint**（铁律 2）：`wal_checkpoint(TRUNCATE)` → `-wal` 归零
3. **传输先 .part 后 mv**（铁律 3）：sha256 对比通过才 `mv`
4. **删除逐项点名，禁通配符**（铁律 4）：本单不执行删除
4. **SQLite 禁跨 SSHFS**（铁律 5）：所有 sqlite 操作只在 Ubuntu 本地执行
5. **不得**修改 `data/` 下任何数据库内容（只搬家，不修数据）
6. **不得**在本单处理复权因子缺口、git 推送、`.gitignore` 修改
7. **Windows 侧永久停用**写入，迁移完成后 Ubuntu 单一主

---

## §六 交付物与取证

| 产出 | 路径 |
|---|---|
| 派单文件 | `虚拟团队/流转/派单-DS-DE-199-...md` |
| 执行记录/校验值 | `data/DS-DE-199/`（传输日志、sha256值、校验报告） |
| 台账回合 | `虚拟团队/05-台账.md` 追加 PM-563 |
| 索引主表 | `虚拟团队/流转/00-任务闭环索引.md` 新增 #410 行 |

---

## §七 依赖与后续

- **后续单**：单乙 (DS-DE-200) 依赖本单结案后执行 P4；单丙 (DS-DE-201) 可与单乙并行
- **本单不处理**：冷备补全、P4 本地清零、P5/P6 远程通道与 Ubuntu 层

---

*PM 派单 · 2026-11-25 14:15 · DS-DE-199*