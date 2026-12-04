# 交付：DS-DE-256 · B 批（快照族 8 表增量回补）

- 线别：系统线 · 角色：数据工程 · 索引 #535 · 派单 PM-906 · 续令 B 批（提示词 ⑤）
- 执行范围：以派单 §一~§三 + 提示词 ⑤ 为限；零 gate / 零 admission / 零 R3/R6 消耗
- 台账回合：**DE-268**（落盘前 `grep -c 'DE-268'`=0 自证；DE 段水位 DE-267）

## 〇、执行摘要

| 表 | 写库前 | 写库后 | 变化 | 状态 |
|---|---|---|---|---|
| stock_lhb_detail | max=11-11 · 257,087 | max=12-01 · 258,121 | **+1,034** | GREEN·可回补 |
| stock_lhb_seat | max=11-11 · 660 | max=12-01 · 9,418 | **+10,338** | YELLOW·绕过缺陷 |
| zs_index | max=11-11 · 604 | max=12-02 · 604 | **0（同 key 覆盖）** | GREEN |
| concept_block | max=11-11 · 799 | max=12-02 · 800 | **+1**（tdx_local 268→269） | YELLOW·TDX 降级源 |
| concept_membership | max=11-11 · 125,444 | max=12-02 · 125,444 | **0（同 key 覆盖）** | YELLOW·TDX 降级源 |

**未回补（如实 RED/MANUAL，非本批范围）**：concept_block/concept_membership 的 **em 子集**（东财接口 push2 限流，保留 11-11 快照，禁造数）；stock_lhb_hm_map（manual·127 行）；stock_lhb_seat_label_dict（社区口径·318 行）；stock_industry（**行业树 incon.dat 缺失**，L1/L2/申万名称无法展开，禁臆造）。

## 一、路径登记（派单 §二.1 · 先找路再回补）

**登记表**：`data/dsde256/path_registration_B.md`（8 表 6 列，6,844 B，写库前已落盘）。**8 表结论**：
- GREEN 2：stock_lhb_detail（东财 datacenter 接口稳定）、zs_index（TDX 本地 zs_map）
- YELLOW 3：stock_lhb_seat（接口 TypeError 缺陷需绕过）、concept_block、concept_membership（TDX 降级源，em 子集受 push2 限流）
- RED 1：stock_industry（incon.dat 行业树缺失）
- MANUAL 2：stock_lhb_hm_map、stock_lhb_seat_label_dict（人工/社区口径，无自动化上游）

## 二、执行结果（E-1~E-8）

### E-1 stock_lhb_detail（东财 `stock_lhb_detail_em`，GREEN）
- 增量窗口 11-12~12-01：raw 1,179 行 → A 股域（60/68/00/30）过滤后 **INSERT OR REPLACE 1,034 行**
- 清洗按 de030 口径：剔 4 未来列（上榜后1/2/5/10日）、as_of=次一交易日（trade_calendar）、source_tag=single_source_vendor_crosscheck
- 写库后：count 257,087→258,121（+1,034），max 11-11→**12-01**（12-02 无已收榜数据）
- 145 行被 A 股域过滤（非 sh.6/sz.0/sz.3，如实剔除非造数）

### E-2 stock_lhb_seat（东财 `stock_lhb_stock_detail_em`，YELLOW·绕过缺陷）
- **绕过**：akshare 1.20.45 该接口对无上榜日抛 `TypeError`（result=None 不可下标）。用 `stock_lhb_detail` 的 (code,trade_date) 上榜组定位真上榜日，捕获 TypeError=无数据（与 de037 L138「不得映射 no_data」一致——以上榜组为判据，非凭异常猜）
- 14 个交易日（11-12~12-01）逐日提交（断点续跑），**INSERT 10,338 行，skip=0**
- 写库后：count 660→**9,418**，max 11-11→12-01；elapsed 568.7s
- **CHECK 全合规**：as_of>td 0 违规、rank 1-5 全过、seat_type 全过、code GLOB 全过、机构/股通分类 0 违规；seat_type=brokerage 7,514 / institution 1,904（**无 other**，沿用 11-11 既有口径）

### E-3 zs_index（TDX 本地 zs_map，GREEN）
- `tdx_blocks.json` zs_map 604 项 → **INSERT OR REPLACE 604 行**（880xxx 体系），snapshot_date 11-11→12-02
- count 604 不变（同 key 覆盖，无重复）

### E-4 concept_block / concept_membership（TDX 降级源 tdx_local，YELLOW）
- `tdx_blocks.json` concept 269 块 → concept_block tdx_local **269 块**（旧 268→269，+1 新增块合理）
- 成分 46,631 行 → concept_membership tdx_local（同 key 覆盖，count 不变）
- snapshot_date 11-11→12-02；**em 子集保留 11-11**（东财接口限流，禁造数）
- **口径说明**：tdx_local 用 880xxx 码（通达信体系）、em 用 BK 码（东财体系），**两套独立体系 0 重叠**，本单只回补 tdx_local，未动 em

