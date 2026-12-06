# 派单：DS-DE-280 · 行业链路恢复（B4 解析改码→重产→回补→门控解除）

> **单号**：DS-DE-280　**索引**：#577　**台账回合**：PM-1074
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（DS-DE-278 排查结论落地：B4 链路可恢复，恢复四步）
> **优先级**：P2

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DE-280 非白名单（pre_dispatch EXIT=0）
- [x] 索引实行已读：#577 原不存在；278 已结案（#575）无同主题在办
- [x] 台账最新回合已读：PM-1073；278 实测结论（可恢复·改码待修复单）在案
- [x] 三源一致性确认：一致

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-06**

---

## §一 任务目标（四步，按序执行）

**背景**（278 实测）：B4 解析脚本在位、7 类输入文件在 Windows 同步副本齐全、产物曾生成（concept 269 / industry 111 / stock_to_hy 5,586 / zs_map 604）后消失。恢复障碍=脚本硬编码 Windows 路径。

| 步 | 内容 | 硬约束 |
|---|---|---|
| **1 改码** | `scripts/tdx_parse_b4_blocks.py` L27-28 硬编码 `T = Path(r"D:\new_tdx")`、`OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B4_blocks")` 改为**参数化**（argparse 或环境变量）：T=仓库外 Ubuntu 侧的 tdx 同步副本路径、OUT=仓库内 `data/tdx_parsed/B4_blocks` | **禁改解析逻辑**（只动路径来源）；改后脚本在 Ubuntu 可跑 |
| **2 重产** | 跑改码后脚本重产 B4_blocks（concept/industry/stock_to_hy/zs_map 四产物） | 产物落 `data/tdx_parsed/B4_blocks/`（仓库内 data/，不入 git）；行数与 278 历史量级对照（111/269/5586/604）异常须如实登记 |
| **3 回补** | 按 278 的 schema 映射草案回补 `stock_industry`（当前停 11-11）与 `zs_index` 关联更新 | **申万列（sw_industry_code/sw_l1/2/3，5,585 行）必须保留不动**——B4 产物无法供给申万列；tdx_l1/2/3 由 industry_tree(TDXNHY) 按 tdx_industry_code 前缀反查；INSERT 前写库快照走 `scripts/db_snapshot.py` |
| **4 门控** | **本单不含**——yaml `industry.refresh_enabled` 解除权属 PM，交付验收后由 PM 解除并记录 | DE 不得改 yaml |

## §二 前两次漏洞 → 本单针对性硬化

- 278 教训：schema 映射先确认再回补——**申万列保留**为死线（DS-DE-199 口径教训同源：禁引入第三套行业口径）
- 277 落地：写库前快照走 db_snapshot.py（AGENTS.md 硬规矩 3）

## §三 验收门槛

### §三-A 正向门槛
- [ ] 脚本参数化完成：Ubuntu 侧可跑（贴命令+输出），解析逻辑零改动（git diff 仅路径行）
- [ ] B4_blocks 四产物重产成功，行数与 278 历史量级对照（异常如实登记）
- [ ] stock_industry MAX(snapshot_date)=最新；**申万列 5,585 行前后逐列一致**（md5/行数/抽样对照）
- [ ] zs_index 关联更新（板块指数快照）；写库前后 md5 对照
- [ ] 取证 `data/dsde280/` 全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 回补后申万列被 B4 数据覆盖/改写 | 判 FAIL（死线） |
| R2 | 历史申万行被删除（只留新快照） | 判 FAIL（禁删历史） |
| R3 | 顺手改解析逻辑/改 yaml 门控 | 判 FAIL（本单禁项） |

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL。

## §五 执行约束

- ❌ **申万列保留为死线**；禁删历史行；禁改解析逻辑与 yaml
- ❌ 写库前快照走 db_snapshot.py；分钟库铁律不碰；19:30~21:30 主链窗禁重活，长回补分批续跑留痕

## §六 交付物与取证

- `交付-DS-DE-280-行业链路恢复-数据工程.md`（首行「# 交付：DS-DE-280」，三必答）
- 取证 `data/dsde280/`（路径参数化 diff、重产行数对照、申万列前后对照、md5）
- 台账取号：**回合 DE-290**（DE 段水位 DE-289 预留 279；落盘前 grep 自证）

## §七 零越权边界

- 白名单：`scripts/tdx_parse_b4_blocks.py`（仅路径行）、`data/fusiontrader.db`（stock_industry/zs_index）、`data/tdx_parsed/B4_blocks/`、`scripts/db_snapshot.py`（快照调用）、`data/dsde280/`
- 禁碰：申万列、stock_industry 既有行删除、yaml、其他脚本、src/、web/

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（写库变更，预取 **DS-QA-224**）→ 结案评审 → 结案 → git。**结案后 PM 解除 yaml 门控**（refresh_enabled: false→true，按映射草案确认后，台账记录）。

## §九 依据

- DS-DE-278 排查结论（可恢复：脚本+7 类输入齐全；改码=Windows 路径硬编码；申万列保留约束）
- 用户 2026-12-06 点名「行业链路恢复（278 后续）」

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）
### ② 预取编号：结案 **PM-1075**｜锁定 2026-12-06
### ③ 结案判据
- [ ] §三-A 五项全 ☑（含申万列死线）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-224）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | scripts/tdx_parse_b4_blocks.py | 修改（仅路径行） |
| 2 | 虚拟团队/流转/交付-DS-DE-280-*.md | 新增 |
> 边界声明：data/ 永不入 git；回补数据不产生 git 改动，仅交付件与脚本入库。

---

*PM 派单 · 2026-12-06 · DS-DE-280 · #577*
