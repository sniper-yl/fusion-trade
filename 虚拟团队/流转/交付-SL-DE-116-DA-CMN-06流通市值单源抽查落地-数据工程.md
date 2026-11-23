# 交付 · SL-DE-116 · DA-CMN-06 流通市值 东财单源+定期外部抽查落地（数据工程）

> **单号**：SL-DE-116（策略线数据工程段，守门人派发）
> **执行依据**：`裁定-SL-205` §二项2/§三 + 本单派单 §三；替代原三源校验方案（DS-DE-111 三源在途处置归 PM，本单未触碰）
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 16:3x~16:4x
> **性质**：机制落地——不重新裁定、不判 gate、不触 OOS

---

## 一、主源确认（source_tag 如实，不冒充）

`daily_market_cap`（14,201,969 行 / 2026-11-19 最新）实测混合标记构成：

| source_tag | 行数 | 区间 | 实际来源 |
|---|---|---|---|
| akshare+tdx | 13,486,834 | 2010-01-04~2026-11-06 | akshare 股本（底层东财）× 通达信 close |
| em_gbjg_rebuilt | 668,188 | 2010-01-04~2026-10-27 | 东财 F10 股本结构重建 |
| akshare+tdx_incr | 46,947 | 2026-11-09~2026-11-19 | 增量补齐（SL-DE-108） |

**结论**：股本侧主源=东财（akshare 底层即东财 + em_gbjg 直取东财），与 SL-205「东财单源」定性一致；但整表市值=东财股本×通达信 close，属派生——台账 `source` 字段**保持 derived 不动**（写「东财」反而失真；归类定标权属守门人，本单不越权改 source/admission，混合 tag 构成如实写入 ruling 备查）。

## 二、外部抽查源探源（源选型偏离，如实上报）

派单指定「同花顺/Wind」，实测均不可得（证据 `data/slde116/probe/external_source_probe.json`）：

| 候选源 | 实测 | 可用性 |
|---|---|---|
| 同花顺 basic/data.10jqka.com.cn | **403 反爬** | ✗ |
| Wind | 官网 200，数据需付费终端凭证 | ✗（无凭证） |
| **腾讯财经 qt.gtimg.cn** | **200（代理/直连均通），带快照时间戳** | ✓ 采用 |

**外部抽查源定为腾讯财经**（source_tag=external_tencent_quote），未冒充同花顺/Wind；口径可比性预验证：4 只跨档标的两边各自反推流通股本 rel<0.0001。此偏离若需回到裁定指定源，提请守门人/PM 定夺。

## 三、抽查机制与首跑结果

### 3.1 口径设计（关键，避免机制无效）
抽查=**流通股本一致性**对比（两边各自 `流通市值÷现价` 反推股本后比 rel），而非直接比市值。依据：本地 as-of=11-19 收盘、腾讯=11-20 盘中实时价，直接比市值混入 1.5%~7.3% 价格日差噪声（预验证实测），100% 触发=零判别力（DS-DE-114 同型教训）；拆出股本后只暴露「限售/质押扣除口径差异」这一本资产真实风险。**阈值 0.001 硬编码未放宽。**
抽检：当期交易池（universe 2026-10-30）按流通市值升序三等分、各档等距取 4 只＝**12 只覆盖大/中/小盘**（确定性选取非随机，无 random/simulate）。

### 3.2 首跑结果（`data/slde116/spotcheck/spotcheck_20261120_164008.json`）
**12 只 = 10 COMPARED / 2 AUDIT / 0 NOT_RUN / 0 ERROR**

| 触发标的 | 本地流通股本 | 腾讯 | rel | 取证甄别（不判对错，转人工复核） |
|---|---|---|---|---|
| sz.002881 | 2.2387 亿（三日稳定） | 1.836 亿 | **18.0%** | 腾讯流通市值 61.76 亿<总市值 103.12 亿（视为有 40% 限售），本地市值=流通市值口径两者股本差 0.4 亿股——典型限售扣除口径分歧 |
| sh.688237 | 0.8968 亿 | 0.900 亿 | 0.31% | 腾讯流通=总市值（视为全流通），本地扣 ~0.3%——科创板战配/网下限售口径小分歧 |

两只均为**口径差异真实信号非噪声误报**（其余 10 只 rel≤0.00013 干净），机制判别力实证成立。人工复核建议方向：对照巨潮/公司限售股解禁公告核实哪侧扣除正确；本会话不自行裁决。

