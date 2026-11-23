"""SL-DEV-011 · Alpha158 收敛 20 个：白名单锁定 + 非白名单门禁。

覆盖派单 §三 六项验收里可自动化的部分：
- 白名单结构（20 条 / 分层覆盖 / 算子唯一 / 指纹）
- 挑选理由无业绩字样（与业绩无关）
- mtime 门禁（白名单早于任何针对这 20 个因子的有效性检验产物）
- 默认注册态（20 draft + 138 deprecated，共 158 行）
- 门禁负向用例（subset='all' / 显式非白名单 / force 缺血缘 三路拒绝）
- 幂等与迁移（158 draft → 138 deprecated，血缘留痕）
- 向后兼容（公式不丢、清单 185 全枚举仍在）
"""
from __future__ import annotations

import json
import os
import re

import pytest

from src.factors.alpha158 import ALPHA158_COUNT, FACTOR_FUNCS
from src.factors.alpha158_expressions import EXPRESSIONS
from src.factors.alpha158_registry import (
    SUBSET_SIZE, WHITELIST_PATH, SubsetGateError, alpha158_metas,
    load_whitelist, register_alpha158, verify_catalog_coverage,
    whitelist_document, whitelist_sha256,
)
from src.factors.registry import FactorRegistry, builtin_metas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "config", "factor_catalog.json")

# 业绩类字样：挑选理由里出现即判违规（只扫理由字段，不扫"禁用声明"本身）
BANNED = re.compile(
    r"(?<![A-Za-z])(IC|ICIR|IR|RankIC)(?![A-Za-z])|"
    r"\bt\s*[值=]|\bp\s*[值=<>]|"
    r"收益|胜率|夏普|回撤|超额|绩效|表现|业绩|"
    r"\bIC_|\bic_mean|\bicir",
    re.IGNORECASE,
)


@pytest.fixture()
def doc():
    return whitelist_document()


@pytest.fixture()
def wl(doc):
    return [f["factor_id"] for f in doc["factors"]]


# ---------------------------------------------------------------- 一、白名单结构
def test_whitelist_locked_and_sized(doc, wl):
    assert doc["locked"] is True
    assert doc["task"] == "SL-DEV-011"
    assert doc["no_performance_basis"] is True
    assert len(wl) == SUBSET_SIZE == 20
    assert len(set(wl)) == 20, "白名单有重复"
    assert all(f in FACTOR_FUNCS for f in wl), "白名单含非 Alpha158 因子"


def test_whitelist_hash_matches(wl, doc):
    """指纹必须与内容一致（锁后不换）。"""
    assert doc["whitelist_sha256"] == whitelist_sha256(wl)
    assert load_whitelist() == sorted(wl)


def test_whitelist_layered_coverage(doc):
    """分层覆盖：kbar 2~3 / price 1~2 / rolling 五窗各 3~4。"""
    by_group = {}
    by_window = {}
    for f in doc["factors"]:
        by_group[f["group"]] = by_group.get(f["group"], 0) + 1
        by_window[(f["group"], f["window"])] = by_window.get((f["group"], f["window"]), 0) + 1

    assert 2 <= by_group.get("kbar", 0) <= 3, by_group
    assert 1 <= by_group.get("price", 0) <= 2, by_group
    assert by_group.get("rolling", 0) == sum(
        by_window.get(("rolling", w), 0) for w in (5, 10, 20, 30, 60))
    for w in (5, 10, 20, 30, 60):
        n = by_window.get(("rolling", w), 0)
        assert 3 <= n <= 4, f"窗口 {w} 有 {n} 个，须 3~4"
    assert sum(by_group.values()) == 20


def test_whitelist_bases_unique(doc):
    """算子基名互不重复——最大化算子覆盖，而不是同一算子刷满窗口。"""
    bases = [f["base"] for f in doc["factors"]]
    assert len(bases) == len(set(bases)) == 20
    # 窗口维度不得坍缩到单一窗口
    assert len({f["window"] for f in doc["factors"]}) >= 4


def test_whitelist_reason_is_structural_only(doc):
    """约束 2：挑选理由禁引任何业绩指标。"""
    for f in doc["factors"]:
        reason = (f.get("reason") or "").strip()
        assert reason, f"{f['factor_id']} 缺入选理由"
        hit = BANNED.search(reason)
        assert hit is None, f"{f['factor_id']} 理由含业绩字样 {hit.group(0)!r}：{reason}"


def test_whitelist_expr_matches_implementation(doc):
    """白名单记录的公式必须与实现逐字一致（防白名单与代码脱节）。"""
    for f in doc["factors"]:
        assert f["qlib_expr"] == EXPRESSIONS[f["factor_id"]], f["factor_id"]


def test_whitelist_structure_consistent_with_id(doc):
    """factor_id 里的 group/window/base 必须与结构化字段一致。"""
    for f in doc["factors"]:
        parts = f["factor_id"].split("_")
        assert parts[1] == f["group"]
        assert int(parts[2]) == f["window"]
        assert "_".join(parts[3:]) == f["base"]


