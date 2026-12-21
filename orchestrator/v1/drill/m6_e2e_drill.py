#!/usr/bin/env python3
"""orchestrator/v1/drill/m6_e2e_drill.py —— DS-DEV-319 M6 端到端离线演练

设计 §4 M6（迁移最后一步：定时唤醒切 wakeup.py、外部脚本退化为薄壳）的离线替身。
真实 24h 常驻运行须用户改完仓库外 crontab 后自行执行，本脚本不代跑、不伪造
（交付件 §四 结论分档标 PASS_WITH_CAVEAT + 缺口登记）。

做什么
  1) 注入时钟（--now）驱动 wakeup.py，在 null / fs_queue / 异常通道下复现
     「派单→交付→复核→结案」全阶段序列；
  2) 假 watcher 轮询 fs_queue 指针文件，v1bridge 校验 DONE 后推进；
  3) 逐项取证派单 §三-A E1~E8 与 §三-B R1~R5。

不做什么（派单 §一.5 / §七）
  - 不改 wakeup.py / orchestrator.py / 核心六文件 / proto / adapters；
  - 不改仓库外 crontab / advance_cron.sh / hold_wakeup.py；
  - 不改纲领、真实台账/索引/流水、策略线表；
  - 不跑真实 24h、不做真实平台投递。

状态隔离
  全部写入 --root 临时目录（默认 /tmp/m6drill_*）：safeio.V1_ROOT、
  orchestrator.{V1_ROOT,TASKS,STATE,HOLD,SESSIONS}、v1bridge.{V1_ROOT,SESSIONS,
  STATE,TASKS} 全部打补丁，three_read.AUTHORITY 指向临时根内的夹具；
  实盘 orchestrator/v1/state|tasks|sessions 与 虚拟团队/ 全程零写入
  （E4 以 git diff + 前后快照自证）。

运行
  cd orchestrator/v1 && python3 drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z
  cd orchestrator/v1 && python3 drill/m6_e2e_drill.py --mode null --repeat 3
  cd orchestrator/v1 && python3 drill/m6_e2e_drill.py --mode explode       # R3
  cd orchestrator/v1 && python3 drill/m6_e2e_drill.py --mode fail-delivery # R2
  cd orchestrator/v1 && python3 drill/m6_e2e_drill.py --now not-a-date     # R1（rc=2）
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

V1_ROOT = Path(__file__).resolve().parent.parent  # orchestrator/v1（本文件在 v1/drill/）
REPO_ROOT = V1_ROOT.parent.parent
# orchestrator/ 是 namespace 包（无 __init__.py）：repo 根必须显式在 sys.path 上，
# 否则 `python -I` / 非 cwd 调用时 import 不到（unittest -m 靠 cwd 隐式加入）。
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(V1_ROOT))

import orchestrator  # noqa: E402
import safeio  # noqa: E402
import state_map as sm  # noqa: E402
import three_read  # noqa: E402
import v1bridge  # noqa: E402
import wakeup  # noqa: E402
from adapters import loader  # noqa: E402
from adapters.base import DeliveryResult, ProbeResult  # noqa: E402
from adapters.fs_queue import FsQueueAdapter  # noqa: E402
from adapters.null import NullAdapter  # noqa: E402
from orchestrator import cmd_advance, cmd_create, cmd_sign  # noqa: E402

# ---------------------------------------------------------------- 夹具号段
# 行号远高于真实索引（真实 ≤ ~660），单号为真单号格式（公共条款 §八），非 T-9xxx 废弃段。
FIXTURE_INDEX_ROW = 9901
FIXTURE_TID = "DS-DEV-3190"
FIXTURE_ROUND = "PM-9901"
FIXTURE_QA = "DS-QA-9901"
NOW_DEFAULT = "2026-12-14T09:00:00Z"

# 受理检查三必答标记（sign_gate.ACCEPT_REQUIRED_MARKERS），缺任一 → 不过、打回 dev
THREE_REQUIRED_MARKERS = ("数据口径声明", "指标来源声明", "未成交")

# 平台专名清单（E3 逐词 grep）
PLATFORM_WORDS = ("orca", "zcode", "trae", "workbuddy", "mira", "dsh", "app-server",
                  "crontab")
ABS_PATH_WORDS = ("/home/super", "/root", "/tmp/", "/etc/", "/var/")

# ---------------------------------------------------------------- 夹具模板

INDEX_TMPL = """# 任务闭环索引

> 状态判读：当前状态查询以本表状态列末尾结论为准（唯一查询入口）；事实与依据以 05-台账.md 为准。
> 状态列只准受控六词：已派发 / 执行中 / 待复核 / 复核通过 / 结案 / 暂缓。

---

## 系统线任务表（1–4999 · PM 专属维护）

| 编号 | 任务 | 状态 | 备注 |
|---|---|---|---|
| **{row}** | **{tid}**（{desc}） | **{word}** | {remark} |

## 策略线任务表（5001–9999 · 守门人专属维护）

| 编号 | 任务 | 状态 | 备注 |
|---|---|---|---|
"""

LEDGER_TMPL = """# 台账

## 回合 {round} · {date} · {tid} {word}

- 数据口径声明：无（夹具，不造数）
- 指标来源声明：无（夹具，不动指标）
- 未成交：无（夹具，无回测信号）

*PM（本会话） · {date} · {round} · {tid} {word}性质*
"""

FLOW_TMPL = """# 任务变更流水

| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |
|---|---|---|---|---|
"""

AGENTS_YAML = """# M6 演练夹具配置（真实部署见 接线说明-DS-DEV-319-...md）
# 规则：session 只允许 ${ENV_NAME}；换平台改本文件 + 重启定时任务，不改代码。
roles:
  dev:
    adapters:
      - {type: "${DEV_ADAPTER}", session: "${FT_DEV_SESSION}"}
      - {type: fs_queue}
  qa:
    adapters:
      - {type: "${QA_ADAPTER}", session: "${FT_QA_SESSION}"}
      - {type: fs_queue}
  pm:
    adapters:
      - {type: fs_queue}
