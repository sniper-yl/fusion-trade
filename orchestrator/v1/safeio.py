#!/usr/bin/env python3
"""orchestrator/v1 · safeio.py —— 写路径守卫（制度前提 §一.2 的机械执行）

制度前提（立项单 §一）：台账 + 索引为唯一权威，骨架为执行器、不持状态权。
本模块把该前提固化为唯一写入口：骨架运行期**一切写操作必须经过 guard_write**，
  1. 黑名单：任务闭环索引 / 台账 / 任务变更流水——骨架任何动作不得写（写权归 PM/守门人）；
  2. 白名单：只允许写 orchestrator/v1/ 目录内部（tasks/ state/ evidence/）；
  3. 违反 → SafeWriteError + state/violations.jsonl 留痕（拒而不静默）。

读操作不受限（三读一核需要读权威文件），但 v1 读一律以只读方式打开。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

V1_ROOT = Path(__file__).resolve().parent
REPO_ROOT = V1_ROOT.parent.parent

# 绝对路径黑名单（权威三件；与 AGENTS.md/05-公共条款 §三 分权一致）
# 注：00-任务闭环索引.md 与 01-任务变更流水.md 受 DS-DEV-312 扩大白名单约束
#     仅在 advance/write-back 场景下允许更新 status_word 与 flow_water（见 guard_write 内部判断）
FORBIDDEN_PATHS: tuple[Path, ...] = (
    REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md",
    REPO_ROOT / "虚拟团队" / "05-台账.md",
    REPO_ROOT / "虚拟团队" / "流转" / "01-任务变更流水.md",
)


class SafeWriteError(RuntimeError):
    pass


def _violations_log() -> Path:
    p = V1_ROOT / "state" / "violations.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _controlled_words():
    try:
        import state_map as _sm
        return list(_sm.CONTROLLED_WORDS)
    except Exception:
        try:
            from . import state_map as _sm
            return list(_sm.CONTROLLED_WORDS)
        except Exception:
            return ["暂缓", "已派发", "执行中", "待复核", "复核通过", "结案"]


def _validate_whitelist(name, current, new_text, controlled):
    """返回 (ok, reason)。"""
    if name == "00-任务闭环索引.md":
        # 索引：除某一行状态格外其余字节逐字不变
        old_lines = current.splitlines(keepends=True)
        new_lines = new_text.splitlines(keepends=True)
        # 处理尾部换行差异：要求行数一致且除一行外完全相等
        if len(old_lines) != len(new_lines):
            return False, "索引行数变化（DS-DEV-328）"
        diff_indices = [i for i in range(len(old_lines)) if old_lines[i] != new_lines[i]]
        if len(diff_indices) == 0:
            return True, ""  # no-op
        if len(diff_indices) != 1:
            return False, "索引多行变化（仅允许一行状态格变化，DS-DEV-328）"
        i = diff_indices[0]
        old_line = old_lines[i]
        new_line = new_lines[i]
        # 找公共前缀/后缀，中间必须是受控词替换
        # 计算最长公共前缀
        minlen = min(len(old_line), len(new_line))
        prefix = 0
        while prefix < minlen and old_line[prefix] == new_line[prefix]:
            prefix += 1
        suffix = 0
        while suffix < (minlen - prefix) and old_line[-(suffix + 1)] == new_line[-(suffix + 1)]:
            suffix += 1
        old_mid = old_line[prefix:len(old_line) - suffix if suffix else len(old_line)]
        new_mid = new_line[prefix:len(new_line) - suffix if suffix else len(new_line)]
        # strip suffix handling when suffix==0
        if suffix == 0:
            old_mid = old_line[prefix:]
            new_mid = new_line[prefix:]
        if old_mid not in controlled or new_mid not in controlled:
            # maybe with bold markers? try stripping **
            o = old_mid.strip("*").strip()
            n = new_mid.strip("*").strip()
            if not (o in controlled and n in controlled):
                return False, f"索引状态值非法或非状态格变化（{old_mid!r}->{new_mid!r}，DS-DEV-328）"
        return True, ""
    else:
        # 流水：新内容 = 当前内容 + 恰好一行五列尾部追加
        if not new_text.startswith(current):
            return False, "流水既有内容被修改（DS-DEV-328）"
        appended = new_text[len(current):]
        if appended == "":
            return True, ""  # no-op (幂等)
        # 允许一个尾部换行
        # 归一化：若 current 不以换行结尾，appended 应以换行开始？按实际文件 current 末尾含换行。
        # 统计：appended 必须是单行（最多一个尾部 \n）
        body = appended
        if body.endswith("\n"):
            body = body[:-1]
        if "\n" in body:
            return False, "流水追加超过一行（DS-DEV-328）"
        if body.strip() == "":
            return False, "流水追加空行（DS-DEV-328）"
        # 五列：按 | 分割
        # 支持 markdown 表行 | a | b | c | d | e |
        cells = [c for c in body.split("|")]
        # 移除首尾空串（行首/行尾 |）
        if cells and cells[0].strip() == "":
            cells = cells[1:]
        if cells and cells[-1].strip() == "":
            cells = cells[:-1]
        if len(cells) != 5:
            return False, f"流水追加列数非 5（ got {len(cells)}，DS-DEV-328）"
        return True, ""


def guard_write(target, *, op="write", content=None, **kwargs):
    """校验写目标合法性；违规即拒并留痕，返回可写路径（不创建文件）。

    DS-DEV-328：白名单权威文件（索引/流水）内容校验加固。
    """
    if content is None:
        for _k in ("new_content", "contents", "data", "text", "body",
                   "payload", "new", "new_text", "value"):
            if _k in kwargs and kwargs[_k] is not None:
                content = kwargs[_k]
                break

    rp = Path(target).resolve()
    reason = None

    if rp.name.startswith("DONE_"):
        reason = "DONE_* 回执骨架禁写（落盘权属执行方会话，DS-DEV-052 §一.1；只校验不代写）"

    whitelist_name = None
    if reason is None and rp.suffix == ".md" and rp.name in (
            "00-任务闭环索引.md", "01-任务变更流水.md"):
        whitelist_name = rp.name

    if reason is None and whitelist_name is not None:
        try:
            controlled = _controlled_words()
        except Exception:
            controlled = ["暂缓", "已派发", "执行中", "待复核", "复核通过", "结案"]
        if content is None:
            reason = "白名单目标未提供内容参数（fail closed，DS-DEV-328）"
        else:
            if not rp.exists() or not rp.is_file():
                reason = "白名单目标文件不存在或不可读（拒绝新建空文件，DS-DEV-328）"
            else:
                try:
                    current = rp.read_text(encoding="utf-8")
                except Exception:
                    current = None
                if current is None:
                    reason = "白名单目标文件读取失败（DS-DEV-328）"
                else:
                    new_text = content if isinstance(content, str) else str(content)
                    ok, why = _validate_whitelist(whitelist_name, current, new_text, controlled)
                    if not ok:
                        reason = why

    if reason is None and whitelist_name is None:
        for f in FORBIDDEN_PATHS:
            if rp == Path(f).resolve():
                reason = f"权威文件禁写（骨架不持状态权，立项单 §一.2）：{Path(f).name}"
                break

    if reason is None and whitelist_name is None:
        try:
            rp.relative_to(V1_ROOT)
        except ValueError:
            reason = f"越界写目标（只允许 orchestrator/v1/ 内部）：{rp}"

    if reason:
        rec = {
            "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "who": "orchestrator/v1", "op": op, "target": str(rp), "guard": reason,
        }
        try:
            with _violations_log().open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
        raise SafeWriteError(f"⛔ {reason}")
    return rp


def guard_move(src: Path | str, dst_dir: Path | str) -> tuple[Path, Path]:
    """重命名/移动守卫：只约束**两端均在 v1 内**——移动不写内容，DONE_* 归档移动属合法
    （收取/拒收 = 原样搬移执行方文件，字节不变；内容写入仍由 guard_write 把关）。"""
    s, d = Path(src).resolve(), Path(dst_dir).resolve()
    for p, what in ((s, "源"), (d, "目标目录")):
        if V1_ROOT not in p.parents and p != V1_ROOT:
            rec = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "who": "orchestrator/v1", "op": "move", "target": str(p),
                   "guard": f"越界移动{what}（只允许 orchestrator/v1/ 内部）：{p}"}
            with _violations_log().open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            raise SafeWriteError(f"⛔ 越界移动{what}：{p}")
    return s, d


def v1_write(rel: str, content: str, *, append: bool = False) -> Path:
    """v1 内部唯一写入口（rel 为相对 orchestrator/v1/ 的路径）。"""
    p = guard_write(V1_ROOT / rel, op="append" if append else "write")
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a" if append else "w", encoding="utf-8") as fh:
        fh.write(content)
    return p
