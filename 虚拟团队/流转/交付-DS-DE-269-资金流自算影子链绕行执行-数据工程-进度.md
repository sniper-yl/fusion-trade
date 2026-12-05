# 交付 · DS-DE-269（绕行执行）· 通达信分笔自算影子链三件套 + 对拍验证 + 升源建议书前置 · 数据工程

- 日期：2026-12-05
- 承接：PM 裁定「转 Windows 绕行」（DE-278 停报后路线 A 落地）；台账回合 DE-279
- 交付件路径：`虚拟团队/流转/交付-DS-DE-269-…-BLOCKED.md`（停报版）+ 本绕行执行件（进度版）

## §一、结论（先说）

**80 现网 TDX TCP 通道被网络层拦截（DE-278 四组证据：51+ 台握手通、业务拒答），按 PM 裁定转 Windows 出口绕行。DE 已完成影子链「三件套」可复用脚本（Windows 抓取 + DE 入库 + 对拍），universe CSV 已导出（5224 票）。**

**当前卡点 = 待 Windows 出口机器实际跑通抓取**（三件套本身已就绪，缺的是「在 Windows 出口实跑一次」这一动作 + 回传 CSV）。DE 不擅自重启 80 现网通道（已证不通）。

## §二、三件套（均已落 scripts/，语法校验通过）

| 脚本 | 侧 | 作用 | 关键设计 |
|---|---|---|---|
| `scripts/tdx_shadow_fetch.py` | Windows | 读 universe CSV × 连续 10 交易日，pytdx `get_history_transaction_data` 拉历史分笔 → 四档自算 → 产 CSV 回传 | 多服务器轮换池（单台拒答自动切下一台）；分块拉全量；**pytdx 支持历史分笔（date 参数），10 日数据一次拉全，无需分 10 天累积** |
| `scripts/tdx_shadow_ingest.py` | 80 | 回传 CSV → 影子表 `stock_l4_fund_flow_tdx_self`（source=tdx_self，与正式表同构） | 正式表 md5 前后自证零改动；幂等 upsert；空值置 NULL（R1） |
| `scripts/tdx_shadow_xcheck.py` | 80 | 影子表 tdx_self vs 新浪 MoneyFlow.ssl_qsfx_lscjfb（80 直连可用）逐票逐日对拍 | 三指标：符号一致率 / 量级中位比值 / 分档误差（档位仅登记，060 裁定档位禁跨源对拍） |

### 四档自算口径（派单要求「显式声明」，待 PM 终审）

| 项 | 规则 |
|---|---|
| 单笔成交额 | `amount = tick.price × tick.vol`（pytdx 分笔 price 已是 100 倍还原价） |
| 主动性 | `buyorsell=1`(主动买→流入) / `0`(主动卖→流出) / `2`(中性→不计，R1 不臆测方向) |
| 超大单 | `amount ≥ 100 万元` |
| 大单 | `20 万 ≤ amount < 100 万` |
| 中单 | `4 万 ≤ amount < 20 万` |
| 小单 | `amount < 4 万` |
| 各档净额 | Σ(主动买成交额) − Σ(主动卖成交额)，同档 |
| 主力净额 | `main = 超大单净额 + 大单净额`（**060 裁定恒等式**） |
| 占比 | 各档净额 / 当日总成交额 × 100 |

**档位阈值（100/20/4 万）为业界通用值，DE 定为初值，升源前须 PM 终审**（不同阈值对四档划分影响大，属口径裁定，DE 不擅自定死）。

### close/pct_chg 口径注记（R1 如实）

通达信分笔**无昨收字段** → `pct_chg` 置 NULL（不造数）；`close` = 当日最后一笔成交价（实证）。若对拍/策略需 pct_chg，DE 建议另从日线源补昨收，但**影子表不自算昨收**（避免造数）。

## §三、回传契约（Windows → 80）

1. Windows 装 `pip install pytdx`（与 80 .venv 同款 1.72）。
2. 拷 `scripts/tdx_shadow_fetch.py` + `data/dsde269/universe_fundflow_20261205.csv` 到 Windows。
3. 跑：`python tdx_shadow_fetch.py --universe universe_fundflow_20261205.csv --dates 20261130,20261201,20261202,...(连续10日) --out tdx_l4_self_*.csv`
   - 对拍抽样可加 `--sample 60`（≥50 票）。
   - 可选 `--host-file <本机 TDX newhost.lst>` 用客户端地址簿。
4. 脚本末尾自检：失败率 >10% 告警（勿入库残数）。
5. 回传 CSV 到 80 `data/dsde269/`。
6. DE 入库：`.venv/bin/python scripts/tdx_shadow_ingest.py --csv data/dsde269/tdx_l4_self_*.csv`
7. 对拍：`.venv/bin/python scripts/tdx_shadow_xcheck.py --codes ... --dates ... --out data/dsde269/xcheck_sina.json`

## §四、升源判据（派单 §一 阶段二，DE 照执行）

- 符号一致率 ≥90%
- 量级中位比值落 0.7~1.4
- 连续 10 交易日无中断
- **不达标如实不升**（R7-3，沿用）

## §五、指标来源声明

| 类 | 清单 |
|---|---|
| 新增脚本 | `scripts/tdx_shadow_fetch.py` / `tdx_shadow_ingest.py` / `tdx_shadow_xcheck.py` |
| 新增取证 | `data/dsde269/universe_fundflow_20261205.csv`（5224 票）；回传后 `tdx_l4_self_*.csv`、`xcheck_sina.json` |
| 新增表 | `stock_l4_fund_flow_tdx_self`（影子表，入库时自动建） |
| 改动正式表 | **零**（`stock_l4_fund_flow_eastmoney` 不触碰，入库脚本 md5 前后自证） |
| 策略线引用 | 影子表零引用（src/factors、src/selection 不碰） |

## §六、未成交 / 待办（R1 如实）

1. **Windows 出口实跑未发生**——三件套就绪但需 Windows 机器执行抓取并回传 CSV（DE 无法代跑 Windows 侧）。
2. **对拍/升源建议书未出**——依赖 ①（回传 CSV）+ 影子表入库 + 10 日对拍，均未启动。
3. **档位阈值待 PM 终审**（100/20/4 万初值）。
4. **pct_chg 置 NULL 口径**：如策略需，建议另派「影子表补昨收/涨跌幅」小单，不在本单造数。

## §七、建议 PM 动作

- 指定 Windows 出口机器跑 §三 回传契约步骤 1–5（对拍抽样 60 票即可，全市场 5224 票可留待升源后日更）。
- 终审 §二 四档阈值（或改定）。
- 回传 CSV 到 80 后，DE 续跑入库 + 对拍 + 出升源建议书（第 10 交易日交付）。