def test_whitelist_tamper_detected(tmp_path, doc):
    """锁后改成员 → load_whitelist 必须报错（不是静默放行）。"""
    bad = json.loads(json.dumps(doc))
    bad["factors"][0]["factor_id"] = "alpha158_rolling_60_rsqr"   # 换成另一个已存在的
    bad["factors"][1]["factor_id"] = "alpha158_kbar_0_kup"        # 与第 0 条重复
    p = tmp_path / "wl.json"
    p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SubsetGateError):
        load_whitelist(str(p))


def test_whitelist_hash_tamper_detected(tmp_path, doc):
    """换掉一个成员（条数不变、无重复、id 合法）→ 只能靠指纹抓到。"""
    bad = json.loads(json.dumps(doc))
    old = bad["factors"][0]["factor_id"]
    new = "alpha158_rolling_5_rank"
    assert new not in [f["factor_id"] for f in bad["factors"]]
    parts = new.split("_")
    bad["factors"][0].update(factor_id=new, group=parts[1],
                             window=int(parts[2]), base="_".join(parts[3:]),
                             qlib_expr=EXPRESSIONS[new])
    p = tmp_path / "wl_swap.json"
    p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SubsetGateError, match="指纹"):
        load_whitelist(str(p))
    # 反证：把指纹同步更新后就不再报错（说明抓到的确实是"内容变了"）
    bad["whitelist_sha256"] = whitelist_sha256([f["factor_id"] for f in bad["factors"]])
    p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    assert old not in load_whitelist(str(p))


def test_whitelist_bad_count_rejected(tmp_path, doc):
    bad = json.loads(json.dumps(doc))
    bad["factors"] = bad["factors"][:19]
    p = tmp_path / "wl19.json"
    p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SubsetGateError):
        load_whitelist(str(p))


# ---------------------------------------------------------------- 二、mtime 门禁
def test_whitelist_mtime_precedes_any_ic_artifact(wl):
    """约束 1：白名单 mtime 必须早于任何针对这 20 个因子的有效性检验产物。

    实现：全仓扫 data/ 下产物类 JSON（文件名含 result/candidate/ic/acceptance/
    matrix/eval），若某文件同时含白名单因子 id **与** IC 字段，则该文件 mtime 必须
    晚于白名单（即白名单先锁、后评估）；实测此类文件数为 0 —— 20 个因子从未被评估过。
    """
    wl_mtime = os.path.getmtime(WHITELIST_PATH)
    id_set = set(wl)
    ic_keys = ("ic_mean", "icir", "rankic", "ic_win_rate", "t_value")
    offenders = []
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "data")):
        for name in files:
            low = name.lower()
            if not low.endswith(".json"):
                continue
            if not any(k in low for k in ("result", "candidate", "ic", "acceptance",
                                          "matrix", "eval", "scan")):
                continue
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) > 8 * 1024 * 1024:
                    continue
                text = open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            if not any(f in text for f in id_set):
                continue
            if not any(k in text for k in ic_keys):
                continue
            offenders.append((os.path.relpath(path, ROOT), os.path.getmtime(path)))
    later = [p for p, m in offenders if m < wl_mtime]
    assert not later, f"这些文件含白名单因子的检验结果且早于白名单：{later}"


# ---------------------------------------------------------------- 三、默认注册态
def _empty():
    return FactorRegistry(":memory:")


def test_metas_default_is_20_active_138_deprecated():
    metas = alpha158_metas()
    assert len(metas) == 158 and ALPHA158_COUNT == 158
    active = [m for m in metas if m.status == "draft"]
    deprecated = [m for m in metas if m.status == "deprecated"]
    assert len(active) == 20 and len(deprecated) == 138
    wl = set(load_whitelist())
    assert {m.factor_id for m in active} == wl
    for m in active:
        assert m.metrics["subset"] == "whitelist" and m.metrics.get("whitelist_reason")
    for m in deprecated:
        assert m.metrics["subset"] == "excluded"


def test_default_registration_state():
    r = _empty()
    added, skipped = register_alpha158(r)
    assert len(added) == 158 and skipped == []
    assert len(r.list()) == 158
    assert len(r.list(status="draft")) == 20
    assert len(r.list(status="deprecated")) == 138
    assert {m.factor_id for m in r.list(status="draft")} == set(load_whitelist())
    r.close()


def test_registration_idempotent():
    r = _empty()
    register_alpha158(r)
    added2, skipped2 = register_alpha158(r)
    assert added2 == [] and len(skipped2) == 158
    assert len(r.list(status="draft")) == 20
    r.close()


def test_migration_from_full_draft():
    """SL-DEV-009 遗留态（158 全 draft）→ 迁移后 138 软删，血缘留痕。"""
    r = _empty()
    register_alpha158(r, subset="all", force=True, lineage_note="单测：构造 158 全 draft 遗留态")
    assert len(r.list(status="draft")) == 158
    added, skipped = register_alpha158(r)
    assert len(added) == 138 and len(skipped) == 20
    assert len(r.list(status="draft")) == 20
    assert len(r.list(status="deprecated")) == 138
    events = [e for e in r.lineage_events() if e["action"] == "update"]
    assert events, "软删必须留下血缘事件"
    r.close()


