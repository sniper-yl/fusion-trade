# 裁定-DS-AR-064 · 滚动重算落地数据模型缺口：决策日字段与 is_latest 共存规则

| 项 | 内容 |
|---|---|
| 裁定编号 | AR-068 |
| 单号 | DS-AR-064 |
| 产出角色 | 架构（真独立会话） |
| 日期 | 2026-11-25 |
| 性质 | 纯裁定（只裁定不执行，影响 schema/引擎属开发单职责） |
| 取证 | `data/dsar064/probe_dsar064.py` + `probe_result.json`（可复跑） |
| 必读输入 | ①提请裁定-滚动重算落地数据模型缺口-PM致架构 ②裁定-DS-AR-062 ③交付-DS-DE-159 ④台账 PM-542 |

---

## §一 独立复核确认（mode=ro）

| 事实 | PM 自述 | 架构独立复跑 | 判定 |
|---|---|---|---|
| fv 总行 | 1346 | 1346 | ✅ |
| window_end 非空 | 12 | 12 | ✅ |
| decision_date 列 | 不存在 | 不存在（E1） | ✅ |
| MIN(ts) | 2026-11-02T11:17:09 未变 | 同 | ✅（AR-064 ts 合规） |
| 断言 window_end≤ts 违反 | 0 | 0 | ✅ |
| 精确重复组 | PM "4 组" | **2 组**（id1338=1339, id1340=1341）真重复；id1336≈1344, id1337≈1345 语义不同源、数值巧合同 icir（见下文） | ⚠️ PM 口径需精确化 |
| 3 因子各 4 行同 is_latest=1 | ✓ | ✓（E3b） | ✅ |
| 引擎取最新 ts 覆盖静态 | ✓ | ✓（E6 复现） | ✅ |

**重要细化**：id1336 vs id1344 并非"完全重复行"，而是两条不同语义记录（见 E5 比对）：

| 列 | id1336 (static) | id1344 (rolling) |
|---|---|---|
| source | post_close | rolling_cross_sectional |
| passed | 1 | NULL |
| gates | 六门全 true | G5/G6=pending |
| evaluation_method | CALIBRATED_CROSS_SECTIONAL | rolling_cross_sectional |
| monotonicity | {"note":"ideal"} | {"rolling":true,"D":"2026-11-20",...} |
| icir | 0.5281 | **同值** 0.5281 |
| window_end | 11-04 | **同值** 11-04 |

**结论**：管道在 D=11-20（全窗口闭合退化到 gate1 同窗口）时计算结果与静态一致是正常数学现象（DE-159 交付§四"全窗口精确复现"即此），非 bug 亦非重复入库；但表无决策日字段使二者在 is_latest 维度无法区分消费场合。

---

## §二 裁定

### Q1（闸门）：是否加 `decision_date` 字段

**裁定：A 方案（加列 `decision_date TEXT`）。**

理由：

1. **window_end 不能兼任决策日**。window_end 是"信息闭合日"（T_last_closed + H），多条滚动记录可共享同一 window_end（连续 D 未闭合新截面时），无法构成幂等键。实证：id1338/1339 两行 window_end 同为 09-29，若用 (factor,hp,source,window_end) 做 UNIQUE 则第二条合法滚动（不同 D）亦被拒——幂等粒度丢失。

2. **B 方案（复用 window_end+source 拼合）语义模糊**。source 仅有两种粒度（rolling_icir / rolling_cross_sectional），无 D 信息；静态行同 (hp, window_end) 时仍无法区分"这条是哪个决策日的"。

3. **架构可追溯性**：B1 前瞻管道核心语义＝"每决策日一条当日已闭合 ICIR"。字段即语义载体，缺该字段则数据模型与 AR-065 裁定的 B1 设计不自洽。

4. **R7 只增不改**：加列 + NULL 兼容（静态行可填 NULL 或 sentinel `'FULL_WINDOW'`，历史 NULL-period 行不受影响）= 非破坏性 schema 演进。

5. **唯一约束落点建议**（归开发实装单）：`UNIQUE(factor, holding_period, source, decision_date) WHERE window_end IS NOT NULL`——静态行 decision_date=NULL 不受约束（SQLite 部分索引 WHERE 技巧）。

**实装归属**：加列、建索引、为存量 12 行回填 decision_date → 开发单（PM 立单转数据工程）。架构不写代码。

---

### Q2：静态 vs 滚动 is_latest 共存规则

**裁定：修正引擎取数语义，不改 is_latest 唯一性约束。**

具体：

1. **is_latest=1 语义保留"本行为该因子最新有效记录"**——多行共存（静态 gate1 + N 条滚动）均合法，**不应强制每因子仅一行 is_latest**。
2. **引擎查询修正**：`ORDER BY factor, ts` → 改为优先级排序：
   ```
   ORDER BY factor,
            window_end DESC,
            CASE WHEN source='post_close' THEN 0 ELSE 1 END,
            ts DESC
   ```
   语义：先取 window_end 最大（信息最闭合），同 window_end 静态行优先于滚动行（gate1 权威覆盖近似），最后 ts 最新。
3. **效果**：
   - as_of=10-30 → 040 候选仅 window_end=09-29 滚动行（静态 11-04 被 window_end≤as_of filter 挡掉，正确无前视）→ 行为不变。
   - as_of≥11-04 → 候选含静态(11-04)+滚动(09-29) → 取静态优先（window_end 同为 11-04 时 post_close>rolling）→ gate1 权威不再被静默覆盖。
