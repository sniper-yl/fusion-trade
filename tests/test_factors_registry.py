"""因子注册表单测（SL-DEV-009）。"""
import json
import os

import pytest

from src.factors.registry import (
    CATEGORIES, STATUSES, FactorExistsError, FactorMeta, FactorMetaError,
    FactorNotFoundError, FactorRegistry, bump_version, builtin_metas, parse_version,
    seed_builtin,
)


@pytest.fixture()
def reg():
    r = FactorRegistry(":memory:")
    yield r
    r.close()


def _meta(**kw):
    base = dict(factor_id="demo_factor", name="示例因子", category="technical",
                formula="close / close.shift(1) - 1", author="test")
    base.update(kw)
    return FactorMeta(**base)


# ---------------- 版本工具 ----------------
def test_parse_and_bump_version():
    assert parse_version("1.2.3") == (1, 2, 3)
    assert bump_version("1.2.3", "patch") == "1.2.4"
    assert bump_version("1.2.3", "minor") == "1.3.0"
    assert bump_version("1.2.3", "major") == "2.0.0"
    with pytest.raises(FactorMetaError):
        parse_version("1.2")
    with pytest.raises(FactorMetaError):
        bump_version("1.0.0", "nope")


# ---------------- 校验 ----------------
@pytest.mark.parametrize("kwargs,msg", [
    ({"factor_id": "Bad Id"}, "factor_id"),
    ({"factor_id": "x"}, "factor_id"),
    ({"name": "  "}, "name"),
    ({"category": "unknown_cat"}, "category"),
    ({"formula": ""}, "formula"),
    ({"version": "1.0"}, "version"),
    ({"status": "archived"}, "status"),
    ({"gate_status": "maybe"}, "gate_status"),
    ({"params": ["a"]}, "params"),
    ({"dependencies": "close"}, "dependencies"),
    ({"dependencies": [1]}, "dependencies"),
    ({"metrics": []}, "metrics"),
    ({"lineage": []}, "lineage"),
])
def test_validate_rejects(kwargs, msg):
    with pytest.raises(FactorMetaError) as e:
        _meta(**kwargs).validate()
    assert msg in str(e.value)


def test_validate_accepts_and_fills_defaults():
    m = _meta().validate()
    assert m.status == "draft" and m.gate_status == "not_evaluated"
    assert m.lineage["parents"] == [] and m.lineage["changes"] == []


def test_from_dict_missing_required():
    with pytest.raises(FactorMetaError):
        FactorMeta.from_dict({"factor_id": "a_ok"})


def test_roundtrip_dict():
    m = _meta().validate()
    m2 = FactorMeta.from_dict(m.to_dict())
    assert m2.to_dict() == m.to_dict()


# ---------------- CRUD ----------------
def test_register_get_contains_len(reg):
    reg.register(_meta())
    assert "demo_factor" in reg
    assert "missing" not in reg
    assert len(reg) == 1
    got = reg.get("demo_factor")
    assert got.name == "示例因子" and got.version == "0.1.0"
    assert reg.get("missing") is None


def test_register_duplicate_raises(reg):
    reg.register(_meta())
    with pytest.raises(FactorExistsError):
        reg.register(_meta())


def test_register_accepts_dict(reg):
    d = _meta().to_dict()
    reg.register(d)
    assert reg.get("demo_factor") is not None


def test_list_filters(reg):
    reg.register(_meta())
    reg.register(_meta(factor_id="b_factor", category="margin"))
    assert len(reg.list()) == 2
    assert [m.factor_id for m in reg.list(category="margin")] == ["b_factor"]
    assert reg.list(status="verified") == []
    assert len(reg.list(limit=1)) == 1


def test_update_bumps_version_and_logs(reg):
    reg.register(_meta())
    m = reg.update("demo_factor", {"name": "改名"}, bump="patch", reason="rename")
    assert m.version == "0.1.1"
    assert m.lineage["changes"][-1]["reason"] == "rename"
    actions = [e["action"] for e in reg.lineage_events("demo_factor")]
    assert actions == ["register", "update"]


def test_update_auto_bump_minor_for_formula(reg):
    reg.register(_meta())
    m = reg.update("demo_factor", {"formula": "close.pct_change()"}, bump="auto")
    assert m.version == "0.2.0"
    m = reg.update("demo_factor", {"name": "再改名"}, bump="auto")
    assert m.version == "0.2.1"


