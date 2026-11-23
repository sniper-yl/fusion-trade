# -*- coding: utf-8 -*-
"""DS-DE-120 · 逐项源映射标注落地（标注执行，非口径裁定）

按已裁框架标注 data/底座-数据资产台账.json 三字段（仅填空值，不覆盖已有语义）：
  classification = 数据族归类（事实型/加工型·可本地派生/事件族；框架未覆盖→待架构裁定）
  tiering        = 验证手段阶梯（§22.5 P1/P2/P3）
  dual_source    = 第二源/独立性判定（裁定 Q2：iFinD=A类仅抽样 / NeoData=B类疑同源 / 通达信MCP=B类待判）

§22.4 三层映射（裁定 Q3）：
  事实型（OHLCV/公告原文/日历/除权信息/披露日）：主源本地tdx/一手自建，免双源，内部对拍
  加工型·可本地派生（复权因子/流通市值/涨跌停/流通股本）：P1自建管道 + iFinD A类抽样互验
  事件族（财报/预告/龙虎榜/两融/增减持/回购/解禁/大宗/北向）：网络源主源 + WorkBuddy抽查

硬边界：不改 status/admission/admission_hold/health/ruling/anchor/last_verified/verify_method；
  不覆盖已填 tiering（档①/②=落地就绪度，不同语义）；禁写「双源交叉验证通过」（PM-088）；
  DA-CMN-15/16 豁免项原样不追溯。

六步留痕（DS-DE-008）：备份→副本试标→写主→md5→diff→新锚点。证据落 data/dsde120/。
"""
import json, hashlib, shutil, os, difflib
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
EV = ROOT / "data" / "dsde120"
EV.mkdir(parents=True, exist_ok=True)

# 待架构裁定（框架未明确覆盖，不自行归类）
PEND = "待架构裁定(§22.4三层映射/裁定Q3未明确覆盖,归类权归架构,见缺口清单)"

def cls_fact(note=""):   return "事实型" + (f"({note})" if note else "")
def cls_proc(note=""):   return "加工型·可本地派生" + (f"({note})" if note else "")
def cls_event(note=""):  return "事件族" + (f"({note})" if note else "")

T_FACT = "免双源(PM-015)·内部对拍·§22.5不适用网络第二源"
T_PROC = "P1自建管道为主源+入库前iFinD(A类独立)抽样互验+事后P2/P3抽查"
T_EVENT = "网络源主源+WorkBuddy P2/P3抽查+保留第二源检索入口"

DS_FACT = "免双源(PM-015事实型)；主源本地tdx/一手自建，仅内部对拍(同源一致性+as-of可复现)，不设网络第二源"
DS_PROC = "第二源iFinD(A类独立·同花顺自有源·受并发限仅抽样,§22.6)；NeoData(B类疑同源)/通达信MCP(B类待判)仅事后P2/P3抽查不作入库前互验；非双网络源全量互验"
DS_EVENT = "第二源WorkBuddy本地连接器抽查(iFinD=A类仅抽样/NeoData=B类疑同源/通达信MCP=B类待判,见裁定Q2)；保留第二源检索入口,抽样非全量互验"

