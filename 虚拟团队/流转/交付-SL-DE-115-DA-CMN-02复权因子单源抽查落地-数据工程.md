# 交付 · SL-DE-115 · DA-CMN-02 复权因子 单源+定期外部抽查落地（数据工程）

> **单号**：SL-DE-115（策略线数据工程段，守门人派发）
> **执行依据**：`裁定-SL-205-复权流通市值归类方向变更-守门人.md` §二项1/§三 + 本单派单 §三
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 16:2x~16:3x
> **性质**：机制落地——探源前置 + 单源+定期外部抽查。**不重新裁定、不判 gate、不触 OOS**

---

## 一、任务 1 · 探源结论（前置）：**档位②——交易所官方无免费一手复权因子，维持 local_tdx 单源+抽查**

实测证据链（PM-326 两步先验：域名可达性 代理+直连对照 → 接口实测 → 联网核实业界惯例）：

| # | 探测 | 结果 |
|---|---|---|
| 1 | `www.sse.com.cn`（上交所主站） | 可达（200，走代理/直连均通） |
| 2 | `data.sse.com.cn` / `www.szse.cn` / `deepexi.szse.cn`（深交所全域） | **不可达**（000，本环境） |
| 3 | 上交所官网历史行情接口 `query.sse.com.cn/...getCommonSseResult.do` | **404**，官网无免费历史行情/因子 API |
| 4 | 上交所行情披露页 grep「复权/adj」 | 0 命中——官方页面不提供因子数值 |
| 5 | 联网核实 | ①深证信（深交所下属信息公司）量化服务确有「行情除复权因子」表，但为**付费商业服务**（API/云库/FTP 面向机构），本环境无凭证不可得，且商业服务≠交易所免费一手披露；②tushare/Nasdaq DY 等因子文档一致表明**复权因子系数据商按除权除息信息计算**（公式=除权参考价法连乘），交易所官方发布的是分红/送转/配股等除权除息客观信息 |

**结论（档位②）**：官方仅发布除权除息信息、因子为数据商计算 → 无法采官方一手因子，**主源维持 local_tdx**（source_tag=local_tdx，禁写 akshare 为 source 达成）。未预设官方一手存在，结论如实（探源报告 `data/slde115/probe/exchange_official_factor_probe.json`）。

## 二、任务 2 · 单源+定期外部抽查机制落地

### 2.1 主源确认
local_tdx（`stock_daily.adj_factor` 1,916,937 行非空锚点不变，mode=ro 只读）。

### 2.2 抽查机制（首跑实证后定稿）
- **抽检**：月度 ≥10 只、覆盖大/中/小盘。v1/v2 实跑 **12 只**（当期交易池 universe 2026-10-30 按流通市值升序三等分、各档等距取 4 只，**确定性选取非随机**，市值 as-of 2026-11-19）。
- **对比源选型（关键，两版迭代留痕）**：
  - v1 首跑用东财 `stock_zh_a_hist` hfq/raw 推导 → **12 只里 9 只误触 AUDIT**。取证甄别（`data/slde115/spotcheck/` v1 报告 + 三组 sina 复核）证明触发全是**备源 2 位小数量化噪声伪事件**（噪声中位 ~0.9% vs 阈值 0.1%），且 sz.002881 的真实小事件（跳变 1.002556）反被东财漏检——东财推导序列既造假阳性又漏真阳性，不具备触发判别力。
  - v2 定稿改用 **sina 精确除复权因子**（`stock_zh_a_daily` adjust=hfq-factor，15 位有效、稀疏除权日记录）为外部抽查源；东财推导降级为辅助参考列（如实标 `eastmoney_akshare_derived` 派生估算，不作触发）。
- **触发口径**（阈值 0.001 硬编码未放宽）：R1t 主源事件外部无佐证 / R1s 外部除权事件主源缺 / R2 共同事件跳变倍数差>0.1% → AUDIT 触发人工审核；日期±3 日容差吸收除权生效日打点差。
- **首跑 v2 结果**：**11 COMPARED / 1 AUDIT**（233×12=2,757 个共同交易日）——机制具备判别力、误报清零。
- **唯一 AUDIT 如实呈报**：sz.002975 2026-05-11（10 转 3 级别事件，tdx 跳变 1.30000000 vs sina 1.29836160，rel 0.126%>0.1%）——**转交人工复核事项**，建议复核方向：该股除权方案含配股/现金细节差异或 sina 连乘舍入，本会话不自行判真错。
- **as-of 无前视**：因子按除权日锚定，窗口=[2025-11-20, 2026-11-19]，无任何未来信息参与判定。

