# -*- coding: utf-8 -*-
"""SL-DE-093 · 档位口径落地实装（纯口径文档，零写库）。

产出 data/slde093/：
  tier_field_mapping.json   档位字段分源映射表（逐档位 × 逐源：东财/tdx/iFinD）
  main_net_crosscheck_rule.json  主力净流入跨源对拍规则（>10% 告警）
  ingest_schema_3source.json     入库 schema 三源分字段存储约定
  anti_drift_register.json       防反向漂移登记

核心禁令：各源档位阈值不同、禁跨源对拍档位字段数值（AR-060 项2）；禁写"双源交叉验证通过"（PM-088）。
本单零写生产库/验证库、不改 src/、不判 gate/admission、不触 OOS、不起子代理。
"""
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT = ROOT / "data" / "slde093"
OUT.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST).isoformat(timespec="seconds")

# ============ A. 档位字段分源映射表 ============
mapping = {
    "task": "SL-DE-093 A · 档位字段分源映射表",
    "generated_at": NOW,
    "authority": "DS-AR-060 项2（AR-062）",
    "core_rule": "各源档位阈值不同，禁跨源直接比对档位字段数值；仅登记字段名/单位/口径，按源标注分字段存储不合并",
    "tiers": {
        "主力（main）": {
            "eastmoney": {"field": "main_net_inflow", "unit": "元", "caliber": "主力净流入", "available": True},
            "tdx_local": {"field": "main_net_amount", "unit": "元", "caliber": "主力净额", "available": True},
            "ifind": {"field": "main_net_inflow", "unit": "元", "caliber": "主力净流入", "available": True,
                      "measured": "≈140,720,000（600000，PM-460 实测）"},
            "cross_source_comparable": True,
            "note": "唯一可跨源对拍档位（AR-060 项2 允许）：量级稳定同向，用于 AD-023 B 互备验证，差异>10% 告警",
        },
        "超大单（super_large）": {
            "eastmoney": {"field": "super_large_net_inflow", "unit": "元", "caliber": "超大单净流入", "available": True},
            "tdx_local": {"field": "super_large_net_buy_amount", "unit": "元", "caliber": "超大单净买入", "available": True},
            "ifind": {"field": "active_buy_super_large_amount", "unit": "元", "caliber": "主动买入特大单", "available": True,
                      "measured": "76,770,248（600000，PM-460）"},
            "cross_source_comparable": False,
            "note": "禁对拍：东财=净流入、tdx=净买入、iFinD=主动买入，口径/阈值不同（600000 实测 tdx 118.73M vs 东财 152.80M 差 -22%）",
        },
        "大单（large）": {
            "eastmoney": {"field": "large_net_inflow", "unit": "元", "caliber": "大单净流入", "available": True},
            "tdx_local": {"field": "large_net_buy_amount", "unit": "元", "caliber": "大单净买入", "available": True},
            "ifind": {"field": "active_buy_large_amount", "unit": "元", "caliber": "主动买入大单", "available": True},
            "cross_source_comparable": False,
            "note": "禁对拍：600000 tdx +21.62M vs 东财 -22.19M 符号相反（结构性口径差异），跨源对拍必 MISMATCH 且非真实错误",
        },
        "中单（medium）": {
            "eastmoney": {"field": "medium_net_inflow", "unit": "元", "caliber": "中单净流入", "available": True},
            "tdx_local": {"field": None, "unit": None, "caliber": None, "available": False},
            "ifind": {"field": None, "unit": None, "caliber": None, "available": False},
            "cross_source_comparable": False,
            "note": "tdx jyds / iFinD 均不返回中单字段；仅东财有，单源字段",
        },
        "小单（small）": {
            "eastmoney": {"field": "small_net_inflow", "unit": "元", "caliber": "小单净流入", "available": True},
            "tdx_local": {"field": None, "unit": None, "caliber": None, "available": False},
            "ifind": {"field": None, "unit": None, "caliber": None, "available": False},
            "cross_source_comparable": False,
            "note": "tdx jyds / iFinD 均不返回小单字段；仅东财有，单源字段",
        },
        "主买（active_buy）": {
            "eastmoney": {"field": None, "unit": None, "caliber": None, "available": False},
            "tdx_local": {"field": "active_buy_net_amount", "unit": "元", "caliber": "主买净额（主动买入净额）", "available": True},
            "ifind": {"field": None, "unit": None, "caliber": None, "available": False},
            "cross_source_comparable": False,
            "note": "tdx 特有字段（主动买入净额），东财/iFinD 无同名档位；单源字段不对拍",
        },
    },
    "shared_non_tier_fields": {
        "note": "三源共享的非档位键（元数据，非档位字段，可共存）：code / trade_date / close / source / vendor / as_of",
        "pct_fields_note": "占比字段各源命名不同（东财 *_net_pct、tdx *_net_buy_pct / active_buy_net_pct），同为档位派生，禁跨源对拍",
    },
    "forbidden": [
        "禁跨源对拍超大单/大单/中单/小单/主买档位字段数值（DS-AR-060 项2）",
        "禁将不同源档位字段合并到同一列（R5 防口径漂移）",
        "禁写『双源交叉验证通过』（PM-088）",
    ],
    "source_tags": {"eastmoney": "source=eastmoney / vendor=neodata", "tdx_local": "source=tdx_local / vendor=tdx", "ifind": "source=ifind / vendor=ifind-mcp"},
}
(OUT / "tier_field_mapping.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1), encoding="utf-8")

# ============ B. 主力净流入跨源对拍规则 ============
rule = {
    "task": "SL-DE-093 B · 主力净流入跨源对拍规则",
    "generated_at": NOW,
    "authority": "DS-AR-060 项2（AR-062）",
    "scope": "仅主力净流入（main_net_inflow）可跨源对拍；超大单/大单/中单/小单/主买档位字段一律不对拍",
    "formula": "rel_diff = ABS(tdx_main - east_main) / ABS(east_main)",
    "alert_condition": "rel_diff > 0.10（严格大于 10%）→ 告警",
    "sql_pseudocode": [
        "SELECT t.code, t.trade_date,",
        "       t.main_net_amount AS tdx_main,",
        "       e.main_net_inflow AS east_main,",
        "       ABS(t.main_net_amount - e.main_net_inflow) / ABS(e.main_net_inflow) AS rel_diff",
        "FROM l4_fund_flow_tdx_local t",
        "JOIN l4_fund_flow_eastmoney e",
        "  ON t.code = e.code AND t.trade_date = e.trade_date",
        "WHERE ABS(t.main_net_amount - e.main_net_inflow) / ABS(e.main_net_inflow) > 0.10;",
    ],
    "edge_cases": {
        "zero_denominator": "east_main=0 时 rel_diff 返回 NULL（不崩溃、不告警）",
        "negative_values": "分子取 ABS 处理；实测 600036 reldiff(-525.7M,-508.9M)=0.032≈3.2%，公式正确",
        "strict_gt": "AR-060 SQL WHERE rel_diff > 0.10 为严格大于，恰 10% 不告警",
    },
    "measured_baseline": {
        "sh.600000_2026-11-20": {"east_main": 130613536.69, "tdx_main": 140356256.0, "rel_diff": 0.074592, "alert": False},
        "note": "7.46% < 10% 不告警；该值经 AR-060 §一 / PM-460 / SL-DE-091 shard 三源互证",
    },
    "alert_routing": "rel_diff>10% 告警只落 agent 侧日志/取证，不上用户页面（B62-02）",
    "tier_fields_not_compared": True,
    "tier_not_compared_reason": "各源档位阈值不同，跨源对拍必 MISMATCH 且非真实错误（600000 大单符号相反实证）",
    "forbidden_phrase": "禁写『双源交叉验证通过』（PM-088）：对拍通过 ≠ 独立性互验通过；AD-023 B 类可用性切换成立、A 类独立互验不成立",
    "caveat": "告警阈值>10% 登记为口径台账条目；告警链真实多票实测留待 L4 全量实装单验收（当前仅构造值单测验证）",
}
(OUT / "main_net_crosscheck_rule.json").write_text(json.dumps(rule, ensure_ascii=False, indent=1), encoding="utf-8")

print("A/B 已产出: tier_field_mapping.json, main_net_crosscheck_rule.json")

# ============ C. 入库 schema 三源分字段存储约定 ============
schema = {
    "task": "SL-DE-093 C · 入库 schema 三源分字段存储约定",
    "generated_at": NOW,
    "authority": "DS-AR-060 项2/3 + R5 防口径漂移",
    "design_principle": "按源标注(source-partitioned) + 档位字段分字段存储不合并；每源独立表、靠 source 字段区分、不互相覆盖",
    "tables": {
        "l4_fund_flow_eastmoney": {
            "source_tag": "eastmoney",
            "vendor": "neodata",
            "role": "主源（primary）",
            "label": "source=eastmoney",
            "tier_fields": ["main_net_inflow", "super_large_net_inflow", "large_net_inflow",
                            "medium_net_inflow", "small_net_inflow", "main_net_pct",
                            "super_large_net_pct", "large_net_pct"],
            "shared_fields": ["code", "trade_date", "close", "source", "vendor", "as_of", "ingested_at"],
            "primary_key": "(code, trade_date)",
            "note": "唯一含中单/小单字段的源；档位字段保留东财自有名，不与 tdx 合并",
        },
        "l4_fund_flow_tdx_local": {
            "source_tag": "tdx_local",
            "vendor": "tdx",
            "role": "B 互备主备通道（backup，AD-023 B 类）",
            "label": "source=tdx_local",
            "tier_fields": ["main_net_amount", "main_net_pct", "super_large_net_buy_amount",
                            "super_large_net_buy_pct", "large_net_buy_amount", "large_net_buy_pct",
                            "active_buy_net_amount", "active_buy_net_pct"],
            "shared_fields": ["code", "trade_date", "close", "source", "vendor", "as_of", "ingested_at"],
            "primary_key": "(code, trade_date)",
            "note": "档位字段保留 tdx 自有名（*_net_buy_amount / active_buy_net_amount），不与东财合并；无中单/小单",
        },
        "l4_fund_flow_ifind_sampling": {
            "source_tag": "ifind",
            "vendor": "ifind-mcp",
            "role": "抽样校验（sampling，P2/P3）",
            "label": "source=ifind",
            "tier_fields": ["main_net_inflow", "active_buy_super_large_amount", "active_buy_large_amount"],
            "shared_fields": ["code", "trade_date", "close", "source", "vendor", "as_of"],
            "persistence": "不参与持久化写入，仅留痕（P2/P3 抽样校验）",
            "note": "iFinD 无中单/小单/占比字段；仅主力+主动买入特大/大单",
        },
    },
    "no_merge_rule": "三源档位字段分表分字段存储，禁将不同源同义档位合并到同一列（如 east.super_large_net_inflow ≠ tdx.super_large_net_buy_amount，字段名与语义均不同）",
    "only_cross_check": "仅主力净流入可跨源对拍（见 main_net_crosscheck_rule.json），且对拍为查询期计算、不落库、不回填任一表",
    "as_of_convention": "每行带 as_of（采集打点时刻）+ ingested_at，供无前视审计",
    "zero_write_note": "本单为设计定义（schema 约定），非落库、非全量实装；生产库实查零 l4% 表",
}
(OUT / "ingest_schema_3source.json").write_text(json.dumps(schema, ensure_ascii=False, indent=1), encoding="utf-8")

# ============ D. 防反向漂移登记 ============
drift = {
    "task": "SL-DE-093 D · 防反向漂移登记",
    "generated_at": NOW,
    "authority": "R5 防口径漂移（AD-023 §1.3 + §3.1.4 ③ 来源标记）+ DS-AR-060 项2",
    "registrations": [
        {
            "id": "D1",
            "item": "各源档位阈值不同、禁跨源对拍档位字段、按源标注",
            "content": "东财/tdx/iFinD 各源档位（超大单/大单/中单/小单/主买）阈值与口径不同，禁跨源直接比对档位字段数值；一律按源标注 source=eastmoney / source=tdx_local / source=ifind 分字段存储。",
            "evidence": "600000 tdx 大单 +21.62M vs 东财 -22.19M 符号相反（AR-060 §一 实测，结构性口径差异）",
            "registry_target": "虚拟团队/数据字典.md（SL-009）+ 底座数据资产台账",
        },
        {
            "id": "D2",
            "item": "主力净流入恒等式仅东财段成立",
            "content": "主力净流入跨源恒等式/对拍仅在东财段成立；SSE（沪）段 rqye 无对应字段处置置 NULL，不臆测补全（DS-DE-062 先例）。tdx/iFinD 主力值可对拍但不参与东财段恒等式回填。",
            "evidence": "DS-DE-062 rqye 字段缺失置 NULL 先例",
            "registry_target": "虚拟团队/数据字典.md（SL-009）",
        },
        {
            "id": "D3",
            "item": "禁写『双源交叉验证通过』（PM-088）",
            "content": "tdx 与东财虽有量级关系（主力差 3.2%~7.5%），但档位口径不统一（大单符号相反），不构成独立性互验通过。AD-023：B 类可用性切换成立、A 类独立互验不成立。任何交付/台账禁写『双源交叉验证通过』。",
            "evidence": "AR-060 项3 裁定 + PM-088",
            "registry_target": "全台账/交付件通用禁语",
        },
    ],
    "reverse_drift_definition": "反向漂移＝把不同源档位字段当同义可对拍/可合并处理，导致口径混填。本登记以字段名隔离 + 对拍白名单（仅主力）+ 禁语三重约束防反向漂移。",
    "single_source_labeling": "tdx jyds 单源如实标注 source=tdx_local；不因主力可对拍而升级为双源互验",
}
(OUT / "anti_drift_register.json").write_text(json.dumps(drift, ensure_ascii=False, indent=1), encoding="utf-8")

print("C/D 已产出: ingest_schema_3source.json, anti_drift_register.json")
print(f"\nSL-DE-093 四件套完成 → {OUT}")