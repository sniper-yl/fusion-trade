# 粗评 DS-DE-231 · selection/signals 停更修复（PM 自查，非独立复核）

> **单号**：DS-DE-231（索引 #490）
> **对应交付**：`交付-DS-DE-231-selection-signals停更修复-数据工程.md`（DE-232，14:1x）
> **粗评时间**：2026-11-30 14:2x
> **粗评人**：PM（系统线 · 兼产品）

---

## 一、受理检查确认（第一道，不判对错）

- ✅ 流程合规：派单 PM-786 → 交付 DE-232 落盘、三必答齐全
- ✅ 交付件齐全：交付文档 + `data/dsde231/` 取证完整（pipeline_*.json + skip_*.json + orchestrate_v2.log + systemd_units/）
- ✅ 三必答在位：数据口径声明（pipeline 真实计算，非造数；adj_factor NULL 票预过滤）、指标来源声明（未碰 indicators/）、未成交记录（不涉交易）

---

## 二、PM 独立实测（不采信交付件自述）

| # | 检查项 | 命令/方法 | 实测 | 判定 |
|---|--------|-----------|------|------|
| 1 | selection_results 行数 | `SELECT COUNT(*) FROM selection_results` | **46 行**（原 16 + 新 30）| ✅ |
| 2 | selection_results 11-30 post_close | `COUNT(*) WHERE date(ts)='2026-11-30' AND source='post_close'` | **30 行** | ✅ |
| 3 | signals 总行数 | `SELECT COUNT(*) FROM signals` | **44 行**（原 14 + 新 30） | ✅ |
| 4 | signals 11-30 post_close | `COUNT(*) WHERE date(ts)='2026-11-30' AND source='post_close'` | **30 行** | ✅ |
| 5 | 编排脚本存在 | `ls scripts/dsde231_postclose_refresh.py` | 5034 字节，mtime 11-30 14:14 | ✅ |
| 6 | 原型 sha256 不变 | `sha256sum ui-prototype/fusiontrader-prototype.html` | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` | ✅ |
| 7 | **A1 systemd timer 安装** | `systemctl list-timers \| grep postclose` | **未安装**（单元文件就绪待 sudo） | ⚠️ 待用户 |
| 8 | 交易日 gate 代码审查 | Read L43-54 | `trade_calendar.is_open` 判定，禁 weekday() | ✅ |
| 9 | R1 禁造数代码审查 | Read L101-109 | `empty_universe` 分支写 JSON + return 0，不造数 | ✅ |
| 10 | 取证目录完整 | `ls data/dsde231/` | 4 个 pipeline_*.json + orchestrate_v2.log + refresh log + systemd_units/ | ✅ |

### ⚠️ A1 未完成（不粉饰）

验收项 **A1「systemctl list-timers 出现 postclose 条目」未完成**：单元文件已就绪（`data/dsde231/systemd_units/`），但**未安装**（本会话 sudo 需密码，交付件已如实标注）。**调度链路尚未跑起来**，需用户手动 sudo 安装后 A1 才成立。粗评不因此退回（代码逻辑正确、写入正确），但**结案前置须用户安装 timer**。

---

## 三、代码审查（PM 读源码确认）

| 项 | 交付件所述 | PM 读源码确认 |
|---|---|---|
| 交易日 gate | `trade_calendar.is_open`（禁 weekday，参照 DS-DE-228 防线） | ✅ L43-54 确认 |
| R1 禁造数 | universe codes 为空时写 JSON + return 0 | ✅ L101-109 确认 |
| adj_factor 预过滤 | 只取全历史 adj_factor 从未有 NULL 的票 | ✅ L68-74 确认（R1 红线保护） |
| pipeline 调用 | `python -m src.selection.pipeline --codes <codes> --top-n 30` | ✅ L112-119 确认 |

---

## 四、粗评结论

**PASS_WITH_CAVEAT**（PM 自查，非独立复核）

| 维度 | 结论 |
|------|------|
| 功能 | selection_results +30 / signals +30 真实产出（source=post_close、date=11-30），PM 独立查询确认 |
| 代码 | 交易日 gate + R1 禁造数 + adj_factor 预过滤，PM 读源码逐项确认 |
| 反例 | R1 非交易日跳过 / R2 禁造数 / R3 幂等（交付件已登记不阻断） |
| 边界 | 原型 sha256 不变、未碰 indicators/、未判 gate |
| **⚠️ A1 缺口** | **systemd timer 未安装**（待用户 sudo），结案前须完成 |

**粗评 PASS 但结案前置**：① 用户 sudo 安装 timer（A1）；② 派 R11 独立复核；③ R11 通过 + A1 补全 → 才结案。

---

*PM · 2026-11-30 · PM-787 · DS-DE-231 粗评 PASS_WITH_CAVEAT → 必派 R11 DS-QA-151 + 待用户 sudo 安装 timer*