### 3.3 留痕目录就绪
```
data/slde116/
├── probe/external_source_probe.json        # 源探源证据
└── spotcheck/
    ├── spotcheck_20261120_164008.json      # 首跑报告
    └── script_20261120_164008.py           # 留痕脚本副本（月度可复跑）
```
脚本：`scripts/slde116_mktcap_spotcheck.py`。

## 四、台账 DA-CMN-06（idx5）ruling 落库

- ruling 追加 SL-205/SL-DE-116（主源混合 tag 如实 + 源偏离 + 股本一致性口径 + 首跑 10/2 + 非双源互验声明）；`last_verified`→2026-11-20；`anchor.note` 补抽查凭证指针。
- **未改**：source（保持 derived）、admission（仍 None，SL-205 方向表 admitted 未在派单执行项列明——同 SL-DE-115 上报口径，待守门人/PM 确认）、status/health（ok/ok）。
- 备份→diff→md5：`data/slde116/资产台账_backup_slde116_20261120_164142.json`（md5=改前 `6ac94609…`）→ 改后 **`a8b14b5c6531db0a91f9e16f6648ce18`**；断言 `changed_idx==[5]` 其余 58 条零改动；indent=1+CRLF 字节保真；全文无「双源交叉验证通过」（断言核验）。
- 注：idx5 `anchor.expected` 仍为 13,263,075（11-18 基线行数），实测现表 14,201,969 行含增量——锚点刷新属 verify_method=db_fingerprint 流程，非本单授权项，如实上报不擅改。

## 五、验收对账（派单 §四）

| # | 验收项 | 结果 |
|---|---|---|
| 1 | 主源确认（东财，source_tag 如实） | ✅ 股本侧东财实证；混合 tag 如实报告不冒充 |
| 2 | 抽查脚本可运行（月抽≥10、>0.1% 触发） | ✅ 12 只首跑、2 AUDIT 正确触发 |
| 3 | 留痕目录就绪 | ✅ `data/slde116/spotcheck/` |
| 4 | ruling 追加 SL-205/SL-DE-116、禁写双源通过 | ✅（admission 差异上报） |
| 5 | 零越权 | ✅ 见下 |

## 六、边界声明

生产库全程 `mode=ro`（mtime 未变）；未写业务表（daily_market_cap 未重建未动数）；未改 `src/`；未判 gate（仍 0/23）；未触 OOS；未起子代理；未创建/修改 `复核报告-*.md`（R11）；全链路无 random/simulate；取数失败如实 ERROR/pending（本次 0 例）；未写「双源交叉验证通过」；三源校验方案未预设仍需做；自建流通股本未启动（SL-205 §五范围外）；DS-DE-111 三源在途处置归 PM 未触碰。

## 七、复跑取证

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① 首跑 summary
$PY -c "import json;s=json.load(open('data/slde116/spotcheck/spotcheck_20261120_164008.json',encoding='utf-8'));print(s['summary'])"
# ② 2 例 AUDIT 明细
$PY -c "import json;e=json.load(open('data/slde116/spotcheck/spotcheck_20261120_164008.json',encoding='utf-8'))['per_code'];print({k:(v['status'],v.get('rel_diff')) for k,v in e.items() if v['status']=='AUDIT'})"
# ③ 台账仅 idx5 变化
$PY -c "import json;b=json.load(open('data/slde116/资产台账_backup_slde116_20261120_164142.json',encoding='utf-8'));a=json.load(open('data/底座-数据资产台账.json',encoding='utf-8'));print([i for i in range(59) if json.dumps(b['assets'][i],sort_keys=True)!=json.dumps(a['assets'][i],sort_keys=True)])"
# ④ 月度复跑
$PY scripts/slde116_mktcap_spotcheck.py
```

## 八、依据链

`派单-SL-DE-116` §三/§四/§五；`裁定-SL-205` §二项2/§三/§五.2；`data/slde116/probe/external_source_probe.json`（源探源实测）；首跑报告；DS-DE-114 噪声教训（只读参考）；PM-088/PM-326；`01-红线与约束.md` R1/R5/R7/R11；DS-DE-008 备份→diff→md5 范式。

---

*数据工程（独立执行会话）· 2026-11-20 16:4x · SL-DE-116 交付 · 台账 DE-131*
