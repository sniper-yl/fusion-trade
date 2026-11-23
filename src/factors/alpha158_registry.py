"""Alpha158 注册（SL-DEV-011 · 20 收敛）。

158 个公式**一个都不丢**，全留在 `alpha158.py` 与 `alpha158_expressions.py`；
本模块只管「哪些进注册表活跃态」：

- **默认（`subset="whitelist"`）**：20 个白名单因子注册为 `draft`，其余 **138 个以
  `deprecated` 落库**（软删——代码、公式、血缘全保留，不物理删除）；
- **解禁路径**：注册非白名单因子必须显式 `force=True` **且**给 `lineage_note`
  （写清为何解禁），否则 `SubsetGateError` 直接拒绝，防「手滑把 138 个放回研究流程」；
- **白名单是锁定的**：`config/alpha158_subset_20.json` 带 `whitelist_sha256`，
  成员被改动即报错（锁后不换，换一个＝多试一次）。

边界：只写注册表（`data/factor_registry/factor_registry.sqlite`），不写生产库；
不含任何因子计算逻辑；不跑有效性检验。
"""
from __future__ import annotations

import hashlib
import json
import os

from .alpha158 import ALPHA158_COUNT, FACTOR_FUNCS
from .alpha158_expressions import EXPRESSIONS
from .registry import FactorExistsError, FactorMeta, FactorNotFoundError

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CATALOG_PATH = os.path.join(ROOT, "config", "factor_catalog.json")
WHITELIST_PATH = os.path.join(ROOT, "config", "alpha158_subset_20.json")

SOURCE_TIER = "照搬"
VERSION = "1.0.0"
SUBSET_SIZE = 20
DEPRECATION_REASON = "sl-dev-011 20 收敛：非白名单成员，软删（公式与血缘保留）"

# 组别 → 注册表 category
GROUP_CATEGORY = {"kbar": "price", "price": "price", "rolling": "technical"}
VOLUME_BASES = ("corr", "cord", "vma", "vstd", "wvma", "vsump", "vsumn", "vsumd")


class SubsetGateError(PermissionError):
    """非白名单因子注册未获授权（或白名单被篡改/结构不合规）。"""


def _split(factor_id):
    # alpha158_<group>_<window>_<base>
    parts = factor_id.split("_")
    return parts[1], int(parts[2]), "_".join(parts[3:])


def _category(factor_id):
    group, _w, base = _split(factor_id)
    if group == "rolling" and base in VOLUME_BASES:
        return "volume"
    return GROUP_CATEGORY[group]


def _fields(expr):
    return [f for f in ("open", "high", "low", "close", "volume", "vwap")
            if f"${f}" in expr]


# ---------------------------------------------------------------- 白名单（事前锁定）
def whitelist_document(path=WHITELIST_PATH):
    """读取白名单原始文档（不做校验；校验见 `load_whitelist`）。"""
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def whitelist_sha256(factor_ids):
    """白名单指纹：`sha256("\\n".join(sorted(ids)))`，UTF-8。"""
    return hashlib.sha256("\n".join(sorted(factor_ids)).encode("utf-8")).hexdigest()


def load_whitelist(path=WHITELIST_PATH):
    """读取并**校验**白名单，返回排序后的 factor_id 列表。

    fail-closed：条数≠20、有重复、含未知 factor_id、指纹不符 —— 一律抛
    `SubsetGateError`，绝不返回一个"大概能用"的列表。
    """
    doc = whitelist_document(path)
    entries = doc.get("factors") or []
    ids = [e.get("factor_id") for e in entries]
    if len(ids) != SUBSET_SIZE:
        raise SubsetGateError(
            f"白名单条数须为 {SUBSET_SIZE}，实为 {len(ids)}（{path}）")
    if any(not i for i in ids):
        raise SubsetGateError("白名单存在空 factor_id")
    if len(set(ids)) != len(ids):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        raise SubsetGateError(f"白名单有重复条目：{dup}")
    unknown = sorted(set(ids) - set(FACTOR_FUNCS))
    if unknown:
        raise SubsetGateError(f"白名单含非 Alpha158 因子：{unknown}")
    want = doc.get("whitelist_sha256") or ""
    got = whitelist_sha256(ids)
    if want != got:
        raise SubsetGateError(
            f"白名单指纹不符（锁后被动过）：文件内 {want[:12]}… 实测 {got[:12]}…；"
            "锁后不换，确需调整须守门人另立单")
    return sorted(ids)