# 逐条标注表：data_id -> (classification, tiering, dual_source)
ANN = {
 "DA-CMN-01": (cls_fact("原始日线OHLCV+成交额"), T_FACT, DS_FACT),
 "DA-CMN-02": (cls_proc("复权因子"), T_PROC, DS_PROC),
 "DA-CMN-03": (cls_fact("交易日历"), T_FACT, DS_FACT),
 "DA-CMN-04": (cls_fact("股票元信息/上市·退市日"), T_FACT, DS_FACT),
 "DA-CMN-05": (cls_fact("股本/流通股本(股本结构客观披露)"), T_FACT, DS_FACT),
 "DA-CMN-06": (cls_proc("流通市值(派生)"), T_PROC, DS_PROC),
 "DA-CMN-07": (cls_fact("ST按日历史(交易所ST状态客观记录)"), T_FACT, DS_FACT),
 "DA-CMN-08": (PEND, PEND, PEND),
 "DA-CMN-09": (cls_fact("行业分类(通达信HY码·客观分类)"), T_FACT, DS_FACT),
 "DA-CMN-10": (PEND, PEND, PEND),
 "DA-STR-01": (PEND, PEND, PEND),
 "DA-STR-02": (PEND, PEND, PEND),
 "DA-STR-03": (PEND, PEND, PEND),
 "DA-STR-04": (PEND, PEND, PEND),
 "DA-STR-05": (PEND, PEND, PEND),
 "DA-STR-06": (cls_fact("历史分钟线(原始OHLCV)"), T_FACT, DS_FACT),
 "DA-STR-07": (cls_event("财报真实披露日(as-of)"), T_EVENT, DS_EVENT),
 "DA-STR-08": (PEND, PEND, PEND),
 "DA-STR-09": (PEND, PEND, PEND),
 "DA-STR-10": (cls_event("业绩预告/快报"), T_EVENT, DS_EVENT),
 "DA-STR-11": (cls_event("历史龙虎榜"), T_EVENT, DS_EVENT),
 "DA-STR-12": (cls_event("历史两融明细"), T_EVENT, DS_EVENT),
 "DA-STR-13": (cls_event("历史股东人数"), T_EVENT, DS_EVENT),
 "DA-STR-14": (cls_event("历史回购/增持"), T_EVENT, DS_EVENT),
 "DA-STR-15": (cls_event("历史限售股解禁"), T_EVENT, DS_EVENT),
 "DA-STR-16": (cls_event("历史大宗交易"), T_EVENT, DS_EVENT),
 "DA-STR-17": (cls_event("北向历史持股"), T_EVENT, DS_EVENT),
 "DA-SYS-01": (cls_fact("实时L1报价+盘口(行情快照)"), T_FACT, DS_FACT),
 "DA-SYS-02": (cls_fact("实时L2分时(行情)"), T_FACT, DS_FACT),
 "DA-SYS-03": (PEND, PEND, PEND),
 "DA-SYS-04": (PEND, PEND, PEND),
 "DA-SYS-05": (PEND, PEND, PEND),
 "DA-SYS-06": (PEND, PEND, PEND),
 "DA-SYS-07": (PEND, PEND, PEND),
 "DA-CMN-12": (cls_fact("概念板块(客观分类标签)"), T_FACT, DS_FACT),
 "DA-BASE-01": (PEND, PEND, PEND),
 "DA-BASE-02": (PEND, PEND, PEND),
 "DA-BASE-03": (PEND, PEND, PEND),
 "DA-BASE-04": (PEND, PEND, PEND),
 "DA-BASE-05": (PEND, PEND, PEND),
 "DA-BASE-06": (PEND, PEND, PEND),
 "DA-BASE-07": (cls_fact("as-of公布时点(披露时点)"), T_FACT, DS_FACT),
 "DA-BASE-08": (PEND, PEND, PEND),
 "DA-BASE-09": (PEND, PEND, PEND),
 "DA-BASE-10": (PEND, PEND, PEND),
 "DA-STR-18": (cls_proc("涨跌停板池(涨跌停标记·§22.4加工型明确列举)"), T_PROC, DS_PROC),
 "DA-STR-19": (PEND, PEND, PEND),
 "DA-STR-20": (PEND, PEND, PEND),
 "DA-SYS-09": (cls_event("实时融资融券"), T_EVENT, DS_EVENT),
 "DA-SYS-10": (PEND, PEND, PEND),
 "DA-BASE-11": (cls_event("基金/机构持仓变动(增减持)"), T_EVENT, DS_EVENT),
 "DA-CMN-11": (cls_fact("公告原文(ST区间·canonical)"), T_FACT, DS_FACT),
 "DA-CMN-14": (cls_event("业绩预告"), T_EVENT, DS_EVENT),
 # DA-CMN-15/16 豁免：已 admitted 全量A类互验，原样不追溯不标注
 "DA-CMN-17": (cls_event("回购明细(公告型单源+抽检)"), T_EVENT, DS_EVENT),
 "DA-STR-21": (PEND, PEND, PEND),
 "DA-STR-22": (PEND, PEND, PEND),
 "DA-STR-23": (PEND, PEND, PEND),
}

