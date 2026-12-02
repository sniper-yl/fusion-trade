# -*- coding: utf-8 -*-
"""台账追加 DE-138（DS-DE-120 逐项源映射标注落地）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-138 · DS-DE-120 逐项源映射标注落地（数据工程，2026-11-21）

> 数据工程段前最大 DE-137 → **DE-138**（落盘前 `grep '^## 回合 DE-138'`=0 自证）。追加写。

**任务**：PM 派 DS-DE-120，按裁定 SL-AR-021（AR-052）Q2/Q3 + 总账 §22.4 已裁框架，逐项标注 `data/底座-数据资产台账.json`（59 条）classification/tiering/dual_source 三字段。**标注执行非口径裁定**，框架外项不自行归类。

**标注结果**：填空 164 字段（classification 55 / tiering 53 / dual_source 56）。三层映射照 §22.4+Q3（事实型免双源内部对拍 / 加工型 P1自建为主源；iFinD已于2026-12-02废止，不再作为第二源 / 事件族网络源+WorkBuddy P2/P3抽查）；第二源独立性照 Q2 原样标注不升格（iFinD已废止，不再作为第二源；NeoData=B类疑同源、通达信MCP=B类待判，事后抽查不作入库前互验）。已填 7 处不覆盖（含 4 条 tiering"档①/②"落地就绪度不同义）。

**待架构裁定 29 项**（框架未覆盖，标待裁定报 PM，见 `data/dsde120/缺口清单.md` §一）：派生因子/实时加工/内部基线/流程元数据等，归类权归架构。

**豁免 2 项**：DA-CMN-15/16 已 admitted 全量 A 类互验，裁定 §三.3 例外原样不追溯，三字段**不填**（填单源+抽样措辞会与既有签字状态冲突）；如守门人需补标注另立单。

**六步留痕**（`data/dsde120/`）：备份→副本试标→写主→md5（30310162ff5e→4b66b9c64524）→diff→报告/缺口清单。**diff 自证零越权**：仅三标注字段追加，status/admission/admission_hold/health/ruling/anchor/last_verified/verify_method 全部零改动（逐条比对 0 violations）；JSON 合法 59 条；全库零禁写措辞（PM-088，ruling 内"禁写…"合规声明未误改）。

**零越权**：mode=ro（生产库 mtime 2026-11-20 14:17:57 未变）、未写生产库表、未改 src/、未判 gate1（0/23）、未触 OOS、未起子代理、未写复核报告（R11）、未改索引主表、未碰 status/admission/health（DA-CMN-02/06/15/16 均 admitted，复签权归守门人，本单不升不降）。

**移交**：完成≠升 admission≠归类终裁；待裁定 29 项归架构裁定后补标注；归类/独立性分歧先报 PM 提请架构，本单不自行收口。

**依据**：裁定 SL-AR-021 Q2/Q3；总账 §22.4/§22.5/§22.7/§22.8；`交付-DS-DE-120-逐项源映射标注落地-数据工程.md`；`data/dsde120/`；PM-088；R1/R5/R7/R11。

---

"""

def main():
    with open(LEDGER, "rb") as f:
        text = f.read().decode("utf-8")
    if "## 回合 DE-138" in text:
        print("DE-138 already present, skip"); return
    assert len(re.findall(r"^## 回合 DE-138", text, re.M)) == 0, "DE-138 not free!"
    block = BLOCK.replace("\n", "\r\n")
    sep = "" if text.endswith("\r\n") else "\r\n"
    with open(LEDGER, "wb") as f:
        f.write((text + sep + block).encode("utf-8"))
    print("appended DE-138")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