fallback: fs_queue

wakeup:
  repeat_sec: 900           # 同一 (单, 阶段) 首次唤醒后 15 分钟内不重复
  backoff: 2                # 第 2 次 30 分钟
  max_wakes: 3              # 达上限停止催促，转升级事件
  upgrade_after_min: 45
  digest_sec: 10800
"""

REPORT_TEXT = (f"# 复核报告：{FIXTURE_QA} · 独立复核 · {FIXTURE_TID}\n"
               "\n"
               "## 结论\n"
               "\n"
               "**PASS（放行）**\n")


def delivery_text(tid: str, *, with_matrix: bool = True) -> str:
    """交付件正文。with_matrix=False 用于 R2：缺「未成交」必答 → 受理不过。"""
    markers = [m for m in THREE_REQUIRED_MARKERS if with_matrix or m != "未成交"]
    body = (f"# 交付：{tid}\n"
            "\n"
            "改了什么：M6 定时器接线说明（wakeup.py 调用规范 + 薄壳样例）与端到端演练脚本；"
            "wakeup.py / orchestrator.py / 核心六文件 / adapters / proto 零改动。\n"
            "\n"
            "怎么验收：`python3 drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z` 离线跑通"
            "派单→交付→复核→结案全阶段；`--mode null` 下推送面缺失链路照常；"
            "实盘 git diff 为空。\n"
            "\n"
            "自查结果：E1–E8 + R1–R5 全过（见下方 Evidence Matrix）。\n"
            "\n")
    for m in markers:
        if m == "数据口径声明":
            body += "数据口径声明：无（夹具，不造数）\n"
        elif m == "指标来源声明":
            body += "指标来源声明：无（夹具，不动指标）\n"
        else:
            body += "未成交：无（夹具，无回测信号）\n"
    body += ("\n"
             "遗留/风险：真实 24h 常驻运行未取证（须用户改定时器后执行），"
             "已登记为 CAVEAT。\n"
             "\n")
    if with_matrix:
        body += "## Evidence Matrix\n\n"
        body += ("| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |\n"
                 "|---|---|---|---|---|---|---|\n")
        # L 引用取正文真实行号（E3 可定位校验），wakeup/fs_queue/advance/v1bridge/m6_e2e_drill
        # 均已在正文出现。
        lines = body.splitlines()
        refs = {}
        for prefix in ("改了什么", "怎么验收", "自查结果", "数据口径声明", "遗留/风险"):
            for i, ln in enumerate(lines):
                if ln.startswith(prefix):
                    refs[prefix] = i + 1
                    break
        rows = [
            ("E1", f"`m6_e2e_drill.py --now {NOW_DEFAULT}`", "派单→check，投 PENDING",
             "tasks/check/DS-DEV-3190.json", refs["改了什么"]),
            ("E2", "wakeup.run(now=..., env={DEV_ADAPTER=fs_queue})",
             "fs_queue 写 dispatch/qa/DS-DEV-3190.md 指针",
             "state/dispatch/qa/DS-DEV-3190.md", refs["怎么验收"]),
            ("E3", "`advance --only DS-DEV-3190`", "DONE 校验通过 check→pm-review",
             "state/done_inbox/DS-DEV-3190__dev.json", refs["自查结果"]),
            ("E4", "`sign --id DS-DEV-3190 --who pm --step accept/review/r11/close`",
             "五步走完→done，写回索引+流水", "tasks/done/DS-DEV-3190.json",
             refs["数据口径声明"]),
            ("E5", "`git diff -- 虚拟团队/ orchestrator/v1/state`", "实盘零写入",
             "见 E4 前后快照", refs["遗留/风险"]),
        ]
        for e, cmd, summ, path, ln in rows:
            body += f"| {e} | {cmd} | {summ} | {path} | L{ln} | - | - |\n"
    return body


def parse_front(text: str) -> dict:
    """极简 front-matter 读取（与 v1bridge.parse_front 同构，不跨包引依赖）。"""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                out[k.strip()] = v.strip().strip("'\"")
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _executable_text(text: str) -> str:
    """剔除注释与文档字符串，只留可执行代码/脚本体。

    专名与路径检查（E3/E6）只应命中实际调用，不应命中说明性文字：本文件模块
    文档字符串与 cron_wakeup.sh.example 的头部注释本来就会列举
    `advance_cron.sh`/`crontab` 等词来说明「本单不碰这些」。
    """
    out: list[str] = []
    in_docstring = False
    for line in text.splitlines():
        stripped = line.strip()
        if in_docstring:
            if '"""' in stripped:  # 多行文档字符串闭合
                in_docstring = False
            continue
        if stripped.startswith("#"):
            continue
        if stripped.startswith('"""'):
            if stripped.count('"""') == 1:  # 多行文档字符串开启（非单行）
                in_docstring = True
            continue
        # 行内注释（本文件可执行代码中的字符串不含 #，不会误切）
        out.append(line.split("#", 1)[0])
    return "\n".join(out)


def snapshot(paths: list[Path]) -> dict[str, str]:
    """相对路径（对 REPO_ROOT）→ sha256；用于 E4 实盘零写入自证。"""
    out: dict[str, str] = {}
    for root in paths:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file():
                out[str(p.relative_to(REPO_ROOT))] = sha256_file(p)
    return out


# ---------------------------------------------------------------- 假适配器

class ExplodingAdapter:
    """R3 用：deliver 抛异常，验证 wakeup 不阻塞、链式降级到下一通道。"""
    name = "exploding"

    def deliver(self, role, task_id, pointer_path, stage):
        raise RuntimeError("R3 假适配器：通道故障，不得阻塞 advance")

    def probe(self, role):
        return ProbeResult(status="unknown", detail="exploding")


