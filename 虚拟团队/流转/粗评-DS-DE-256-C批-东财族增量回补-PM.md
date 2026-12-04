# 粗评：DS-DE-256 · C 批（东财族增量回补 + share_capital 特别件）

- 产出方：PM（项目经理·兼产品）
- 粗评对象：`交付-DS-DE-256-C批-东财族增量回补-数据工程.md`（2026-12-02 20:25）
- 台账回合：DE-269
- **本件为「PM 自查，非独立复核」**：PM 独立复算，不采信为独立结论；独立复核按 R11 派测试/质量会话执行。

## 一、受理检查（只查流程合规，不判对错）

| 项 | 结果 |
|---|---|
| 交付件首行 | ✅「# 交付：DS-DE-256 · C 批（东财族 7 表增量回补 + share_capital 特别件）」——非拷贝派单 |
| 三必答 | ✅ 口径声明/指标来源声明/未成交记录 三项齐全 |
| 取证目录 | ✅ `data/dsde256/` C 批追加 7 件，wc -c 全部非零；A/B 批文件未被覆盖 |
| mtime 时序 | ✅ 交付件 12-02 20:25 > 派单 12-02 12:30 |

## 二、PM 独立复算（只读连库 mode=ro，不写库）

| # | 验证项 | 交付声明 | PM 复算实测 | 结论 |
|---|---|---|---|---|
| E1 | stock_dzjy_detail | 219,480 / max 2026-12-02 | `count=219480, max=2026-12-02` | ✅ |
| E2 | stock_gdhq_change | 71,440 / max 2026-12-01 | `count=71440, max=2026-12-01` | ✅ |
| E3 | macro_indicator bond 10Y | 5,131 / max as_of 2026-12-02 | `bond max(as_of)=2026-12-02, as_of>11-18 行数=10` | ✅ |
| E4 | stock_yjyg_report | 105,256 / max 2026-12-02 | `count=105256, max=2026-12-02` | ✅ |
| E5 | stock_yjkb_report | 34,916 / max 2026-11-06（无新增如实 0） | `count=34916, max=2026-11-06` | ✅ |
| E6 | stock_consensus_eps | 120 / max 2026-11-19（no-PK 阻塞不写） | `count=120, max=2026-11-19` | ✅ 阻塞如实登记 |
| E7 | share_capital | 205,774 / max 2026-11-11（RED 改判 GREEN，不写库） | `count=205774, max=2026-11-11` | ✅ 改判依据成立 |
| E8 | universe_snapshot | 不写库（策略线派生） | `count=1129188` 未变 | ✅ |
| E9 | 完整性 guard | `--quiet` EXIT=0 | `EXIT=0` | ✅ |
| E10 | md5（checkpoint 后） | 6911297e→9d341f23 | `md5sum=9d341f23`（checkpoint 后实测一致） | ✅ |

## 三、如实登记项（PM 认可，不构成 FAIL）

| 项 | 内容 | PM 判定 |
|---|---|---|
| stock_consensus_eps no-PK 阻塞 | 113/120 值已变但表无唯一约束，§二.3 禁 ALTER，不写 | ✅ 如实登记，待 PM/架构裁定补约束后回补 |
| gdhq 456 票接口空响应 | akshare 1.20.45 缺陷（KeyError），如实记录未回补 | ✅ 如实登记，完整性风险待确认 |
| share_capital RED 改判 GREEN | 双源季频·变动才写，11-11 后无新披露属正常 | ✅ 改判依据成立（cover_end=max 一致） |
| yjkb 无新增快报 | Q3 期仅 12 家，0 行如实登记 | ✅ 正常非停更 |
| CPI/PMI 11 月未公布 | 约 12-09 发布，月频管线自然刷新 | ✅ 非本单范围 |
| bond 换 bond_china_yield | bond_zh_us_rate 已移除，同口径 chinabond_10y | ✅ 口径透明，非造数 |

## 四、粗评结论

**PASS**。C 批 4 表增量回补（dzjy +509 / gdhq +174 / macro bond +10 / yjyg +3），PM 独立复算零偏差；guard EXIT=0；md5 checkpoint 后实测一致；6 项如实登记（no-PK 阻塞/456 票空响应/RED 改判/无新增快报/未公布/换源）均透明合规，不构成 FAIL。

**R11 判定（公共条款§四）**：本批有写库变更（4 表增量写入，生产库 md5 变化）→ **必派独立复核**。取 **DS-QA-182**（QA-181 已被 DE-242 占用，+1）。

*PM 自查，非独立复核 · 2026-12-03 · PM-924*