### 2.3 留痕目录（就绪）
```
data/slde115/
├── probe/exchange_official_factor_probe.json   # 探源证据链
├── akshare_cache/                               # 真实请求缓存（复用）
└── spotcheck/
    ├── spotcheck_20261120_162503.json           # v1（东财对比误报取证，保留）
    ├── spotcheck_v2_20261120_163235.json        # v2 定稿首跑（11+1）
    └── script_*.py                              # 留痕脚本副本
```
脚本：`scripts/slde115_adj_factor_spotcheck.py`（v1 取证版）、`scripts/slde115_spotcheck_v2.py`（定稿，月度可重复运行）。

### 2.4 台账 ruling 更新（仅 DA-CMN-02 idx1 一条）
- `ruling` 追加：SL-205/SL-DE-115 单源+定期抽查落地（探源档位②结论+机制+首跑 11/1 结果），**全文无「双源交叉验证通过」**（PM-088 断言核验通过）。
- `last_verified`→2026-11-20、`anchor.note` 补抽查凭证指针。
- 备份→diff→md5：`39c4fd25…`（SL-DE-111 后基线 `b397f0db…`）→ 改后 **`6ac94609e9fe7ef0e86881e4ff06ed10`**；断言 `changed_idx==[1]` 其余 58 条零改动；indent=1+CRLF 字节保真。留痕 `data/slde115/diff_ledger_slde115_*.json` + 备份。
- ⚠️ **口径差异如实上报**：SL-205 §二项1 方向表列 `admission→admitted（单源+抽查）`，但本单派单 §三任务2 执行项未含 admission 改动、§五禁改口径——为不自行扩权，**本单未改 admission（现仍 None）**，是否随裁定补落由 PM/守门人明确，一条消息即可确认。

## 三、验收对账（派单 §四逐项）

| # | 验收项 | 结果 |
|---|---|---|
| 1 | 探源结论明确附证据 | ✅ 档位②，probe 报告含 5 组实测+2 组联网核实 |
| 2 | 主源确认 | ✅ local_tdx（未升级——官方一手不存在） |
| 3 | 抽查脚本可运行（月抽≥10、>0.1% 触发） | ✅ v2 实跑 12 只，1 AUDIT 正确触发人工审核 |
| 4 | 留痕目录就绪 | ✅ `data/slde115/spotcheck/` |
| 5 | ruling 追加 SL-205/SL-DE-115、禁写双源通过 | ✅（admission 差异见 §2.4 上报） |
| 6 | 零越权 | ✅ 见下 |

## 四、边界声明

生产库全程 `mode=ro`（`fusiontrader.db` mtime 未变）；未写生产库业务表；未改 `src/`；未判 gate（仍 0/23）；未触 OOS；未起子代理；未创建/修改任何 `复核报告-*.md`（R11）；**全链路无 random/simulate**（抽查标的=市值分层等距确定性选取），数据不足如实 NOT_RUN（本次 0 例）；source_tag 如实三源分标（local_tdx / external_sina_hfq_factor / eastmoney_akshare_derived 派生估算）；未写「akshare 为 source」「双源交叉验证通过」；DS-DE-114 方向作废处置归 PM，本单未触碰其文件。

## 五、复跑取证

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① v2 首跑结论
$PY -c "import json;s=json.load(open('data/slde115/spotcheck/spotcheck_v2_20261120_163235.json',encoding='utf-8'));print(s['summary'])"
# ② 唯一 AUDIT 明细
$PY -c "import json;e=json.load(open('data/slde115/spotcheck/spotcheck_v2_20261120_163235.json',encoding='utf-8'))['per_code']['sz.002975'];print(e['audit_items'])"
# ③ 台账仅 idx1 变化+无禁写字样
$PY -c "import json;b=json.load(open('data/slde115/资产台账_backup_slde115_20261120_163355.json',encoding='utf-8'));a=json.load(open('data/底座-数据资产台账.json',encoding='utf-8'));print([i for i in range(59) if json.dumps(b['assets'][i],sort_keys=True)!=json.dumps(a['assets'][i],sort_keys=True)]);print('双源交叉验证通过' not in json.dumps(a,ensure_ascii=False))"
# ④ 月度复跑（新窗口重算）
$PY scripts/slde115_spotcheck_v2.py
```

## 六、依据链

`派单-SL-DE-115` §三/§四/§五；`裁定-SL-205` §二项1/§三；`data/slde114/diagnosis_noise.json`（东财噪声证据，只读引用）；v1 首跑误报取证+三组 sina 复核（本报告 §2.2）；PM-326 两步先验；PM-088；`01-红线与约束.md` R1/R5/R7/R11；DS-DE-008 备份→diff→md5 范式。

---

*数据工程（独立执行会话）· 2026-11-20 16:3x · SL-DE-115 交付 · 台账 DE-130*
