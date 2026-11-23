# -*- coding: utf-8 -*-
"""台账追加 DE-137（DS-DE-119 抽查机制制度化月度自动告警作业落地）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-137 · DS-DE-119 抽查机制制度化月度自动告警作业落地（数据工程，2026-11-21）

> 数据工程段前最大 DE-136 → **DE-137**（落盘前 `grep '^## 回合 DE-137'`=0 自证）。追加写。

**任务**：PM 派 DS-DE-119，把复权因子（DA-CMN-02）、流通市值（DA-CMN-06）月度外部抽查从手动升级为月度自动调度作业（SL-214 R1~R6）。复用 DA-STR-21 调度/告警/留痕模式，独立成作业（月度、只写留痕 JSON、不碰生产库），不并入在途 DS-DE-118。

**§二 5 项前置自检全 GREEN**（`data/dsde119/precheck.json`）：关键前置项1 NeoData 抽查源凭证持久化（`config/neodata_connector.json`，.gitignore 保护）+ 脱离 WorkBuddy 独立进程可达（无 CODEBUDDY_MCP_CONFIG 直读配置 jsonrpc 调 market_cap，http=200 返回 circulating_shares，证据 `precheck_probe.json`），消除 DS-DE-116 同型崩溃风险；项2 连通+`query_time` 快照时间戳双验 GREEN。

**实现**：`scripts/dsde119_monthly_spotcheck.py` 编排两抽查（复权 local_tdx vs sina hfq-factor 沿用 slde115；流通东财 vs NeoData MCP market_cap 按 SL-214 R1 改源）。Windows 任务计划程序 `FusionTrader-DSDE119-Spotcheck`（SYSTEM、日触发 18:30 + 脚本内月度门槛每月首交易日跑一次、项目解释器全路径含 akshare）。

**验证 V1~V8 全满足**：V8 独立进程实跑（run_194033）与手动基线（run_193726）逐字段一致（唯一差异 ext_query_time 自然时间戳）；调度链路实测 Start-ScheduledTask→exit 0→生成 run_194333（trigger_mode=scheduled）→重建月份标记，月度门槛生效实测。V5 只读：生产库 mtime 2026-11-20 14:17:57 全程未变。

**抽查结果（非达标判定）**：12 票复权 12/12 COMPARED；流通 10 COMPARED + 2 AUDIT（sh.688237 rel=0.31%、sz.002881 rel=17.97%，均 SL-DE-116 已报告限售扣除口径分歧，转人工复核不自行裁决）。

**零越权**：mode=ro、未写生产库表、未改 src/、未判 gate1（0/23）、未触 OOS、未起子代理、未创建复核报告（R11）、未改索引主表状态行、**未碰 admission**（DA-CMN-02/06 已 admitted DE-134/135，本单不升不降）、凭证不进 git、无造数（R1）、未动 data/dsde118/（R7）、禁写「双源交叉验证通过」（PM-088）。

**移交**：完成≠抽查达标≠改 admission；粗评后 PM 另立 QA 新号 R11 复核「自动跑=手动跑」；2 项 AUDIT 口径分歧归人工复核；抽查源/口径/处置调整归守门人/PM。

**依据**：SL-214 全文；`交付-DS-DE-119-抽查机制制度化月度自动告警作业落地-数据工程.md`；`data/dsde119/`；DS-DE-116 教训；PM-088；R1/R5/R7/R11。

---

"""

def main():
    with open(LEDGER, "rb") as f:
        text = f.read().decode("utf-8")
    if "## 回合 DE-137" in text:
        print("DE-137 already present, skip"); return
    assert len(re.findall(r"^## 回合 DE-137", text, re.M)) == 0, "DE-137 not free!"
    block = BLOCK.replace("\n", "\r\n")
    sep = "" if text.endswith("\r\n") else "\r\n"
    with open(LEDGER, "wb") as f:
        f.write((text + sep + block).encode("utf-8"))
    print("appended DE-137")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