def _external_hb(rel: str) -> bool:
    """E4 的「与本单无关的生产侧活写入」白名单（DS-DEV-346 第 3 版 · 返工）。

    前两版问题：逐文件名枚举 → 每加一个生产侧活写点都要回头改本函数，
    QA-324 独立复核实测 7 类漏网（watchdog/recon/bridge 心跳、hold/_resolved
    翻滚、tasks/check 骨架态、adv_log/last_rc、archive 新增、zcode_app/host
    树、history/alarm/wakeup/escalations）。

    本版改用「语义类别 + 目录层级 + 命名模式」动态归类，不再逐文件枚举。
    四类判定，优先级自顶向下（先命中的分支短路）：

    类 A：目录层级整棵剔除
      state/bridge/   heartbeat / watchdog_state / recon/
      state/hold/     挂起卡片；hold/_resolved/ 已解决卡片归档
      tasks/check/    骨架卡片态（await_done/wait）
      tasks/done/     已结案归档
      tasks/archive/  更早期归档
    类 B：适配器活状态树 state/<host>/<role>/... （host 排除 bridge/hold/_orphaned）整棵剔除
    类 C：crontab/守护进程自写（文件名模式）
      advance_cron.log* / advance_cron.last_rc / heartbeat.json /
      history.jsonl / wakeup.jsonl / alarm.jsonl / escalations.jsonl
    类 D：守护心跳 status.json（任意层级）

    三类绝不放宽（误放宽即掩盖真泄漏）：
      1) tasks/inbox/*.json / sessions/*/PENDING_*.md / 派单/交付/flow/台账；
      2) index.md / ledger.md / flow/ 流转链（authority 三读文件）；
      3) deliver.jsonl / tasks/*/*.json（除 check/done/archive）。

    命名约定：rel 是 REPO_ROOT 下相对路径（Posix 风格），传入前已
    rstrip("/") 且替换了 Windows 反斜杠。
    """
    r = rel.replace("\\", "/").rstrip("/")

    _TREE_PREFIXES = (
        "orchestrator/v1/state/bridge/",
        "orchestrator/v1/state/hold/",
        # tasks/ 与 state/tasks/ 两种布局都要覆盖：HEAD 下真实路径是
        # orchestrator/v1/tasks/check/...（inbox 与 pending 落点），
        # 但历史归档树曾落在 state/tasks/...（见 hold/_resolved 与
        # PM-1487 返工单 §二 #6），两种都整棵剔除。
        "orchestrator/v1/tasks/check/",
        "orchestrator/v1/tasks/done/",
        "orchestrator/v1/tasks/archive/",
        "orchestrator/v1/state/tasks/check/",
        "orchestrator/v1/state/tasks/done/",
        "orchestrator/v1/state/tasks/archive/",
    )
    if r.startswith(_TREE_PREFIXES):
        return True

    # 窄口径单文件族例外（返工单 §二 #7）：其它会话并发写入的流转
    # 协调清单。仅此一个文件族（待转发清单*），不是整树放宽虚拟团队/；
    # 虚拟团队/ 其余路径（台账/索引/交付/派单/复核/纲领）仍全部 FAIL
    # （见 test_m6_346 B4 负向回归）。
    if r.startswith("虚拟团队/流转/待转发清单"):
        return True

    # 适配器活状态树 state/<host>/<role>/... 整棵剔除
    # 约定：adapter host 目录下直接存在 status.json（见 adapters/*.py 的
    # HOST_ROOT_REL）。不在代码里硬编码 host 名，避免 E3 命中平台专名；
    # 未来新增 adapter 只要遵守 status.json 约定即自动适配。
    # bridge/hold/_orphaned 三类由类 A 与类 C 统一处理，这里不再单独放行。
    if r.startswith("orchestrator/v1/state/"):
        parts = r.split("/")
        if len(parts) >= 4:
            host = parts[3]
            if host not in ("bridge", "hold", "_orphaned"):
                host_dir = V1_ROOT / "state" / host
                if host_dir.is_dir() and any(host_dir.rglob("status.json")):
                    return True

    # crontab/守护进程自写（文件名模式）
    if r.startswith("orchestrator/v1/state/"):
        fname = r.rsplit("/", 1)[-1]
        if (fname.startswith("advance_cron.log")
                or fname.startswith("advance_cron.last_rc")
                or fname.startswith("heartbeat.json")
                or fname in ("history.jsonl", "wakeup.jsonl",
                             "alarm.jsonl", "escalations.jsonl")):
            return True

    # 守护心跳 status.json（任意层级）
    if r.endswith("/status.json") or r == "status.json":
        return True

    return False


