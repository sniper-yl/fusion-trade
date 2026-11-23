# 派单 · SL-DEV-020 · 2 过线因子 h5 短线口径复验（策略线·开发）

> **发单**：守门人 | **日期**：2026-11-15 | **台账回合**：SL-076
> **性质**：Step 3b 持有期口径复验（正式检验，计入 R6）；只读原型、不判 gate、不触样本外、不改注册表状态
> **背景**：SL-DEV-019 在 h20 口径下 2/20 过线（`alpha158_price_0_vwap` |ICIR|=0.6375、`alpha158_rolling_10_corr` |ICIR|=0.6339）；项目系统目标为短线，**h20 达标 ≠ 短线可用**，须验 h5 口径下信号是否存续。用户 2026-11-15 18:00 拍板采纳。

---

## 一、候选与选择依据（如实登记，防 data-snooping）

- **候选 2 个**：`alpha158_price_0_vwap`、`alpha158_rolling_10_corr`（固定，不增不减）
- **选择依据如实登记**：按 SL-DEV-019 正式检验入围结果选出（20 个白名单因子中 |ICIR|>0.5 的 2 个）。
- **⚠️ 多重校正家族分母 = 20（非 2）**：本对候选系从白名单 20 个已测因子中按结果选出，选择本身消耗了挑选自由度——Bonferroni 分母按 **20** 计（α=0.0025），**禁止按 2 计**（`Harvey-Liu-Zhu 2016` 多重检验折扣；SL-EXPLORE 锁条同精神）。此口径写入 trials_ledger 锁定，不得事后改宽。
- **检验格数消耗**：+2 格（2 因子 × h5 单格）；族实验 +1。

## 二、执行要求

### （一）环境隔离（同 019 纪律）
1. 全部产物落 `data/sl-dev020/`（独立路径，不与 013~019/sl-explore 共用面板）。
2. 复用 019 的实现链路（官方 `src.factors.preprocess.preprocess(joint_neutralize=True, fail-closed)` + `validation.cross_sectional_ic_one_period(min_n=30)`），连接 mode=ro；vwap 由 amount/volume 派生（与 019 登记口径 2 一致）。

### （二）口径锁定（trials_ledger.json 须在首次读库前落盘 + md5 存证）
- universe：`research_universe_v1` 严格池（同 019，build_strict_pool 同实现、月度再平衡、不∩两融）
- freq：daily 逐日截面 T，T+1 收盘建仓
- **horizon：h5 ＝ reb 后第 5 个交易日复权收盘 / reb 复权收盘 − 1**（与 013~019 的 h20 唯一差异；其余口径全部逐字一致）
- as_of_max：2026-11-06（OOS 封存，断言在位）
- 入围线：|ICIR|>0.5 且 |t|>2（同 013/019，仅原型标记）
- Bonferroni 分母 20（见 §一）；20→2 的家族说明写入 significance 段
- r6_ledger：`trial_cells_before` 读 SL-DEV-019 末值（120）、after=122；`experiments_before`=11、after=12；basis 注明「PM-236 口径链，016/017 并存口径仍待 PM 裁定」

### （三）执行与取证（沿用 019 门禁）
1. 事前锁定 + md5 存证（M1）
2. 前指纹（M2 基线；表数按实测全表，不预设 28/33）
3. 全量重跑 2 因子 h5 前瞻收益 + IC/t/p/单调性(5 分位)/换手率
4. 后指纹 + 注册表 md5 复测（M3：registry 185 行、2 因子仍 draft）
5. 结果 20→2 全列（M5 失败期计数独立可验）
6. **与 h20 对照（分析项，非验收线）**：交付件并列两因子 h20（019 值引用）vs h5（本单实测）对比表，判定口径迁移方向；如 h5 衰减 >50%，如实登记「短线不可用、信号属月度节奏」（引用 McLean-Pontiff 衰减惯例作参照，不作结论依据）

### （四）产出清单
- `data/sl-dev020/trials_ledger.json` + `.md5`
- `data/sl-dev020/fingerprint_before.json` / `fingerprint_after.json`
- `data/sl-dev020/h5_results.json`（2 因子全字段：ic/rankic/icir/t/p/单调性/换手率/n_valid/failure_detail + h20 对照段）
- `data/sl-dev020/h5_summary.csv`
- `data/sl-dev020/run.log` + 重跑脚本
- `交付-SL-DEV-020-2过线因子h5口径复验-开发.md`（首屏局限声明：外部因子族结论仅供参考、不构成策略有效性/gate1/预注册；h5 结论无论过线与否均不改变注册表状态）

## 三、门禁 M1~M5（同 019 语义）
M1 锁定早于任何输出 / M2 指纹 changed=[]（并发写库进程如存活须快照归因）/ M3 registry 未变 / M4 全部日期 ≤2026-11-06 / M5 失败期计数独立可验。

## 四、边界
只读生产库；不改注册表（2 因子仍 draft）；不判 gate；不发预注册；不据结果替换白名单成员（R2）；独立复核由真独立测试/质量会话 SL-QA-020 产出（R11），开发不代写。

## 五、提示词
📌 提示词见会话正文，本文件只留占位注记（PM-225 防再犯硬条款）。

---

*派单 · 策略线守门人 · 2026-11-15 18:0x*