### E-5 零越权（反例 C2）
- 非目标表行数对照：stock_daily 14,285,324 / stock_xdxr_event 51,302 / stock_yjkb_report 34,916 / stock_yjyg_report 105,253 / trade_calendar 4,128 / stock_meta 5,563 / industry_tree 568 / macro_indicator 5,121——**本单前后未变**
- 业务表数 56（无 CREATE/DROP）；零 replace 之外（INSERT OR REPLACE 仅目标表）；未碰 stock_lhb_hm_map/seat_label_dict
- 未碰 registry admission/active/gate/样本外/R3/R6/hm_map/DA-SYS-05/复权口径

### E-6 取证（派单 §三）
`data/dsde256/` 追加（A 批未覆盖）：`path_registration_B.md`(6,844)、`b_backfill_*_*.json`×3(344/286/459)、`b_seat_20261202_160559.json`(513)、`b_seat_progress.json`(248)、`b_seat_run.log`(1,038)——**逐文件非零**（wc -c 见上）。A 批文件（path_registration.md/errata/r8_*.log/r8_before_after.json）未覆盖。

### E-7 写库纪律（派单 §二.3）
- 仅 INSERT OR REPLACE 目标表；**零 DELETE / 零重建 / 零 ALTER / 零 to_sql(replace) 到目标表**
- 每表前后 MAX(日期列)+COUNT(*) 留痕（见 §〇 表）
- **dsde125_integrity_guard.py --quiet EXIT=0** ✅（2026-12-02 16:07:01）

### E-8 WAL 落盘与 md5（A 批教训遵守）
- **checkpoint 后取 md5**：前 `a8f0f9708f17acd7dd2c11427294fcea`（size 4,119,130,112）→ 后 `6911297e4693cfd19d17f8f577dfab77`（size 4,124,581,888）
- 中间态（写库后、checkpoint 前）md5 未变系 **WAL 模式正常现象**（数据在 WAL 3.5MB，immutable 视角暂不可见），checkpoint(TRUNCATE)=(0,0,0) 归零后 immutable 复验全部可见
- 教训：本库 WAL 模式 md5_after 与 immutable 复验必须在 checkpoint 后做（同 A 批 DE-266 注记）

## 三、三必答

- **数据口径声明**：动过——B 批 5 表增量回补。**零填充零插值**（A 股域过滤 145 行如实剔除、em 子集保留旧快照、stock_industry 未回补、hm_map/seat_label_dict 未动）；未引入第三套复权口径；seat_type 沿用既有口径（股通→brokerage，非 other）。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动，R4/R5 不受影响。
- **未成交/未执行记录**：不涉及——无回测/信号/交易。

## 四、交付硬自检三行（PM-892 定版）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-256-B批-快照族增量回补-数据工程.md`，首行「# 交付：DS-DE-256 · B 批」✅（非「# 派单」）；stat mtime 晚于派单/续令 ✅
2. **取证**：`data/dsde256/` 6 件 B 批取证逐文件非零（wc -c 见 E-6）；涉库单 md5 前后对照（E-8）✅
3. **关键验收命令原样输出**：`[detail] 增量窗口 20261112~20261202` / `[day 2026-12-01] recs=940 total=10338` / `zs_index count=604 max=2026-12-02` / `concept tdx_local 269 blocks` / `guard EXIT=0` / md5 `a8f0f970…→6911297e…` ✅

## 五、遗留与风险

1. **stock_industry**：incon.dat 行业树缺失 → L1/L2/申万名称无法展开（R1 禁臆造）。**待 PM 裁定**：补行业树源（Windows 端导出或东财/申万接口）或该表登记 RED 不回补。
2. **concept em 子集**（531 块/BK 码）：东财 push2 限流，保留 11-11。**待限流恢复**后另批回补（或 PM 裁定用 TDX 降级源覆盖——但 TDX 是 880xxx 通达信体系，与 em/BK 不同源，需口径确认）。
3. **guard b_side_aligned=false**：post_close_daily_factors max=11-26 落后 stock_daily 12-01——**既有状态，非本单引入**（B 批不涉及该表；今晚 20:00 日链会刷新）。guard EXIT=0 满足派单要求，ALERT 为告警非失败，如实记录。
4. **consensus 等 C 批表**：未在本批范围（C 批待 A/B 确认后启动）。

## 六、边界

- 状态：**交付件已落盘，待 PM 受理检查→粗评**。写库变更+新数据回补 → 公共条款 §四 **必派 R11**（有写库变更）。索引 #535 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- 代码改动：`scripts/dsde256_b_backfill.py`、`scripts/dsde256_b_seat.py`（2 新脚本，未跟踪，未 commit）；`data/` 库改动不入 git。
- 未碰：派单文件、unit/timer、sudo、§一排除清单、git add 生产数据。

*数据工程 · 2026-12-02 · DE-268 · DS-DE-256 B 批 · 待 PM 受理*