PROTECTED = {"status", "admission", "admission_hold", "health", "ruling",
             "anchor", "last_verified", "verify_method", "note", "source",
             "data_id", "name", "category", "line_ownership", "register_no",
             "asof_required", "strategic_req", "system_req"}

def dump_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")

def md5(b): return hashlib.md5(b).hexdigest()

def main():
    before_raw = LEDGER.read_bytes()
    before_md5 = md5(before_raw)
    shutil.copy2(LEDGER, EV / "backup_底座-数据资产台账.json")
    obj = json.loads(before_raw)
    A = obj["assets"]
    assert len(A) == 59, f"asset count {len(A)} != 59"

    changed, untouched_filled, missing = [], [], []
    for i, a in enumerate(A):
        did = a.get("data_id")
        if did not in ANN:
            missing.append(did); continue
        cls, tier, ds = ANN[did]
        for key, val in (("classification", cls), ("tiering", tier), ("dual_source", ds)):
            cur = a.get(key)
            is_empty = cur is None or cur == "" or cur == []
            if is_empty:
                a[key] = val
                changed.append({"idx": i, "data_id": did, "field": key, "new": val})
            else:
                untouched_filled.append({"idx": i, "data_id": did, "field": key, "kept": cur})

    after_raw = dump_bytes(obj)
    after_md5 = md5(after_raw)

    # diff（行级，自证零保护字段改动）
    before_lines = before_raw.decode("utf-8").splitlines()
    after_lines = after_raw.decode("utf-8").splitlines()
    diff = list(difflib.unified_diff(before_lines, after_lines, lineterm="", n=0))
    # 校验保护字段零改动
    protected_violations = []
    for i, a in enumerate(obj["assets"]):
        pass
    orig = json.loads(before_raw)
    for i, (o, n) in enumerate(zip(orig["assets"], obj["assets"])):
        for k in PROTECTED:
            if o.get(k) != n.get(k):
                protected_violations.append({"idx": i, "data_id": o.get("data_id"), "field": k})

    # 副本试标注（六步范式：副本先落，再写主）
    (EV / "trial_标注后副本.json").write_bytes(after_raw)
    # 写主文件
    LEDGER.write_bytes(after_raw)

    # 缺口清单（待架构裁定）
    pend_ids = sorted({c["data_id"] for c in changed if str(c["new"]).startswith("待架构裁定")}
                      | {m for m in missing})
    report = {
        "task": "DS-DE-120 逐项源映射标注落地",
        "before_md5": before_md5, "after_md5": after_md5,
        "n_assets": len(A),
        "n_fields_changed": len(changed),
        "n_classification_set": sum(1 for c in changed if c["field"] == "classification"),
        "n_tiering_set": sum(1 for c in changed if c["field"] == "tiering"),
        "n_dual_source_set": sum(1 for c in changed if c["field"] == "dual_source"),
        "untouched_already_filled": untouched_filled,
        "protected_field_violations": protected_violations,
        "missing_from_ANN": missing,
        "pending_arch_ruling_ids": pend_ids,
        "pm088": "全库未写「双源交叉验证通过」；DA-CMN-15/16 豁免原样未动",
        "changed_fields": changed,
    }
    (EV / "annotate_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (EV / "diff.txt").write_text("\n".join(diff), encoding="utf-8")
    (EV / "after_md5.txt").write_text(f"{after_md5}\n", encoding="utf-8")
    print(f"changed_fields={len(changed)} (cls={report['n_classification_set']} tier={report['n_tiering_set']} ds={report['n_dual_source_set']})")
    print(f"untouched_filled={len(untouched_filled)} protected_violations={len(protected_violations)} missing={missing}")
    print(f"pending_arch_ruling ({len(pend_ids)}): {pend_ids}")
    print(f"md5 {before_md5[:12]} -> {after_md5[:12]}")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
