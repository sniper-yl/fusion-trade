# -*- coding: utf-8 -*-
"""台账追加 DE-141（SL-DE-116 返工·抽查源改 NeoData MCP）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-141 · SL-DE-116 返工·抽查源改 NeoData MCP（数据工程，2026-11-21）

> 数据工程段前最大 DE-140 → **DE-141**（落盘前 `grep '^## 回合 DE-141'`=0 自证）。追加写。

**触发**：守门人 19:36 核实 SL-DE-116 抽查源未改 NeoData，返工要求对比源 腾讯财经→mcp__neodata__market_cap、口径改直接比 circulating_shares vs 本地反推股本、重跑 ≥10 只 AUDIT 如实。

**改动**：抽查对比源改 NeoData MCP（SL-214 R1），口径改直接比 NeoData circulating_shares vs 本地 daily_market_cap.circulating_mv÷close。`scripts/slde116_spotcheck_v2_neodata.py`，产物 `data/slde116/spotcheck/spotcheck_v2_neodata_20261121_200303.json`。选样当期 universe(2026-10-30) 流通市值三等分等距 12 只（确定性非随机），主源 as-of 2026-11-19，阈值 0.1% 硬编码。

**抽查结果**：12 只 compared 10 / **audit 2** / not_run 0 / errors 0。**AUDIT=sz.002881(rel 17.97%)、sh.688237(rel 0.31%)**，与 SL-DE-116 首跑、SL-DE-118 iFinD 独立源验证三方一致。10 只 0 差异因本地 daily_market_cap 与 NeoData 多数票同源自 akshare/东财系故恒等，差异仅在限售扣除口径不同票暴露——与裁定 Q2「NeoData 疑同源/仅B类」一致，对同源票判别力有限、对口径分歧票仍能检出。复核方向=限售扣除口径分歧，转人工不裁决。

**独立性如实**：NeoData 裁定 Q2 疑同源/仅 B 类可用性，非 A 类独立；本单为东财主源+NeoData 独立源抽查，**非双源互验，不写「双源交叉验证通过」**（PM-088）。

**零越权**：mode=ro（生产库 mtime 未变）、未写业务表、未改 src/、未判 gate1（0/23）、未触 OOS、未起子代理、未创建复核报告（R11）、无造数（R1）、未碰 admission（DA-CMN-06 已 admitted DE-135，不升不降）。

**依据**：SL-214 R1；SL-DE-116 返工单；`交付-SL-DE-116-抽查源改NeoData-MCP返工v2-数据工程.md`；`data/slde116/spotcheck/spotcheck_v2_neodata_*.json`；裁定 SL-AR-021 Q2；PM-088；R1/R5/R7/R11。

---

"""

def main():
    with open(LEDGER, "rb") as f:
        text = f.read().decode("utf-8")
    if "## 回合 DE-141" in text:
        print("DE-141 already present, skip"); return
    assert len(re.findall(r"^## 回合 DE-141", text, re.M)) == 0, "DE-141 not free!"
    block = BLOCK.replace("\n", "\r\n")
    sep = "" if text.endswith("\r\n") else "\r\n"
    with open(LEDGER, "wb") as f:
        f.write((text + sep + block).encode("utf-8"))
    print("appended DE-141")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
