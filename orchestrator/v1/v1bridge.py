#!/usr/bin/env python3
"""orchestrator/v1 · v1bridge.py —— DONE 收取器：只校验、绝不代写（DS-DEV-052）

**落盘权属**（派单 §一.1）：`sessions/<role>/DONE_<id>.md` 只能由执行方角色会话写入。
本模块对 DONE 只做三件事——**读、校验、重命名归档**，不存在任何创建/写入 DONE 文件的代码路径。
双保险：`safeio.guard_write` 对 `DONE_*` 文件名一律拒绝（含 v1 内部路径），违规尝试 →
SafeWriteError + state/violations.jsonl 留痕。原型 zcode_bridge.py 的「bridge 自写 DONE」
行为**不继承**（proto 只读参考，E5 对照）。

校验项（派单 §一.2，全部不过即拒收，不补写、不生成占位）：
  1. 存在性：sessions/<期望角色>/DONE_<单号>.md；未命中则双路径回退（DS-DEV-337 T3）：
     扫本阶段目录 `DONE_*.md`，按 front-matter.task_id（或标题/正文）解析归属——
     命名不符但内容可证 → **接收并记 warning**，同时经 orchestrator.alarm 写
     `state/alarm.jsonl` 的 `naming_drift` 告警（不静默、不拒收）
  2. 单号一致：内容可证即可；文件名段 ≠ 单号 → 记 naming_drift（不再单独拒收）
  3. 角色自证：front-matter.role == 所在目录名 == 本阶段期望角色
  4. mtime 时序：DONE mtime >= PENDING 落盘登记时刻；无登记 → 不可证 → 拒收
     （原型保留行为：role 自证不符必拒——错投目录/错署名统一 receipt_rejected）

拒收处置（§一.4）：原文件移入 tasks/rejected/（时间戳不覆盖）+ state/hold/ 记因；
收取成功处置：移入 state/receipts/（不覆盖）+ state/done_inbox/<单号>.json 记录（骨架态文件）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import state_map as sm
import artifacts  # noqa: E402  D5/D7：交付件查找唯一实现（v1bridge/wakeup 共用）
from safeio import V1_ROOT, guard_move, v1_write

SESSIONS = V1_ROOT / "sessions"
STATE = V1_ROOT / "state"
TASKS = V1_ROOT / "tasks"

# D2（C-3）「报告/交付件在案但无 DONE」探测用：只查流转区存在性，不做 R11 配对。
# 与 `three_read.ARTIFACT_GLOBS` 同族 + QA 卡真实产物 `复核报告-*`（见 D7）。
ARTIFACT_GLOBS: tuple[str, ...] = artifacts.ARTIFACT_GLOBS

# 阶段 → 期望角色（dev/check=承接角色段小写；test=R11 复核会话=qa，公共条款 §四）
def expected_role(task: dict, stage: str) -> str:
    return "qa" if stage == "test" else task["role"].lower()


def parse_front(md_text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", md_text, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                v = v.strip().strip("'\"")
                out[k.strip()] = v
    return out


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def _move_keep(src: Path, dest_dir: Path) -> Path:
    """重命名归档，同名加时间戳不覆盖（原型保留行为）。
    注意：**移动≠写内容**——走 guard_move（containment-only），不受 DONE_* 禁写规则约束；
    被移动的字节原样保留，骨架全程未生成/未改写任何 DONE 内容（§一.1 权属不变）。"""
    src, dest_dir = guard_move(src, dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dst = dest_dir / src.name
    if dst.exists():
        stem, _, suf = src.name.partition(".")
        dst = dest_dir / f"{stem}_{ts()}.{suf or 'dat'}"
    src.rename(dst)
    return dst


def _content_task_id(path: Path) -> str | None:
    """从 DONE 文件内容解析归属单号（front-matter.task_id 优先，其次标题/正文）。

    DS-DEV-337 T3 双路径回退用：命名不符时按内容认单号；解析失败 → None。"""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    tid = str(parse_front(text).get("task_id") or "").strip()
    if tid:
        return tid
    head = "\n".join(text.splitlines()[:12])
    m = re.search(r"\b(?:DS|SL)-[A-Z]{2,4}-\d{2,5}(?:-[A-Z])?\b", head)
    return m.group(0) if m else None


def locate(task: dict, stage: str) -> tuple[Path | None, str | None, list[str]]:
    """返回 (本阶段目录 DONE 路径|None, 错投目录名|None, naming_drift 告警列表)。

    双路径（DS-DEV-337 T3）：
      1) 精确名 `sessions/<期望角色>/DONE_<单号>.md` → 无 drift；
      2) 期望目录内其它 `DONE_*.md` 且内容可证归属本单号 → 接收并记 naming_drift；
      3) 仍无 → 错投他目录的精确名（保留原 E3 行为）；他目录仅接受精确名——
         目录错位是权属问题，命名漂移只是格式问题，二者不混判。"""
    tid = task["task_id"]
    exp = expected_role(task, stage)
    exact = SESSIONS / exp / f"DONE_{tid}.md"
    if exact.exists():
        return exact, None, []
    drift: list[str] = []
    mine = SESSIONS / exp
    if mine.is_dir():
        for p in sorted(mine.glob("DONE_*.md")):
            if p.is_file() and _content_task_id(p) == tid:
                drift.append(f"naming_drift: 期望 DONE_{tid}.md，实际收 {p.name}（内容可证归属）")
                return p, None, drift
    for d in sorted(SESSIONS.iterdir()) if SESSIONS.is_dir() else []:
        if d.is_dir() and d.name != exp and (d / f"DONE_{tid}.md").exists():
            return d / f"DONE_{tid}.md", d.name, drift
    return None, None, drift


def validate(task: dict, done: Path, stage: str,
             pending_epoch: float | None) -> tuple[bool, list[str], dict]:
    reasons: list[str] = []
    exp = expected_role(task, stage)
    fm = parse_front(done.read_text(encoding="utf-8"))
    # DS-DEV-337 T3：单号一致性以 **内容** 为准；文件名段漂移记 warning（不拒收），
    # 由 locate 的 naming_drift 通道告警；front-matter 与任务号不符仍拒（内容不可证）。
    name_id = done.stem.removeprefix("DONE_")
    if name_id != task["task_id"] and fm.get("task_id") == task["task_id"]:
        reasons.append(f"naming_drift: 文件名段 {name_id} ≠ {task['task_id']}"
                       "（front-matter 可证归属 → 接收+告警，不拒收）")
    if fm.get("task_id") != task["task_id"]:
        reasons.append(f"front-matter task_id 不符/缺失：{fm.get('task_id')!r}")
    if done.parent.name != exp:
        reasons.append(f"角色自证不符：投于 sessions/{done.parent.name}/，本阶段期望 {exp}/")
    if fm.get("role") != exp:
        reasons.append(f"署名角色段不符：fm.role={fm.get('role')!r} ≠ 期望 {exp!r}")
    # DS-DEV-354 D-4：front-matter stage 与期望阶段一致性。
    #   比较基准 = validate 形参 stage（= board 当前阶段），不从文件名推断（infer_stage 未改动）。
    #   - fm 有 stage 且 ≠ 期望 → 拒收，reason 前缀 `stage_mismatch:`（非 naming_drift，
    #     故不进 warnings 通道、直接阻断）。
    #   - fm 缺 stage → 不拒收（DS-DEV-352 A3 legacy 三态：旧回执无 stage 仍收），
    #     记 `stage_missing:` warning（warnings 通道，不影响 ok）。
    fm_stage = fm.get("stage")
    if fm_stage is not None and fm_stage != stage:
        reasons.append(f"stage_mismatch: fm.stage={fm_stage!r} ≠ 期望 {stage!r}"
                       "（DS-DEV-354 D-4）")
    if pending_epoch is None:
        reasons.append("无 PENDING 投递登记，mtime 时序不可证 → 拒收（不默认放行）")
    elif done.stat().st_mtime < pending_epoch:
        reasons.append("mtime 早于 PENDING 投递时刻（时序倒挂）→ 拒收")
    meta = {"task_id": task["task_id"], "stage": stage, "role_dir": done.parent.name,
            "fm_role": fm.get("role"), "fm": fm,
            "warnings": ([r for r in reasons if r.startswith("naming_drift:")]
                         + ([f"stage_missing: front-matter 无 stage 键（legacy，不拒收）"
                             "（DS-DEV-354 D-4）"] if fm_stage is None else [])),
            "done_mtime": datetime.fromtimestamp(done.stat().st_mtime,
                       timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    return (not [r for r in reasons if not r.startswith("naming_drift:")]), reasons, meta


def done_landed(task_id: str, stage: str, role: str | None = None) -> bool:
    """D2/D3 复合键判定入口（**唯一实现**在 `done_receipt.done_landed`，本函数是
    供 advance 侧/外部调用方使用的具名 API；D3 跨阶段「已交付过」判定亦由其承载）。

    保守条件：当前阶段若已有 PENDING（骨架已派发过），必须按当前阶段判，不把
    更早阶段的 DONE 误当作本阶段完成（否则静默停单，违反 DS-DEV-352 复合键语义）。
    """
    import done_receipt
    return done_receipt.done_landed(task_id, stage, role)


def find_artifact(tid: str, flow_override=None) -> Path | None:
    """D2（C-3）：流转区是否存在该单的交付/复核/裁定产物（存在性判定，不做配对）。"""
    return artifacts.find_any(tid, flow_override=flow_override)


def find_role_artifact(tid: str, role: str | None, *, min_size: int = 0,
                       flow_override=None) -> Path | None:
    """D5（C-6）：按角色前缀白名单找交付件；`size > min_size` 才算非空。

    前缀顺序即优先级（D7：QA 段 `复核报告-` 先于 `交付-`）；同一前缀内按文件名序取首个。
    白名单源 = `orchestrator.accept_prefixes`（延迟导入避免循环依赖）。
    """
    prefixes: tuple[str, ...] = ("交付-",)
    try:
        import orchestrator as _orch
        prefixes = _orch.accept_prefixes(role)
    except Exception:  # noqa: BLE001  兜底：宁可只认交付件，也不放宽到全匹配
        pass
    return artifacts.find(tid, prefixes, min_size=min_size, flow_override=flow_override)


def _already_logged_no_receipt(tid: str, stage: str, pending_epoch) -> bool:
    """同 (单号,阶段) 自本轮 pending 以来是否已记过该事实行（防每轮 advance 刷屏）。"""
    hp = STATE / "history.jsonl"
    try:
        with hp.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 65536))
            tail = fh.read().decode("utf-8", "replace")
    except OSError:
        return False
    for line in reversed(tail.splitlines()):
        if "no_receipt_but_artifact" not in line or tid not in line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("task") != tid or rec.get("stage") != stage:
            continue
        if pending_epoch and not str(rec.get("pending_epoch") or "") == str(pending_epoch):
            continue
        return True
    return False


def _log_no_receipt(tid: str, stage: str, art: Path, pending_epoch) -> None:
    rec = {"at": now_iso(), "task": tid, "stage": stage,
           "event": "no_receipt_but_artifact", "artifact": art.name,
           "pending_epoch": pending_epoch,
           "note": "产物在案无 DONE：只留痕，不推进、不伪造回执"}
    try:
        v1_write("state/history.jsonl", json.dumps(rec, ensure_ascii=False) + "\n",
                 append=True)
    except Exception:  # noqa: BLE001  留痕失败不影响收取主路径
        pass


def stage_carryover(task: dict, done: Path, fm_stage: str | None,
                    stage: str) -> tuple[bool, str]:
    """M3/C-11（DS-DEV-359 方案②）：fm.stage ≠ 卡当前阶段时，判能否按「曾处阶段」沿用收取。

    返回 (ok, note)。收取条件（全过才放行；任一不满足即维持原 `stage_mismatch:` 拒收，
    失败安全）：
      a) fm.stage ∈ 本卡**曾入**阶段——即 `task["pending_at"]` 登记键（cmd_create/
         move_task 按阶段记入局时刻，即「曾处」实证；从未入局 → 拒）；
      b) fm.stage 在 STATE_ORDER 上不晚于当前阶段（未来阶段提前 DONE → 拒）；
      c) 两阶段期望收取角色一致（expected_role——跨角色阶段不得互收：test 的 qa 回执
         永远不能被当 pm-review 回执收走）；
      d) DONE mtime ≥ 该阶段入局时刻（打回重入后沿用上一轮旧回执 → 拒）。

    选型理由（二选一，交付 §三 同文）：方案①「建卡即落执行态」把 check 受理态并进
    dev，动的是「状态目录=状态」这一 advance/hold/索引对账的基准，牵一发动全身且
    历史卡不可追改；方案②只改收取侧一个纯函数+一处收口，判据全部来自卡上既有登记，
    失败安全、成功可留痕（stage_carryover 经既有 warnings→alarm 通道可见），故选②。
    """
    if not fm_stage or fm_stage == stage:
        return False, ""
    pend = task.get("pending_at") or {}
    if not isinstance(pend, dict) or fm_stage not in pend:
        return False, ""
    # C-11：链序唯一源 = state_map.SKELETON_STATES（= orchestrator.STATE_ORDER）
    # 修复：旧实现引用不存在的 sm.STATE_ORDER → 运行时 AttributeError。
    try:
        order = sm.SKELETON_STATES
        if order.index(fm_stage) > order.index(stage):
            return False, ""
    except (ValueError, AttributeError):
        pass
    if expected_role(task, fm_stage) != expected_role(task, stage):
        return False, ""
    try:
        arrival = float(pend[fm_stage])
    except (TypeError, ValueError):
        return False, ""
    try:
        mtime = done.stat().st_mtime
    except OSError:
        return False, ""
    if mtime < arrival:
        return False, ""
    note = (f"stage_carryover: fm.stage={fm_stage!r} ∈ 本卡曾处阶段（入局 "
            f"{datetime.fromtimestamp(arrival, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
            f"，DONE mtime 时序相符，期望角色 {expected_role(task, fm_stage)} 不变）"
            f"→ 卡现处 {stage!r} 仍收取（DS-DEV-359 M3/C-11 方案②）")
    return True, note


def try_recover_receipt(task: dict) -> tuple[Path | None, dict | None]:
    """DS-DEV-735 C1/D1：`rejected_no_artifact` 归档回执的条件恢复（逐字节移动，不改写）。

    仅当：
      1) `state/rejected_<tid>.json` 的 verdict == `rejected_no_artifact` 且归档回执在场；
      2) **仍过 C-6**——交付件按现有判据在场（min_size=200）；不因「恢复」放宽；
      3) 回执 front-matter 的 `task_id/role/stage` 与本卡一致；
      4) 目标 `sessions/<role>/DONE_<tid>.md` 无同名冲突。
    满足时以 `_move_keep`（guard_move + rename，字节原样）恢复到 sessions，交 collect
    走正常 front-matter/mtime/C-6 校验与归档；否则返回 (None, None)，现场不动。
    """
    tid = task["task_id"]
    stage = task["state"]
    rec_path = STATE / f"rejected_{tid}.json"
    try:
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    if rec.get("verdict") != "rejected_no_artifact" or not rec.get("at") or not rec.get("archived"):
        return None, None
    arch = V1_ROOT / str(rec["archived"])
    try:
        arch, _ = guard_move(arch, SESSIONS / expected_role(task, stage))
    except Exception:  # noqa: BLE001 —— 越界/不可移动即不恢复
        return None, None
    if not arch.is_file():
        return None, None
    # R1/C1：恢复仍必须过 C-6（交付件在场，判据与 collect 完全一致）
    art = find_role_artifact(tid, sm.role_segment(tid), min_size=200,
                             flow_override=task.get("flow_override"))
    if art is None:
        return None, None
    try:
        fm = parse_front(arch.read_text(encoding="utf-8", errors="ignore"))
    except OSError:
        return None, None
    if (str(fm.get("task_id") or "").strip() != tid
            or str(fm.get("role") or "").strip() != expected_role(task, stage)
            or str(fm.get("stage") or "").strip() != stage):
        return None, None
    target = SESSIONS / expected_role(task, stage) / f"DONE_{tid}.md"
    if target.exists():
        return None, None
    restored = _move_keep(arch, target.parent)
    return (restored if restored == target else None), rec


def collect(task: dict) -> tuple[str, dict]:
    """收取一张 DONE：none | rejected | accepted。绝不写 DONE 内容。"""
    stage = task["state"]
    done, mis_dir, drifts = locate(task, stage)
    if done is None:
        # D2（C-3）：报告/交付件已在流转区、但 sessions 下无 DONE → 记一条
        # no_receipt_but_artifact 事实行（只留痕，不推进）。重投守卫见 wakeup D3。
        art = find_artifact(task["task_id"], flow_override=task.get("flow_override"))
        if art is not None:
            pe = (task.get("pending_at") or {}).get(stage)
            if not _already_logged_no_receipt(task["task_id"], stage, pe):
                _log_no_receipt(task["task_id"], stage, art, pe)
        return "none", {}
    pending_epoch = (task.get("pending_at") or {}).get(stage)
    ok, reasons, meta = validate(task, done, stage, pending_epoch)
    meta.setdefault("warnings", []).extend(drifts)
    # M3/C-11（DS-DEV-359 方案②）：stage_mismatch 且 fm.stage 为本卡曾处阶段（判据见
    # stage_carryover）→ 沿用收取并记 `stage_carryover` 告警；其余拒收原因不受影响。
    if not ok:
        co_ok, co_note = stage_carryover(task, done, (meta.get("fm") or {}).get("stage"),
                                         stage)
        if co_ok:
            reasons = [r for r in reasons if not r.startswith("stage_mismatch:")]
            ok = all(r.startswith("naming_drift:") for r in reasons)
            if ok:
                meta["warnings"].append(co_note)
    if not ok:
        dst = _move_keep(done, TASKS / "rejected")
        rec = {"at": now_iso(), "task": task["task_id"], "stage": stage,
               "verdict": "receipt_rejected", "reasons": reasons,
               "archived": str(dst.relative_to(V1_ROOT)), "meta": meta}
        v1_write(f"state/rejected_{task['task_id']}.json",
                 json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
        return "rejected", rec

    # D5（C-6）落盘闸门：DONE 在 ≠ 交付在。交付件必须存在且 >200B，
    # 否则结构化退回（`rejected_no_artifact`）——只判「有没有」，不判 PASS/FAIL。
    art = find_role_artifact(task["task_id"], sm.role_segment(task["task_id"]),
                             min_size=200, flow_override=task.get("flow_override"))
    if art is None:
        dst = _move_keep(done, TASKS / "rejected")
        rec = {"at": now_iso(), "task": task["task_id"], "stage": stage,
               "verdict": "rejected_no_artifact",
               "reasons": ["交付件缺失或 ≤200B（落盘闸门 C-6）：DONE 不能证明交付"],
               "archived": str(dst.relative_to(V1_ROOT)), "meta": meta}
        v1_write(f"state/rejected_{task['task_id']}.json",
                 json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
        return "rejected_no_artifact", rec

    dst = _move_keep(done, STATE / "receipts")
    rec = {"task": task["task_id"], "stage": stage, "role": expected_role(task, stage),
           "at": now_iso(), "receipt_archived": str(dst.relative_to(V1_ROOT)),
           "fm": meta["fm"]}
    # DS-DEV-054 遗留3：done_inbox 键改 (单号,阶段) 二元组——同单 dev/test 两阶段
    # 回执可并存不覆盖（并发冲突修复）；兼容清历史单键（orchestrator.advance 双侧 glob 消费）
    key = f"{task['task_id']}__{stage}"
    v1_write(f"state/done_inbox/{key}.json",
             json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
    # DS-DEV-337 T3：不合规命名**接收**，同时经 orchestrator.alarm 写 naming_drift 告警
    warns = meta.get("warnings") or []
    if warns:
        rec["naming_drift"] = list(warns)
        try:
            import orchestrator as orch  # 复用既有告警通道（§五：不直写 alarm.jsonl）
            orch.alarm(task["task_id"], list(warns))
        except Exception:  # noqa: BLE001  告警旁路不得影响收取主路径
            pass
    return "accepted", rec