def whitelist_reasons(path=WHITELIST_PATH):
    """返回 {factor_id: 入选理由}，供写入注册表 metrics 便于追溯。"""
    return {e["factor_id"]: e.get("reason", "")
            for e in whitelist_document(path).get("factors", [])}


# ---------------------------------------------------------------- 元数据
def _meta(factor_id, *, author, active, reason="", unlock_note=None):
    group, window, base = _split(factor_id)
    expr = EXPRESSIONS[factor_id]
    metrics = {"source_tier": SOURCE_TIER,
               "subset": "whitelist" if active else "excluded"}
    if active and reason:
        metrics["whitelist_reason"] = reason
    if unlock_note:
        metrics["unlock_note"] = unlock_note
    lineage = {"parents": [], "changes": [],
               "source": "qlib.contrib.data.loader.Alpha158DL (MIT)"}
    if unlock_note:
        lineage["changes"] = [{"action": "force_unlock", "by": author,
                               "reason": unlock_note}]
    return FactorMeta(
        factor_id,
        name=f"Alpha158 {base.upper()}{window if window else ''}",
        category=_category(factor_id),
        formula=expr,
        params={"window": window, "qlib_group": group, "qlib_name": base.upper()},
        dependencies=_fields(expr),
        version=VERSION,
        status="draft" if active else "deprecated",
        author=author,
        lineage=lineage,
        metrics=metrics,
    )


def alpha158_metas(author="sl-dev-011", *, whitelist=None):
    """返回 **158** 条元数据（不写库）：白名单 20 为 `draft`，其余 138 为 `deprecated`。"""
    wl = set(load_whitelist() if whitelist is None else whitelist)
    reasons = whitelist_reasons()
    return [_meta(fid, author=author, active=fid in wl, reason=reasons.get(fid, ""))
            for fid in sorted(FACTOR_FUNCS)]


# ---------------------------------------------------------------- 门禁
def _require_force(force, lineage_note, outsiders, scope):
    """非白名单注册的强制门禁：必须 force=True **且**有非空血缘说明。"""
    preview = ", ".join(outsiders[:6]) + (" …" if len(outsiders) > 6 else "")
    if not force:
        raise SubsetGateError(
            f"{scope}含 {len(outsiders)} 个非白名单 Alpha158 因子（{preview}）；"
            "默认拒绝注册。确需解禁须显式 force=True 并写 lineage_note 说明理由")
    note = str(lineage_note or "").strip()
    if not note:
        raise SubsetGateError(
            "force=True 必须同时提供非空 lineage_note（为何解禁、依据哪份派单），"
            "否则事后无法追溯")
    return note


def _resolve_targets(subset, wl, force, lineage_note):
    """解析目标集合 → {factor_id: 是否活跃}。"""
    if subset == "whitelist":
        return {fid: (fid in wl) for fid in FACTOR_FUNCS}, None
    if subset == "all":
        ids = list(FACTOR_FUNCS)
        scope = "subset='all'（全集）"
    else:
        try:
            ids = list(subset)
        except TypeError:
            raise SubsetGateError(
                f"subset 只接受 'whitelist' / 'all' / factor_id 可迭代对象，收到 {subset!r}")
        scope = "显式子集"
    unknown = sorted({i for i in ids if i not in FACTOR_FUNCS})
    if unknown:
        raise FactorNotFoundError(f"非 Alpha158 因子：{unknown}")
    outsiders = sorted({i for i in ids} - wl)
    note = _require_force(force, lineage_note, outsiders, scope) if outsiders else None
    return {fid: True for fid in ids}, note