def test_update_no_bump(reg):
    reg.register(_meta())
    m = reg.update("demo_factor", {"metrics": {"ic": 0.1}}, bump=None)
    assert m.version == "0.1.0"


def test_update_rejects_unknown_field_and_id_change(reg):
    reg.register(_meta())
    with pytest.raises(FactorMetaError):
        reg.update("demo_factor", {"nope": 1})
    with pytest.raises(FactorMetaError):
        reg.update("demo_factor", {"factor_id": "other"})


def test_update_missing_raises(reg):
    with pytest.raises(FactorNotFoundError):
        reg.update("missing", {"name": "x"})


def test_lineage_changes_trimmed(reg):
    reg.register(_meta())
    for i in range(60):
        reg.update("demo_factor", {"name": f"n{i}"}, bump="patch")
    assert len(reg.get("demo_factor").lineage["changes"]) == 50
    assert len(reg.lineage_events("demo_factor")) == 61


def test_delete_soft_and_hard(reg):
    reg.register(_meta())
    reg.delete("demo_factor")
    assert reg.get("demo_factor").status == "deprecated"
    reg.delete("demo_factor", hard=True)
    assert reg.get("demo_factor") is None
    with pytest.raises(FactorNotFoundError):
        reg.delete("demo_factor")


def test_set_metrics_and_gate(reg):
    reg.register(_meta())
    m = reg.set_metrics("demo_factor", {"ic": 0.05, "icir": 0.6})
    assert m.metrics["ic"] == 0.05 and m.version == "0.1.0"
    m = reg.set_gate_status("demo_factor", "passed")
    assert m.gate_status == "passed"
    with pytest.raises(FactorMetaError):
        reg.set_gate_status("demo_factor", "great")


def test_export_json(reg, tmp_path):
    reg.register(_meta())
    p = reg.export_json(str(tmp_path / "out" / "reg.json"))
    data = json.load(open(p, encoding="utf-8"))
    assert data["count"] == 1 and data["factors"][0]["factor_id"] == "demo_factor"


def test_readonly_rejects_writes(tmp_path):
    p = str(tmp_path / "r.sqlite")
    rw = FactorRegistry(p)
    rw.register(_meta())
    rw.close()
    ro = FactorRegistry(p, readonly=True)
    assert ro.get("demo_factor") is not None
    with pytest.raises(PermissionError):
        ro.register(_meta(factor_id="other_one"))
    ro.close()


def test_context_manager(tmp_path):
    p = str(tmp_path / "c.sqlite")
    with FactorRegistry(p) as r:
        r.register(_meta())
    assert os.path.exists(p)


# ---------------- 内置因子 ----------------
def test_builtin_metas_count_and_categories():
    metas = builtin_metas()
    assert len(metas) == 27
    cats = {m.category for m in metas}
    assert cats <= set(CATEGORIES)
    margin = [m for m in metas if m.category == "margin"]
    assert len(margin) == 4
    for m in metas:
        assert m.status in STATUSES


def test_builtin_names_match_indicator_output():
    """守卫：注册表登记的内置因子名必须与 indicators.compute_all 实际输出一致（防口径漂移）。"""
    import numpy as np
    import pandas as pd
    from src.indicators import compute_all

    n = 80
    df = pd.DataFrame({
        "trade_date": pd.date_range("2020-01-01", periods=n).astype(str),
        "open": np.arange(n) + 10.0, "high": np.arange(n) + 11.0,
        "low": np.arange(n) + 9.0, "close": np.arange(n) + 10.0,
        "volume": np.arange(n) + 100.0, "amount": (np.arange(n) + 100) * 10.0,
    })
    out, _ = compute_all(df)
    registered = {m.factor_id for m in builtin_metas() if m.category != "margin"}
    assert registered == set(out.keys())


def test_seed_builtin_idempotent(reg):
    added, skipped = seed_builtin(reg)
    assert len(added) == 27 and skipped == []
    added2, skipped2 = seed_builtin(reg)
    assert added2 == [] and len(skipped2) == 27
    assert len(reg) == 27


# ---------------- 惰性导出 ----------------
def test_package_lazy_exports():
    import src.factors as f

    assert f.FactorRegistry is not None
    assert f.StandardizePipeline is not None
    assert f.CUSTOM_FACTOR_CAP == 20
    with pytest.raises(AttributeError):
        f.not_a_real_name