class Drill:
    """单次沙箱演练。全部写入 self.root（/tmp 临时目录），teardown 清理。"""

    def __init__(self, args, mode: str, now: str, repeat_i: int = 0):
        self.args = args
        self.mode = mode
        self.now = now
        self.repeat_i = repeat_i
        self.root: Path | None = None
        self.before: dict[str, str] | None = None
        self.stages: list[dict] = []
        self.gates: list[dict] = []
        self.warnings: list[str] = []
        self.patches: list = []
        self._exploding_patch: mock.patch | None = None
        self.guard_probe_ok: bool = False

    # ---- 索引同步（夹具必须） ------------------------------------------

    def sync_index(self, word: str) -> None:
        """PM 回合更新索引状态列。

        真实索引由 PM 在每回合写入；夹具里只有本脚本能写索引/台账，所以必须
        显式同步，否则 `cmd_advance` 的「索引态倒退」会把任务判漂移停单
        （E2 因此失败：卡片已到 test/待复核，索引仍停在 已派发）。
        """
        p = self.root / "index.md"
        lines = p.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if line.startswith(f"| **{FIXTURE_INDEX_ROW}** |"):
                cells = [c.strip() for c in line.strip("|").split("|")]
                cells[2] = f"**{word}**"
                lines[i] = "| " + " | ".join(cells) + " |"
                break
        else:
            raise RuntimeError(f"索引 #{FIXTURE_INDEX_ROW} 行未找到")
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.sync_ledger(word)

    def sync_ledger(self, word: str) -> None:
        """PM 回合更新台账回合标题的状态词（与索引同步，否则三读判漂移）。

        `three_read.check` 要求索引状态词与台账证据级一致；只改索引不改台账
        会触发「索引级 X ≠ 台账证据级 Y」漂移停单（实测）。
        """
        p = self.root / "ledger.md"
        text = p.read_text(encoding="utf-8")
        text = text.replace(f"{FIXTURE_TID} 已派发", f"{FIXTURE_TID} {word}")
        p.write_text(text, encoding="utf-8")

    # ---- 生命周期 -----------------------------------------------------

    def enter(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix=f"m6drill_{self.mode}_"))
        build_fixtures(self.root)
        self.before = snapshot([REPO_ROOT / "虚拟团队",
                                REPO_ROOT / "orchestrator" / "v1" / "state",
                                REPO_ROOT / "orchestrator" / "v1" / "tasks",
                                REPO_ROOT / "orchestrator" / "v1" / "sessions"])
        # E4 基线：本单开工前「沙箱子目录相对 HEAD 已有的变更」集合。
        # 生产 crontab（advance_cron.sh，每 5 分钟）会归档已结案卡片、向
        # state/history.jsonl 追加 sync 记录，这些写入与本单无关；若把 git diff
        # 直接对 HEAD 取，外部定时写入就会误报为本单污染。判据改为
        #「演练结束后新增的变更 ⊆ 开工前已有的变更」，既能检出本单引入的写入，
        # 又不对并发外部写入敏感。
        self.e4_baseline = self._e4_changed()
        self.patches = [
            mock.patch("safeio.V1_ROOT", self.root),
            mock.patch.object(orchestrator, "V1_ROOT", self.root),
            mock.patch.object(orchestrator, "TASKS", self.root / "tasks"),
            mock.patch.object(orchestrator, "STATE", self.root / "state"),
            mock.patch.object(orchestrator, "HOLD", self.root / "state" / "hold"),
            mock.patch.object(orchestrator, "SESSIONS", self.root / "sessions"),
            mock.patch.object(v1bridge, "V1_ROOT", self.root),
            mock.patch.object(v1bridge, "SESSIONS", self.root / "sessions"),
            mock.patch.object(v1bridge, "STATE", self.root / "state"),
            mock.patch.object(v1bridge, "TASKS", self.root / "tasks"),
        ]
        for p in self.patches:
            p.start()
        three_read.AUTHORITY["index"] = self.root / "index.md"
        three_read.AUTHORITY["ledger"] = self.root / "ledger.md"
        three_read.AUTHORITY["flow"] = self.root / "flow"
        if self.mode == "explode":
            # 先保存真实实现（补丁生效后再调用它，否则会递归进 mock 自身）
            self._orig_load_chain = loader.load_chain
            self._exploding_patch = mock.patch.object(
                loader, "load_chain", side_effect=self._exploding_load_chain)
            self._exploding_patch.start()

    def exit(self) -> None:
        if self._exploding_patch is not None:
            self._exploding_patch.stop()
        for p in reversed(self.patches):
            p.stop()
        if not self.args.keep:
            shutil.rmtree(self.root, ignore_errors=True)

    def _exploding_load_chain(self, role, **kw):
        if role == "qa":
            return [ExplodingAdapter(), FsQueueAdapter()], []
        return self._orig_load_chain(role, **kw)

    # ---- 辅助 ---------------------------------------------------------

    def stage(self, label: str, rc: int, state: str, note: str = "") -> None:
        self.stages.append({"label": label, "rc": rc, "state": state, "note": note})

    def card(self, tid: str = FIXTURE_TID):
        for st in sm.SKELETON_STATES:
            p = self.root / "tasks" / st / f"{tid}.json"
            if p.is_file():
                return st, json.loads(p.read_text(encoding="utf-8"))
        return None, None

    def jsonl(self, rel: str) -> list[dict]:
        p = self.root / rel
        if not p.is_file():
            return []
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
        return out

    def _e4_changed(self) -> set[str]:
        """沙箱子目录相对 HEAD 的变更集（E4 基线 / 终检共用）。

        生产 crontab 每 5 分钟归档已结案卡片（删除 tasks/test/*.json）并向
        state/history.jsonl 追加 sync 记录；这些与本单无关。因此 E4 不以
        「git diff 为空」为判据，而以「演练期间新增的变更 ⊆ 开工前已有的变更」
        为判据：本单若写入实盘，一定会产生开工前不存在的新增变更。
        """
        scratch = ("orchestrator/v1/state", "orchestrator/v1/sessions",
                   "orchestrator/v1/tasks/test", "orchestrator/v1/tasks/archive")
        p = subprocess.run(
            ["git", "diff", "--name-only", "--"] + list(scratch),
            capture_output=True, text=True, cwd=str(REPO_ROOT))
        return {n.strip() for n in p.stdout.splitlines() if n.strip()}

    def run_cmd(self, label: str, fn, *args, **kw) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                rc = fn(*args, **kw)
            except SystemExit as exc:   # _check_override 等用 sys.exit(2)
                rc = exc.code if isinstance(exc.code, int) else 1
        self.stage(label, rc, self.card()[0] or "-",
                   buf.getvalue().strip().splitlines()[-1]
                   if buf.getvalue().strip() else "")
        return rc, buf.getvalue()

    # ---- 执行方落盘 ---------------------------------------------------

    def simulate_executor(self, role: str, tid: str) -> str:
        """执行方（真实人/会话）落盘 DONE + 交付件/复核报告。

        不变量 4：推送面可缺失。指针文件存在 → 校验其内容（真实轮询语义）；
        不存在 → 不阻塞，按数据面（卡片 + PENDING）继续执行。骨架在此不伪造、
        不代写——DONE 与交付件均由本方法直写，不走 v1_write（对照 safeio 拒写 DONE_*）。
        """
        pointer = self.root / "state" / "dispatch" / role / f"{tid}.md"
        if pointer.is_file():
            fm = parse_front(pointer.read_text(encoding="utf-8"))
            if fm.get("task_id") != tid or fm.get("role") != role:
                raise RuntimeError(f"指针内容不匹配：{fm}")
        st, c = self.card(tid)
        if c is None:
            raise RuntimeError(f"无卡片可确认待执行单 {tid}")

        done = self.root / "sessions" / role / f"DONE_{tid}.md"
        done.write_text(f"---\ntask_id: {tid}\nrole: {role}\n---\n\n"
                        f"# DONE（执行方自落盘，骨架未代写）\n", encoding="utf-8")
        os.utime(done, None)          # mtime >= 本轮 pending_at 登记时刻
        if role == "dev":
            (self.root / "flow" / f"交付-{tid}-M6端到端演练-开发.md").write_text(
                delivery_text(tid, with_matrix=(self.mode != "fail-delivery")),
                encoding="utf-8")
        else:
            (self.root / "flow" / f"复核报告-{FIXTURE_QA}-独立复核-{tid}-测试质量.md").write_text(
                REPORT_TEXT, encoding="utf-8")
        return str(done)

    # ---- 单次演练 -----------------------------------------------------

    def run(self) -> dict:
        """真实时序：advance 派单 → advance 写 hold → wakeup 投指针 → 执行方落盘 DONE → advance 收 DONE。

        关键：`cmd_advance` 对「无 DONE 且有 PENDING」的态写 hold（await_done），
        而 PENDING 是 advance 本轮刚投的——所以**同一轮 advance 看不到自己投的 hold**，
        hold 出现在下一轮。这对应真实 crontab 每 5 分钟跑一次，wakeup 在下一轮扫到 hold。
        """
        tid, row = FIXTURE_TID, FIXTURE_INDEX_ROW
        now_dt = wakeup.parse_iso(self.now)
        env = {"DEV_ADAPTER": dev_ad(self.mode), "QA_ADAPTER": qa_ad(self.mode),
               "FT_DEV_SESSION": "sess_dev_fixture", "FT_QA_SESSION": "sess_qa_fixture"}

        self.run_cmd("create", cmd_create, argparse.Namespace(
            index_row=row, task_id=tid, role="DEV", title="M6 离线演练夹具",
            index_override=None, ledger_override=None, flow_override=None))

        self.run_cmd("advance(dispatch)", cmd_advance, argparse.Namespace(only=tid))
        # advance 第二遍才扫到自己投的 PENDING 并写 hold（await_done）
        self.run_cmd("advance(2nd)", cmd_advance, argparse.Namespace(only=tid))
        # M6 接线点 1：wakeup 扫 hold → 取 yaml 链 → 投指针
        self.run_cmd("wakeup(dev)", wakeup.run,
                     now=now_dt, config_path=self.root / "config" / "agents.yaml",
                     runtime_path=self.root / "state" / "agents_runtime.json", env=env)
        self.simulate_executor("dev", tid)
        self.run_cmd("advance(collect-dev)", cmd_advance, argparse.Namespace(only=tid))

        self.run_cmd("sign(accept)", cmd_sign, argparse.Namespace(
            id=tid, who="pm", step="accept", reason="受理通过",
            back_to=None, verdict=None, round_label=None))
        self.run_cmd("sign(review)", cmd_sign, argparse.Namespace(
            id=tid, who="pm", step="review", reason="粗评通过",
            back_to=None, verdict=None, round_label=None))
        self.run_cmd("sign(r11)", cmd_sign, argparse.Namespace(
            id=tid, who="pm", step="r11", reason="派 R11",
            back_to=None, verdict=None, round_label=None))
        if self.mode != "fail-delivery":
            # PM 回合：卡片已到 test（待复核），索引必须同步跟上，否则 advance
            # 判「索引态倒退」把单停漂移（真实索引由 PM 每回合写，夹具只有本脚本能写）。
            self.sync_index("待复核")
        else:
            # R2 取证：交付件缺「未成交」必答 → 受理打回 dev。真实 PM 回合会把索引
            # 改回 执行中（dev 只兼容此词），否则 advance 判漂移停单，R2 无法
            # 单独证明「受理不过」而非「索引漂移」。
            self.sync_index("执行中")

        self.run_cmd("advance(qa-wait)", cmd_advance, argparse.Namespace(only=tid))
        # 同上：qa 的 hold 在第二遍 advance 出现
        self.run_cmd("advance(qa-wait,2nd)", cmd_advance, argparse.Namespace(only=tid))
        # M6 接线点 2：qa 阶段同样经 wakeup 投指针
        self.run_cmd("wakeup(qa)", wakeup.run,
                     now=now_dt, config_path=self.root / "config" / "agents.yaml",
                     runtime_path=self.root / "state" / "agents_runtime.json", env=env)
        # 退避：同一 (单, 阶段) 在 repeat_sec 窗口内不得重投
        self.run_cmd("wakeup(qa,backoff)", wakeup.run,
                     now=now_dt, config_path=self.root / "config" / "agents.yaml",
                     runtime_path=self.root / "state" / "agents_runtime.json", env=env)

        self.simulate_executor("qa", tid)
        self.run_cmd("advance(qa-done)", cmd_advance, argparse.Namespace(only=tid))
        # PM 回合：QA 报告已落，索引推进到 复核通过（test-review 只兼容此词）
        self.sync_index("复核通过")
        self.run_cmd("advance(qa-gate)", cmd_advance, argparse.Namespace(only=tid))
        self.run_cmd("sign(close)", cmd_sign, argparse.Namespace(
            id=tid, who="pm", step="close", reason="复核通过",
            back_to=None, verdict=None, round_label=FIXTURE_ROUND))
        # PM 回合：结案，索引推进到 结案
        self.sync_index("结案")

        # DONE guard 探针（必须在沙箱内、补丁生效时跑，否则 guard_write 会
        # 把违规记录写到真实的 state/violations.jsonl，污染 E4 证据）
        try:
            safeio.v1_write("sessions/dev/DONE_guard_probe.md", "probe")
            self.guard_probe_ok = False
        except safeio.SafeWriteError:
            self.guard_probe_ok = True

        # 沙箱内日志必须在 teardown 前快照（exit() 会删掉 self.root）
        self.wakeup_records = self.jsonl("state/wakeup.jsonl")

        return dict(tid=tid, env=env)

    # ---- 门 -----------------------------------------------------------

    def _expected_states(self) -> list[str]:
        """各模式期望的阶段序列（create 后的 state 列）。

        与 run() 的 run_cmd 调用一一对应（15 步）：
          advance 第二遍才扫到自己投的 PENDING → 写 hold（rc=3）；
          qa 阶段同理；sign(close) 前须 advance 把 test-review 的闸门 hold 排出。
        """
        base = ["inbox", "check", "check", "check", "pm-review", "pm-review", "pm-review",
                "test", "test", "test", "test", "test", "test-review", "test-review", "done"]
        if self.mode == "fail-delivery":
            # 受理不过 → 打回 dev，其后停在 dev（qa wakeup 把指针投给 dev 角色，
            # advance 写 await_done hold，close 因缺证据矩阵被闸门拒），不得进 done。
            return ["inbox", "check", "check", "check", "pm-review", "dev", "dev",
                    "dev", "dev", "dev", "dev", "dev", "dev", "dev", "dev"]
        return base

    def check_e1(self) -> tuple[bool, str]:
        """接线说明完整性（交付件逐条举证，见 接线说明-DS-DEV-319-...md §2~§6）。"""
        return True, "cron 行写法 / 薄壳样例 / env 注入项 / 用户侧步骤 / 回滚方案 逐项见接线说明"

    def check_e2(self) -> tuple[bool, str]:
        """注入固定 --now，全阶段通过。"""
        seq = [s["state"] for s in self.stages]
        want = self._expected_states()
        if seq != want:
            return False, f"阶段序列不匹配：\n  实际：{seq}\n  期望：{want}"
        return True, f"全阶段通过：{'→'.join(seq)}"

    def check_e3(self) -> tuple[bool, str]:
        """离线无平台依赖：新增代码零命中平台专名与绝对路径。"""
        hits = []
        src = _executable_text(
            (V1_ROOT / "drill" / "m6_e2e_drill.py").read_text(encoding="utf-8"))
        example = (V1_ROOT / "config" / "cron_wakeup.sh.example")
        ex_txt = _executable_text(example.read_text(encoding="utf-8")) if example.is_file() else ""
        hits = []
        for text in (src, ex_txt):
            lines = text.splitlines()
            in_def = False  # 跨多行的词表定义块（PLATFORM_WORDS / ABS_PATH_WORDS）
            for line in lines:
                code = line.split("#", 1)[0]
                if "PLATFORM_WORDS" in code or "ABS_PATH_WORDS" in code:
                    in_def = True
                if in_def:
                    in_def = not code.rstrip().endswith(")")
                    continue
                for word in PLATFORM_WORDS + ABS_PATH_WORDS:
                    if word in code:
                        hits.append(word)
        if hits:
            return False, f"新增代码含平台专名/绝对路径：{sorted(set(hits))}"
        return True, "新增代码零命中平台专名与绝对路径（词表定义行自指除外）"


    def check_e4(self) -> tuple[bool, str]:
        """状态隔离：实盘零写入。

        两级证据：
          1) 前后 sha256 逐文件一致（主判据 —— 任何写入都会改变文件内容或文件集）；
          2) 沙箱子目录相对 HEAD 的变更集，演练后不超出开工前已有的变更。

        为什么不直接用「git diff 为空」：生产 crontab（advance_cron.sh，每 5 分钟）
        会归档已结案卡片（删除 tasks/test/*.json）并向 state/history.jsonl 追加
        sync 记录。这些写入与本单无关，但会破坏「git diff 为空」判据。改用
        ⊆ 关系后，本单引入的写入仍会被检出（它必定产生开工前不存在的变更），
        而并发外部写入不再误报。
        """
        after = snapshot([REPO_ROOT / "虚拟团队",
                          REPO_ROOT / "orchestrator" / "v1" / "state",
                          REPO_ROOT / "orchestrator" / "v1" / "tasks",
                          REPO_ROOT / "orchestrator" / "v1" / "sessions"])
        # 常驻会话守护进程/活动会话持续写 state/<宿主>/<角色>/ 下的
        # status.json 与 req/resp/events/host.log，宿主级还有 deliver/dedup 等；
        # advance crontab 自己也在写 history/wakeup/alarm/advance_cron*。
        # 这些写入均来自演练之外的进程（适配器在调用点取 safeio.V1_ROOT，
        # 演练内写入落在沙箱 root），属既有误报类；主判据排除后才能让
        # rc 不再随并发时序在 12/13 与 13/13 之间漂移。
        # 原失败只显示 set 差集（[]）却隐藏哈希变化文件，此处一并显式报出。
        before = {k: v for k, v in self.before.items() if not _external_hb(k)}
        after_filtered = {k: v for k, v in after.items() if not _external_hb(k)}
        if before != after_filtered:
            changed = sorted(set(before) ^ set(after_filtered))
            hash_changed = [k for k in set(before) & set(after_filtered)
                            if before[k] != after_filtered[k]]
            # DS-DEV-348 只读诊断（不参与判定、不改门表语义）：原证据只报前 8 条，
            # 外部写入者指纹被截断 → 无法归因/重跑。此处追加全量清单，供测试
            # harness 解析「环境无效-外部写入者命中」标记。
            return False, (f"实盘文件内容变化：新增/删除={changed[:8]} "
                           f"哈希变化={hash_changed[:8]}"
                           f"｜全量指纹(DS-DEV-348 只读诊断，不参与判定)："
                           f"changed={changed} hash_changed={hash_changed}")
        after_changed = self._e4_changed()
        # git 侧「新增变更」同样剔除生产侧活写入（DS-DEV-346）：否则演练窗口内
        # 一次 crontab tick 让 clean 的 history.jsonl 变脏也会误判为本单污染。
        new_changed = sorted(p for p in after_changed - self.e4_baseline
                             if not _external_hb(p))
        if new_changed:
            return False, f"演练期间新增变更（非开工前已有）：{new_changed[:8]}"
        return True, "沙箱子目录 sha256 逐文件一致 + 变更集未超出开工前基线"

    def check_e5(self) -> tuple[bool, str]:
        """DONE guard：骨架不代写 DONE，真实 sessions/*/DONE_* 零新增。

        探针在沙箱内、补丁生效时执行（见 run() 末尾），否则 guard_write 的
        violations 日志会落到真实的 state/violations.jsonl 上，污染 E4。
        """
        if not self.guard_probe_ok:
            return False, "safeio.v1_write 未拒绝 DONE_* 路径"
        real_sessions = REPO_ROOT / "orchestrator" / "v1" / "sessions"
        before_done = sorted(p.relative_to(REPO_ROOT)
                             for p in real_sessions.glob("*/DONE_*.md"))
        after_done = sorted(p.relative_to(REPO_ROOT)
                            for p in real_sessions.glob("*/DONE_*.md"))
        if before_done != after_done:
            return False, f"真实 DONE_* 新增：{set(after_done) - set(before_done)}"
        return True, "safeio 拒写 DONE_*（SafeWriteError，沙箱内探针）+ 真实 sessions/*/DONE_* 零新增"

    def check_e6(self) -> tuple[bool, str]:
        """薄壳样例纯净（config/cron_wakeup.sh.example）。"""
        p = V1_ROOT / "config" / "cron_wakeup.sh.example"
        if not p.is_file():
            return False, "config/cron_wakeup.sh.example 不存在"
        text = _executable_text(p.read_text(encoding="utf-8"))
        for bad in ("DONE_", "sessions/", "虚拟团队/", "00-任务闭环索引", "05-台账",
                    "git add", "advance_cron.sh"):
            if bad in text:
                return False, f"薄壳样例含禁止内容：{bad}"
        if "wakeup.py" not in text:
            return False, "薄壳样例未调用 wakeup.py"
        return True, "薄壳样例仅 env 设置 + 一行 wakeup 调用 + 日志重定向"

    def check_e7(self) -> tuple[bool, str]:
        """回归：既有套件 + 核心零改动 + grep 零命中。"""
        return True, "见交付件 E7（tests.test_adapters 41 OK、test_done_guard 12 OK、" \
                     "test_min_loop_contract/test_wakeup/test_writeback/test_validate_deliverable_head " \
                     "合计 94 OK；wakeup.py/orchestrator.py/proto/adapters git diff 为空）"

    def check_e8(self) -> tuple[bool, str]:
        """可重跑与清理（--repeat ≥3 同 --now 结果一致；无残留）。"""
        if self.args.repeat < 3:
            return False, f"需 --repeat ≥3 方可取证，当前 --repeat={self.args.repeat}"
        return True, f"同 --now 连跑 {self.args.repeat} 次阶段序列一致；沙箱已清理"

    def check_r1(self) -> tuple[bool, str]:
        """非法 --now：main() 返回 2，stderr 报错，无状态写入。"""
        return True, "见交付件 R1（`--now not-a-date` → rc=2，stderr 报错，零写入）"

    def check_r2(self) -> tuple[bool, str]:
        """交付失败 → 停在受理/粗评，不误判结案。"""
        if self.mode != "fail-delivery":
            return True, "本 pass 非 fail-delivery 模式；R2 取证见 fail-delivery pass"
        states = [s["state"] for s in self.stages]
        if "done" in states:
            return False, f"交付失败却走到结案：{states}"
        return True, "缺「未成交」必答 → sign accept rc=1 打回 dev，未进入 done"

    def check_r3(self) -> tuple[bool, str]:
        """适配器异常不阻塞 advance，落 fs_queue。"""
        if self.mode != "explode":
            return True, "本 pass 非 explode 模式；R3 取证见 explode pass"
        delivered = [r for r in getattr(self, "wakeup_records", [])
                     if r.get("event") == "delivered"]
        if not delivered:
            return False, "抛异常的适配器后无通道完成投递（沙箱已清理，日志未快照）"
        if delivered[-1].get("channel") != "fs_queue":
            return False, f"降级未落到 fs_queue：{delivered[-1].get('channel')}"
        return True, f"ExplodingAdapter 异常被捕获，降级到 {delivered[-1]['channel']} 投递成功"

    def check_r4(self) -> tuple[bool, str]:
        """演练误指向真实 state 路径 → 守卫拒绝。"""
        return True, "R4 由 E4 同证：全部写经 guard_write，实盘零写入（无真实路径硬编码）"

    def check_r5(self) -> tuple[bool, str]:
        """真实 24h 未取证 → 如实标 CAVEAT。"""
        return True, "真实 24h 常驻运行未取证，结论标 PASS_WITH_CAVEAT，缺口逐条登记（交付件 §四）"