4. **无需改 is_latest 写入逻辑**——DE-159 管道写行时标 is_latest=1 本身合规；问题出在消费侧的取数算法。

**实装归属**：`weight_adaptive.py load_icir_from_validation` 改 ORDER BY → 开发单。

---

### Q3：存量 12 行处置

**裁定：裁定前不删行（PM 立场采纳）；裁定后分三步处理。**

1. **真重复 2 行**（id1339, id1341）：与 id1338, id1340 全列一致仅 id 不同——系管道同批次二次 INSERT 未做 upsert 的 bug。**待 decision_date 列落库后立"清理单"删除**（唯一约束生效时重复行 INSERT 会被拒；需先删存量重复再建约束）。删除前须六步+AR-063 判据。
2. **静态≈滚动同值行（非重复）**（id1336 vs 1344, id1337 vs 1345）：**两行均保留**。语义不同（gate1 权威 vs D=11-20 全闭合退化）；数值相同是数学必然非巧合。decision_date 回填后：静态行 decision_date=NULL，滚动行 decision_date='2026-11-20'（从 monotonicity JSON 的 `"D"` 字段提取）。
3. **其余 8 行滚动**：decision_date 按 DE-159 交付逻辑回填（D∈{09-29, 10-30, 11-20}）——归入清理单。

**静态 3 行**（id1335/1336/1337）decision_date=NULL 或 sentinel `'FULL_WINDOW'`（二选一，建议 NULL，不破坏 R7）。

---

### Q4：B3 兼容性

**裁定：不触及 B3 当前状态，schema 演进为 B3 预留正交空间。**

- B3（历史逐期 point-in-time 重算）每期一条记录，天然需要 decision_date 字段（即"那一期的调仓日"）。Q1-A 加列对 B3 兼容 = 同一字段、同一查询模式，只是 B3 结果行数多（每期一条×全量 IS 窗口）。
- 不因此次裁定启动 B3（条件⑥ 待用户拍板）。
- 未来 B3 实装时 UNIQUE 约束 `(factor, holding_period, source, decision_date)` 中 source 区分 `'b3_pointintime'`（或 `'rolling_cross_sectional'`）即可与 B1 隔离。

---

### 临时口径（裁定前引擎是否回退只认静态）

**裁定：不回退。**

理由：
1. 当前 as_of=2026-10-30，静态行 window_end=11-04 **已不满足 window_end≤as_of 过滤**——回退"只认静态"等于 040/144 无可用 ICIR → 等权兜底 → 与 B1 设计意图相悖。
2. 滚动行对 as_of=10-30 的实际消费结果 **数值正确**（id1338 icir=0.5222，window_end=09-29≤10-30 无前视）。
3. 唯一风险＝语义层（gates/passed 元数据差异），但引擎当前不消费 passed/gates 字段（仅取 icir 加权），风险为零。
4. **加严标注**：裁定件生效至开发单实装前，引擎取数结果须日志记录"来源=滚动行"（B1 语义），供事后审计；此为验收标准一部分，不改变运行时行为。

---

## §三 后续五步归属

| 步骤 | 内容 | 归属 |
|---|---|---|
| ① | 加列 `decision_date TEXT` + 建 UNIQUE 部分索引 + 存量 12 行回填 | **开发实装单**（PM 立单转数据工程，六步+AR-063 判据） |
| ② | 引擎 `load_icir_from_validation` 改 ORDER BY + 日志标注 source | **开发单**（同上） |
| ③ | 删除真重复 2 行（id1339, id1341）——**必须在①之后**（否则删后管道重跑又生成重复） | **清理单**（PM 视①完成后立单） |
| ④ | R11 独立复核（测试/质量会话复跑） | **测试** |
| ⑤ | 守门人会签（涉生产数据供给口径） | **守门人** |

**生效条件**：①②③完成 → ④PASS → ⑤会签 → B1 滚动管道恢复生产消费。

---

## §四 红线自查

| 红线 | 合规 |
|---|---|
| 只裁定不执行 | ✅ 未改表/未写库/未改代码 |
| ts 禁回填 | ✅ 未触 ts 列 |
| 不判 gate/admission/OOS | ✅ |
| 双口径禁混合 | ✅ 裁定按 (factor,hp) 不跨 hp 合并 |
| R7 只增不改 | ✅ 裁定为新增规则，不修改 AR-063/065 已有条款（Q2 为消费侧语义修订，属 AR-065 框架下的细化而非矛盾） |
| 不替开发定实现 | ✅ 仅定 schema 设计权 + 引擎语义权，具体 SQL/代码归开发单 |

---

## §五 取证路径

| 文件 | 用途 |
|---|---|
| `data/dsar064/probe_dsar064.py` | 可复跑取证脚本（mode=ro，输出 probe_result.json） |
| `data/dsar064/probe_result.json` | 本轮全部证据结构化输出（E1-E8） |

复跑命令：
```
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/dsar064/probe_dsar064.py
```

---

**裁定≠执行。涉 schema 部分待开发单落地后由测试独立复核、守门人会签。本件生效前 B1 管道可继续供生产（数值层无风险，§临时口径论证）。**
