# -*- coding: utf-8 -*-
"""台账追加 DE-134 / DE-135（DA-CMN-02 / DA-CMN-06 admission 补改）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-134 · DA-CMN-02 admission 补改（数据工程，2026-11-20 17:4x）

> 数据工程段前最大 DE-133 → **DE-134**（落盘前 `grep '^## 回合 DE-134'`=0 自证）。追加写。

**触发**：守门人 SL-208 §三 admission 收口补令（SL-205 §二项1 裁定 DA-CMN-02 admission→admitted，派单 §三执行项未列，数据工程不自行扩权、如实上报，守门人明令补改）。

**执行**：补改 `data/底座-数据资产台账.json` assets[1] DA-CMN-02（复权因子）一个字段 admission None→admitted。改前备份 `data/底座-数据资产台账.json.bak_admission_DA-CMN-02`；改后 diff 校验仅 admission 字段变化（other-fields-changed=[]、assets 长度不变、md5 a8b14b5c…→dfca65de…）。ruling/last_verified(2026-11-20)/status(ok)/health(ok) 沿用 SL-DE-115 已改对值，未动。

**口径声明**：本单为 local_tdx 主源 + SL-DE-115 单源落地+定期抽查（SL-205 §二项1），**非双网络源互验**，不写「双源交叉验证通过」（PM-088）。

**零越权**：mode=ro 读生产库、未写生产库业务表、未判 gate、未触 OOS、未起子代理、未创建复核报告（R11）。

---

## 回合 DE-135 · DA-CMN-06 admission 补改（数据工程，2026-11-20 17:4x）

> 数据工程段前最大 DE-134 → **DE-135**（落盘前 `grep '^## 回合 DE-135'`=0 自证）。追加写。

**触发**：守门人 SL-209 §二偏离2 补令（SL-205 §二项2 裁定 DA-CMN-06 admission→admitted，偏离1 腾讯财经替代源守门人已接受）。

**执行**：补改 `data/底座-数据资产台账.json` assets[5] DA-CMN-06（流通市值派生）一个字段 admission None→admitted。改前备份 `data/底座-数据资产台账.json.bak_admission_DA-CMN-06`；改后 diff 校验仅 admission 字段变化（other-fields-changed=[]、assets 长度不变、md5 dfca65de…→30310162…）。ruling/last_verified(2026-11-20)/status(ok)/health(ok) 沿用 SL-DE-116 已改对值，未动。

**口径声明**：本单为东财单源+定期外部抽查（SL-205 §二项2 / SL-DE-116），**非双网络源互验**，不写「双源交叉验证通过」（PM-088）。

**零越权**：mode=ro 读生产库、未写生产库业务表、未判 gate、未触 OOS、未起子代理、未创建复核报告（R11）。

**依据**：台账 SL-208 §三 / SL-209 §二偏离2；`data/底座-数据资产台账.json` assets[1]/[5]；PM-088；R1/R5/R7/R11。

"""

def main():
    with open(LEDGER, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8")
    # 幂等
    if "## 回合 DE-134" in text or "## 回合 DE-135" in text:
        print("DE-134/135 already present, skip")
        return
    # 自证空闲
    assert len(re.findall(r"^## 回合 DE-13[45]", text, re.M)) == 0, "DE-134/135 not free!"
    # 保持 CRLF 风格
    block = BLOCK.replace("\n", "\r\n")
    # 确保前文末尾有换行
    sep = "" if text.endswith("\r\n") else "\r\n"
    new_text = text + sep + block
    with open(LEDGER, "wb") as f:
        f.write(new_text.encode("utf-8"))
    print("appended DE-134/DE-135; new size", len(new_text.encode("utf-8")))

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
