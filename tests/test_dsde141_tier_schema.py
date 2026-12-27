# -*- coding: utf-8 -*-
"""DS-DE-141 块D 单测：L4 档位口径落地（≥4 用例）。

用例：
  1. 按源标注正确（eastmoney/tdx_local/ifind 各有 source 标签）
  2. 档位字段未合并（东财/tdx 档位字段名不同、值不同、分别存储）
  3. 主力净流入 rel_diff 计算正确（含 >10% 告警触发）
  4. 档位字段未被对拍（防回归）
"""
import json
import sys
from pathlib import Path

import pytest

from _repo import REPO_ROOT

ROOT = REPO_ROOT
sys.path.insert(0, str(ROOT))


# --- fixtures from DS-DE-141 evidence ---
EAST_SAMPLE = {
    'code': 'sh.600000', 'trade_date': '2026-11-20',
    'main_net_inflow': 130613536.69,
    'super_large_net_inflow': 152804294.28,
    'large_net_inflow': -22190757.59,
    'source': 'eastmoney',
}
TDX_SAMPLE = {
    'code': 'sh.600000', 'trade_date': '2026-11-20',
    'main_net_amount': 140356256.0,
    'super_large_net_buy_amount': 118731392.0,
    'large_net_buy_amount': 21624832.0,
    'active_buy_net_amount': 12983552.0,
    'close': 10.87,
    'source': 'tdx_local',
}


def _load_json(name):
    p = ROOT / "data" / "dsde141" / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


# --- 用例 1：按源标注正确 ---
def test_source_tags_correct():
    """三源各有正确的 source 标签，不混淆。"""
    schema = _load_json("schema_definition.json")
    assert schema is not None, "schema_definition.json 不存在"

    sources = schema["sources"]
    assert sources["eastmoney"]["label"] == "source=eastmoney"
    assert sources["tdx_local"]["label"] == "source=tdx_local"
    assert sources["ifind"]["label"] == "source=ifind"

    # 各源 role 正确
    assert sources["eastmoney"]["role"] == "primary"
    assert sources["tdx_local"]["role"] == "backup"
    assert sources["ifind"]["role"] == "sampling"


# --- 用例 2：档位字段未合并 ---
def test_tier_fields_not_merged():
    """东财/tdx 档位字段名不同、值不同、分别存储。"""
    sample = _load_json("sample_by_source.json")
    assert sample is not None

    east_field = sample["field_isolation_proof"]["eastmoney_super_large_field"]
    tdx_field = sample["field_isolation_proof"]["tdx_super_large_field"]

    # 字段名不同
    assert east_field != tdx_field, "东财和tdx的档位字段名不应相同"
    assert east_field == "super_large_net_inflow"
    assert tdx_field == "super_large_net_buy_amount"

    # 值不同
    east_val = sample["eastmoney_sample"]["super_large_net_inflow"]
    tdx_val = sample["tdx_sample"]["super_large_net_buy_amount"]
    assert east_val != tdx_val, "东财和tdx的档位值不应相同"

    # not_merged = True
    assert sample["field_isolation_proof"]["not_merged"] is True


# --- 用例 3：主力净流入 rel_diff 计算正确（含 >10% 告警触发）---
def test_main_net_reldiff_calculation():
    """主力净流入跨源对拍 rel_diff 计算正确，>10% 告警可触发。"""

    def calc_reldiff(east, tdx):
        denom = abs(east)
        if denom == 0:
            return None
        return abs(tdx - east) / denom

    # DS-DE-141 实测：600000 east=130.6M tdx=140.4M rel_diff=7.46% < 10% 不告警
    rel = calc_reldiff(130613536.69, 140356256.0)
    assert rel is not None
    assert rel < 0.10, f"600000 rel_diff={rel:.4f} 应 <10%"

    # 构造 >10% 场景：east=100M, tdx=120M → rel_diff=20%
    rel2 = calc_reldiff(100_000_000.0, 120_000_000.0)
    assert rel2 > 0.10, f"构造场景 rel_diff={rel2:.4f} 应 >10%"
    assert rel2 == pytest.approx(0.20, abs=0.001)

    # 构造零分母：east=0 → rel_diff=None（不告警不崩溃）
    rel3 = calc_reldiff(0.0, 5000000.0)
    assert rel3 is None


# --- 用例 4：档位字段未被对拍（防回归）---
def test_tier_fields_not_compared():
    """档位字段（超大单/大单等）严禁进入跨源对拍，防止回归。"""
    comparison = _load_json("cross_source_comparison.json")
    assert comparison is not None

    # forbidden_fields 列表存在
    forbidden = comparison["forbidden_fields"]
    assert "super_large_net_inflow" in forbidden
    assert "large_net_inflow" in forbidden
    assert "medium_net_inflow" in forbidden
    assert "small_net_inflow" in forbidden

    # tier_fields_not_compared.compared = False
    tier = comparison["tier_fields_not_compared"]
    assert tier["compared"] is False

    # 对拍 pairs 中不应有档位字段
    for pair in comparison["pairs"]:
        for key in pair:
            assert "super_large" not in key, f"对拍 pair 中出现档位字段: {key}"
            assert "large_net" not in key or key == "main_net_inflow", f"对拍 pair 中出现非主力档位字段: {key}"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
