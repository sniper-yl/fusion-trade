"""因子生命周期管理（状态机 + 版本 + 血缘）。

状态机（只允许下列迁移，越级一律拒绝）：

    draft ──► verified ──► production
      ▲           │  ▲         │
      │           ▼  │         ▼
      └──────  deprecated ◄────┘

- `verified` 要求元数据里已有指标证据（至少 ic 与 icir），防止"没算过就标已验证"；
- `production` 要求 `gate_status == "passed"`——gate 结论只能由守门人/准入流程写入，
  开发侧不得自证（越级须显式 `force=True` 并写明理由，血缘留痕）；
- `deprecated` 保留元数据与血缘，不物理删除。

本模块只改注册表状态，不做任何计算、不写生产库。
"""
from __future__ import annotations

ALLOWED_TRANSITIONS = {
    "draft": {"verified", "deprecated"},
    "verified": {"draft", "production", "deprecated"},
    "production": {"verified", "deprecated"},
    "deprecated": {"draft"},
}

STATUS_ORDER = ("draft", "verified", "production", "deprecated")


class TransitionError(ValueError):
    """非法状态迁移。"""


def can_transition(from_status, to_status):
    return to_status in ALLOWED_TRANSITIONS.get(from_status, set())


def _has_metrics(meta):
    m = meta.metrics or {}
    return m.get("ic") is not None and m.get("icir") is not None


def promote(registry, factor_id, to_status, *, actor="system", reason="", force=False):
    """状态迁移。返回更新后的 FactorMeta。

    守卫：
      - verified     需 metrics 含 ic + icir
      - production   需 gate_status == "passed"
      - 越级/无证据  除非 force=True（会写入血缘，供复核追溯）
    """
    meta = registry.get(factor_id)
    if meta is None:
        raise KeyError(f"factor_id 不存在：{factor_id}")
    if to_status not in STATUS_ORDER:
        raise TransitionError(f"未知状态 {to_status!r}，可用：{STATUS_ORDER}")
    if meta.status == to_status:
        return meta
    if not can_transition(meta.status, to_status) and not force:
        raise TransitionError(
            f"非法迁移 {meta.status} → {to_status}（允许：{sorted(ALLOWED_TRANSITIONS.get(meta.status, []))}）")
    if to_status == "verified" and not _has_metrics(meta) and not force:
        raise TransitionError("转 verified 需先写入 metrics（至少 ic 与 icir），禁止空证据升状态")
    if to_status == "production" and meta.gate_status != "passed" and not force:
        raise TransitionError(
            f"转 production 需 gate_status='passed'，当前 {meta.gate_status!r}；"
            "gate 结论不由开发侧写入")

    before = meta.status
    registry.update(factor_id, {"status": to_status}, bump=None, actor=actor,
                    reason=reason or f"{before} -> {to_status}")
    registry.add_event(factor_id, "status_change", meta.version, meta.version, actor,
                       {"from": before, "to": to_status, "forced": bool(force),
                        "reason": reason})
    return registry.get(factor_id)


def link_parent(registry, child_id, parent_id, *, actor="system", note=""):
    """登记血缘：child 由 parent 派生（只登记，不推断计算关系）。"""
    for fid in (child_id, parent_id):
        if registry.get(fid) is None:
            raise KeyError(f"factor_id 不存在：{fid}")
    child = registry.get(child_id)
    parents = list(child.lineage.get("parents", []))
    if parent_id in parents:
        return child
    parents.append(parent_id)
    registry.update(child_id, {"lineage": {**child.lineage, "parents": parents}},
                    bump=None, actor=actor, reason=note or f"link parent {parent_id}")
    registry.add_event(child_id, "link_parent", child.version, child.version, actor,
                       {"parent": parent_id, "note": note})
    return registry.get(child_id)


def history(registry, factor_id):
    """该因子的完整审计流水（append-only）。"""
    return registry.lineage_events(factor_id)


def summarize(registry):
    """按状态汇总计数，便于自检与看板（不上用户界面）。"""
    out = {s: 0 for s in STATUS_ORDER}
    for m in registry.list():
        out[m.status] = out.get(m.status, 0) + 1
    return out