def register_alpha158(registry, *, author="sl-dev-011", actor="seed-alpha158",
                      skip_existing=True, subset="whitelist",
                      force=False, lineage_note=None):
    """注册 Alpha158 因子。**默认只激活白名单 20，其余 138 以 deprecated 落库。**

    subset
        `"whitelist"`（默认）—— 20 `draft` + 138 `deprecated`，共 158 行；
        `"all"` —— 158 全 `draft`（须 `force=True` + `lineage_note`）；
        factor_id 可迭代 —— 指定子集全 `draft`（含非白名单须 `force=True` + `lineage_note`）。

    返回 `(added, skipped)`：`added` 为本次**写入**的因子（新增，或既有行状态被校正
    到目标态——含 138 条软删落库）；`skipped` 为已处于目标态的因子。
    幂等：重复调用不会重复写库，也不会把已 deprecated 的行改回 draft。
    """
    wl = set(load_whitelist())
    targets, unlock_note = _resolve_targets(subset, wl, force, lineage_note)
    reasons = whitelist_reasons()

    added, skipped = [], []
    for fid in sorted(targets):
        active = targets[fid]
        cur = registry.get(fid)
        if cur is None:
            registry.register(
                _meta(fid, author=author, active=active,
                      reason=reasons.get(fid, ""), unlock_note=unlock_note),
                actor=actor)
            added.append(fid)
            continue
        if active and cur.status == "deprecated":
            registry.update(fid, {"status": "draft",
                                  "metrics": dict(cur.metrics, subset="whitelist")},
                            bump=None, actor=actor,
                            reason=unlock_note or "白名单成员恢复活跃（sl-dev-011）")
            added.append(fid)
        elif (not active) and cur.status != "deprecated":
            registry.delete(fid, actor=actor)
            added.append(fid)
        else:
            if not skip_existing:
                raise FactorExistsError(f"factor_id 已存在：{fid}")
            skipped.append(fid)
    return added, skipped


# ---------------------------------------------------------------- 覆盖校验
def verify_catalog_coverage(registry, catalog_path=CATALOG_PATH, *, whitelist=None):
    """校验 185 条清单与注册表一一对应，且 Alpha158 活跃态恰为白名单 20。

    口径（SL-DEV-011 调整，**保留 SL-DEV-009 的 D4 保护**）：
    - `present`：不区分 status —— 清单条目必须都在册（软删仍在册，公式/血缘不丢）；
    - `missing`：**应活跃却未活跃**的清单条目。白名单成员或内置/两融因子被软删
      即计入（等价旧口径「软删不算覆盖」，删掉一个因子照样 FAIL）；
    - `extra`：清单外多出的登记项；
    - `alpha158_unexpected_active`：被 `force` 解禁的非白名单因子（如实列出，不隐藏）。
    """
    with open(catalog_path, encoding="utf-8") as fh:
        catalog = json.load(fh)
    want_all = {f["factor_id"] for f in catalog["factors"]}
    wl = set(load_whitelist() if whitelist is None else whitelist)
    excluded = set(FACTOR_FUNCS) - wl

    metas = registry.list()
    present = {m.factor_id for m in metas}
    active = {m.factor_id for m in metas if m.status != "deprecated"}
    expected_active = want_all - excluded

    missing = sorted(expected_active - active)
    extra = sorted(present - want_all)
    active_a158 = active & set(FACTOR_FUNCS)
    return {
        "catalog": len(want_all),
        "registry": len(present),
        "active": len(active),
        "expected_active": len(expected_active),
        "missing": missing,
        "extra": extra,
        "alpha158_active": len(active_a158),
        "alpha158_deprecated": len(present & excluded),
        "alpha158_unexpected_active": sorted(active_a158 - wl),
        "ok": (not missing and not extra
               and wl <= active_a158
               and ALPHA158_COUNT == 158),
    }