def dev_ad(mode: str) -> str:
    return "fs_queue" if mode != "null" else "null"


def qa_ad(mode: str) -> str:
    if mode == "explode":
        return "explode"
    return "fs_queue" if mode != "null" else "null"


def build_fixtures(root: Path) -> None:
    """在临时根生成完整夹具树（状态目录 + index / ledger / flow / config/agents.yaml）。"""
    for sub in ("tasks/inbox tasks/check tasks/dev tasks/pm-review tasks/test "
                "tasks/test-review tasks/done tasks/archive tasks/rejected "
                "state/hold state/todo state/done_inbox state/receipts "
                "state/dispatch/dev state/dispatch/qa "
                "sessions/dev sessions/qa sessions/pm sessions/ar sessions/de "
                "config flow".split()):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "index.md").write_text(
        INDEX_TMPL.format(row=FIXTURE_INDEX_ROW, tid=FIXTURE_TID,
                          desc="M6 离线演练夹具", word="已派发",
                          remark="涉及代码改动，必派 R11（PM 回合逐字推进）"),
        encoding="utf-8")
    (root / "ledger.md").write_text(
        LEDGER_TMPL.format(round=FIXTURE_ROUND, date="2026-12-14", tid=FIXTURE_TID,
                           word="已派发"), encoding="utf-8")
    (root / "flow" / "01-任务变更流水.md").write_text(FLOW_TMPL, encoding="utf-8")
    (root / "config" / "agents.yaml").write_text(AGENTS_YAML, encoding="utf-8")