# ---------------------------------------------------------------- 四、门禁负向用例
def test_gate_rejects_subset_all_without_force():
    r = _empty()
    with pytest.raises(SubsetGateError, match="非白名单"):
        register_alpha158(r, subset="all")
    assert len(r.list()) == 0, "被拒绝时不得写入任何行"
    r.close()


def test_gate_rejects_force_without_lineage_note():
    r = _empty()
    with pytest.raises(SubsetGateError, match="lineage_note"):
        register_alpha158(r, subset="all", force=True)
    with pytest.raises(SubsetGateError, match="lineage_note"):
        register_alpha158(r, subset="all", force=True, lineage_note="   ")
    assert len(r.list()) == 0
    r.close()


def test_gate_rejects_explicit_outsider():
    r = _empty()
    wl = load_whitelist()
    outsider = "alpha158_rolling_5_rank"
    assert outsider not in wl
    with pytest.raises(SubsetGateError, match="非白名单"):
        register_alpha158(r, subset=[wl[0], outsider])
    r.close()


def test_gate_allows_explicit_whitelist_subset():
    """显式传白名单成员不算越界，无需 force。"""
    r = _empty()
    wl = load_whitelist()
    added, skipped = register_alpha158(r, subset=wl[:3])
    assert len(added) == 3 and skipped == []
    r.close()


def test_gate_force_unlock_passes_and_records_lineage():
    r = _empty()
    note = "单测：依据某派单解禁一个非白名单因子"
    added, _ = register_alpha158(r, subset=["alpha158_rolling_5_rank"],
                                 force=True, lineage_note=note)
    assert added == ["alpha158_rolling_5_rank"]
    m = r.get("alpha158_rolling_5_rank")
    assert m.status == "draft"
    assert m.metrics.get("unlock_note") == note
    assert m.lineage["changes"][0]["action"] == "force_unlock"
    # 未受影响的因子不得被顺手注册
    assert len(r.list()) == 1
    r.close()


def test_unknown_factor_id_rejected():
    from src.factors.registry import FactorNotFoundError
    r = _empty()
    with pytest.raises(FactorNotFoundError):
        register_alpha158(r, subset=["alpha158_not_a_real_factor"], force=True,
                          lineage_note="单测")
    r.close()


def test_skip_existing_false_still_raises():
    from src.factors.registry import FactorExistsError
    r = _empty()
    register_alpha158(r)
    with pytest.raises(FactorExistsError):
        register_alpha158(r, skip_existing=False)
    r.close()


# ---------------------------------------------------------------- 五、覆盖校验口径
def _seeded():
    r = _empty()
    for meta in builtin_metas():
        r.register(meta)
    register_alpha158(r)
    return r


def test_coverage_ok_with_20_active():
    r = _seeded()
    cov = verify_catalog_coverage(r)
    assert cov["ok"] is True, cov
    assert cov["catalog"] == cov["registry"] == 185
    assert cov["alpha158_active"] == 20
    assert cov["alpha158_deprecated"] == 138
    assert cov["missing"] == [] and cov["extra"] == []
    assert cov["alpha158_unexpected_active"] == []
    r.close()


def test_coverage_fails_when_whitelist_member_soft_deleted():
    """D4 保护仍在：软删一个白名单成员必须 FAIL 且指名道姓。"""
    r = _seeded()
    r.delete("alpha158_rolling_5_roc")
    cov = verify_catalog_coverage(r)
    assert cov["ok"] is False
    assert cov["missing"] == ["alpha158_rolling_5_roc"]
    assert cov["alpha158_active"] == 19
    r.close()


def test_coverage_reports_forced_unlock():
    """force 解禁如实上报，不隐藏。"""
    r = _seeded()
    register_alpha158(r, subset=["alpha158_rolling_5_rank"], force=True,
                      lineage_note="单测：上报用")
    cov = verify_catalog_coverage(r)
    assert cov["alpha158_unexpected_active"] == ["alpha158_rolling_5_rank"]
    assert cov["alpha158_active"] == 21
    r.close()


# ---------------------------------------------------------------- 六、向后兼容
def test_formulas_not_lost():
    """公式一个都不丢：158 表达式 + 158 实现函数仍在。"""
    assert len(EXPRESSIONS) == 158
    assert len(FACTOR_FUNCS) == 158
    assert set(EXPRESSIONS) == set(FACTOR_FUNCS)


def test_catalog_still_full_enumeration():
    with open(CATALOG, encoding="utf-8") as fh:
        cat = json.load(fh)
    assert cat["counts"]["total"] == 185
    assert cat["counts"]["by_family"]["alpha158"] == 158


def test_public_exports():
    import src.factors as pkg
    for name in ("register_alpha158", "alpha158_metas", "verify_catalog_coverage",
                 "SubsetGateError", "load_alpha158_whitelist", "ALPHA158_SUBSET_SIZE"):
        assert hasattr(pkg, name), name
    assert pkg.ALPHA158_SUBSET_SIZE == 20