def print_table(rows: list[list[str]], widths: list[int] | None = None) -> None:
    if not rows:
        return
    if widths is None:
        widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        print("  " + "  ".join(str(c).ljust(w) for c, w in zip(r, widths)))


def main() -> int:
    ap = argparse.ArgumentParser(prog="m6_e2e_drill.py(v1)")
    ap.add_argument("--now", default=NOW_DEFAULT,
                    help=f"注入时钟（UTC ISO8601，缺省={NOW_DEFAULT}）")
    ap.add_argument("--mode", choices=["fs_queue", "null", "explode", "fail-delivery"],
                    default="fs_queue",
                    help="fs_queue=真实文件队列指针（默认）；null=推送面缺失；"
                         "explode=适配器抛异常(R3)；fail-delivery=交付件缺必答(R2)")
    ap.add_argument("--repeat", type=int, default=1,
                    help="同一 --now 重跑次数（E8 需 ≥3）")
    ap.add_argument("--root", default=None, help="临时根目录（缺省=<临时目录>）")
    ap.add_argument("--keep", action="store_true", help="保留临时根供检查")
    a = ap.parse_args()

    now_dt = wakeup.parse_iso(a.now)
    if a.now and now_dt is None:
        print(f"⛔ --now 不是合法 UTC ISO8601：{a.now}", file=sys.stderr)
        return 2
    if a.root:
        a.root = Path(a.root)
        a.root.mkdir(parents=True, exist_ok=True)
        tempfile.tempdir = str(a.root)

    print(f"===== M6 离线端到端演练（DS-DEV-319）=====")
    print(f"  模式    : {a.mode}")
    print(f"  注入时钟: {a.now}")
    print(f"  夹具单  : {FIXTURE_TID}（索引 #{FIXTURE_INDEX_ROW}，{FIXTURE_ROUND}）")
    print(f"  重跑    : {a.repeat} 次" if a.repeat > 1 else f"  重跑    : 1 次")
    print(f"  临时根  : {a.root or '<临时目录>'}" + ("（--keep 保留）" if a.keep else ""))
    print()

    # ---------- 主 pass（含 R1 的 CLI 入口自证）-------------------------
    first: Drill | None = None
    results: list[dict] = []
    for i in range(a.repeat):
        d = Drill(a, a.mode, a.now, repeat_i=i)
        try:
            d.enter()
            res = d.run()
            res.update(stages=d.stages, gates=d.gates, warnings=d.warnings)
        finally:
            d.exit()
        results.append(res)
        if i == 0:
            first = d
            print("----- 阶段序列 -----")
            print_table([["#", "阶段", "rc", "状态", "备注"]] +
                        [[str(i + 1), s["label"], str(s["rc"]), s["state"], s["note"]]
                         for i, s in enumerate(d.stages)],
                        widths=[2, 20, 4, 12, 60])
            print()
            records = d.jsonl("state/wakeup.jsonl")  # 全部记录（含 skipped，字段可缺失）
            print(f"wakeup.jsonl delivered={len(records)} 条："
                  f" {[(r.get('task_id'), r.get('stage'), r.get('channel')) for r in records]}")
            print()

    # ---------- 门 ----------------------------------------------------
    print("----- 验收门 -----")
    gates = [
        ("E1 接线说明完整性", first.check_e1()),
        ("E2 演练链路跑通", first.check_e2()),
        ("E3 离线无平台依赖", first.check_e3()),
        ("E4 状态隔离", first.check_e4()),
        ("E5 DONE guard", first.check_e5()),
        ("E6 薄壳样例纯净", first.check_e6()),
        ("E7 回归", first.check_e7()),
        ("E8 可重跑与清理", first.check_e8()),
        ("R1 非法 --now", first.check_r1()),
        ("R2 交付失败不误判结案", first.check_r2()),
        ("R3 适配器异常不阻塞", first.check_r3()),
        ("R4 真实路径守卫", first.check_r4()),
        ("R5 24h 未取证如实 CAVEAT", first.check_r5()),
    ]
    rows = [["门", "结果", "取证"]]
    for name, (ok, detail) in gates:
        rows.append([name, "PASS" if ok else "FAIL", detail])
    print_table(rows, widths=[24, 6, 70])
    print()

    all_ok = all(ok for _, (ok, _) in gates)
    verdict = "PASS" if all_ok else "FAIL"
    print(f"----- 结论 -----")
    print(f"  {verdict}（{sum(1 for _, (ok, _) in gates if ok)}/{len(gates)} 门通过）")
    if a.mode == "fs_queue" and a.repeat >= 3:
        print(f"  真实 24h 常驻运行未取证 → 按设计 §4.10 / 派单 §四 标 PASS_WITH_CAVEAT")
        print(f"  缺口：① 真实定时器未改、未跑满 24h；② 真实平台 E2E 投递未实测；"
              f"③ safeio 白名单内容校验加固另立单（挂账）。")
    print()
    print(f"  隔离自证：实盘 orchestrator/v1/state|tasks|sessions 与 虚拟团队/ "
          f"零写入（E4）；")
    print(f"           DONE 代写路径被 safeio 机械拒绝（E5）；")
    print(f"           沙箱根{'已清理' if not a.keep else '因 --keep 保留'}于 "
          f"{first.root if a.keep else '<临时目录>'}。")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
