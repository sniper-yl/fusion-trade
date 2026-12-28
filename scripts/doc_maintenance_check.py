#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文档维护自检（只读，绝不修改任何文件）。

对齐唯一源：虚拟团队/纲领/08-文档维护机制.md。

检查四类维护动作 + 纲领版本是否“还活着”：
  1. 流转索引是否过期（登记数 vs 实际文件数）——机械可判，最可靠
  2. 归档积压（已结案但仍留在根目录的量级）——粗筛，只给规模不自动搬
  3. 台账新鲜度（末回合距今几天）
  4. 备份与 git 同步新鲜度（最近备份时间、本地工作区是否干净、是否落后远端）
     其中「未提交改动」按 `orchestrator/v1/config/versioning_policy.md` 自动分
     A/B/C 三类（DS-DEV-349）：A 审计件游离→WARN、B 机器态泄漏(ignore 失效)→WARN、
     C 已跟踪 cron churn→INFO、U policy 未覆盖→INFO。分类清单从 policy 解析，
     脚本不硬编码——改分类只改 policy 文件。
  5. 纲领版本新鲜度（VERSION.md 指纹清单 vs 现存纲领文件）

设计原则（与纲领一致）：
  - 只读：本脚本不写、不移动、不删除任何文件，也不改数据库。
  - 不替人判断：归档只给规模和入口，搬不搬由人按 _归档/README 三条件裁定。
  - 诚实标注不可靠项：文件 mtime 曾被批量注记重写（PM-225），故归档不用 mtime 当硬判据。

用法：
    python scripts/doc_maintenance_check.py            # 人话报告
    python scripts/doc_maintenance_check.py --with-remote  # 追加远端核对（本机识别后直接本地核对）+ Gitea 镜像只读状态
"""
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

# DOC_MAINT_ROOT 仅供自检/取证沙箱覆盖仓库根（正常使用不设；设置后全部检查同源改指该根）。
# 例：DOC_MAINT_ROOT=/tmp/dsdev349/sandbox python scripts/doc_maintenance_check.py
ROOT = Path(os.environ.get("DOC_MAINT_ROOT")
            or Path(__file__).resolve().parent.parent)
FLOW = ROOT / "虚拟团队" / "流转"
INDEX = FLOW / "00-流转索引.md"
LEDGER = ROOT / "虚拟团队" / "05-台账.md"
CLOSED_INDEX = FLOW / "00-任务闭环索引.md"
DATA = ROOT / "data"
GUIDE = ROOT / "虚拟团队" / "纲领"
GUIDE_VERSION = GUIDE / "VERSION.md"
POLICY = ROOT / "orchestrator" / "v1" / "config" / "versioning_policy.md"

TODAY = date.today()
LEDGER_FRESH_DAYS = 3      # 台账：建议 3 天内有回合
BACKUP_FRESH_DAYS = 7      # 备份：建议 7 天内有过备份动作
REMOTE_HOST = "super@172.18.56.80"
REMOTE_DIR = "/home/super/workbuddy/fusion-trade"
# DS-DEV-315：Gitea 镜像只读状态（凭据只从环境变量或用户单独提供的凭据文件读取，绝不打印）
GITEA_API = os.environ.get("FT_GITEA_API", "http://172.18.56.210:3000").rstrip("/")
GITEA_REPO = os.environ.get("FT_GITEA_REPO", "admin/fusion-trade")
GITEA_TOKEN_FILE = Path.home() / ".config" / "fusiontrade" / "gitea.env"

OK, WARN, INFO, FAIL = "OK", "WARN", "INFO", "FAIL"
ICON = {OK: "✅", WARN: "⚠️ ", INFO: "ℹ️ ", FAIL: "❌"}


def _git(args, strip=True):
    try:
        r = subprocess.run(["git", "-C", str(ROOT)] + args,
                           capture_output=True, text=True, timeout=20)
        out = r.stdout or ""
        return (out.strip() if strip else out), r.returncode
    except Exception as e:  # noqa: BLE001 - 自检脚本，异常也要给人话
        return "git 调用失败：%s" % e, 1


def _md_count(folder):
    if not folder.is_dir():
        return 0
    return sum(1 for f in folder.iterdir() if f.is_file() and f.suffix == ".md")


def check_index():
    """流转索引登记数 vs 实际 md 数。逐分组核对，机械可判。"""
    groups = [
        ("根目录活跃文件", FLOW, False),   # 索引标题即此名，须逐字匹配
        ("_已结案", FLOW / "_已结案", True),
        ("_存档", FLOW / "_存档", True),
        ("_归档", FLOW / "_归档", True),
        ("DS-DE-199", FLOW / "DS-DE-199", True),
    ]
    if not INDEX.is_file():
        return FAIL, "流转索引文件不存在：%s" % INDEX, "跑 python scripts/rebuild_flow_index.py 重建"
    text = INDEX.read_text(encoding="utf-8", errors="replace")
    diffs = []
    for title, folder, _ in groups:
        m = re.search(r"##\s+%s（(\d+)\s*个）" % re.escape(title), text)
        registered = int(m.group(1)) if m else None
        actual = _md_count(folder)
        if title == "根目录活跃文件":
            actual = max(0, actual - 1)  # 减去 00-流转索引.md 自身
        if registered is None:
            diffs.append("%s：索引未登记该分组" % title)
        elif registered != actual:
            diffs.append("%s：登记 %d / 实际 %d（差 %+d）" %
                         (title, registered, actual, actual - registered))
    if diffs:
        return WARN, "索引跟不上实际文件——" + "；".join(diffs), \
            "跑 python scripts/rebuild_flow_index.py 重跑（只扫文件名+mtime，不动内容）"
    return OK, "五组登记数与实际文件数一致（根目录 + 4 个归档分层）", ""


def check_archive():
    """归档积压：只报根目录活跃文件总量这一可确证事实，不制造假数、不永久亮红灯。

    为什么不数"已结案但没归档"：
      - 主表正文与变更记录里都含"结案"字样，正则全表数会把变更记录也数进去（虚高）；
      - mtime 被 PM-225 批量重写，无法机械判定"满30天"；
      - 根目录活跃文件里还有大量规划/规则/取证件，本就不属于归档对象。
    因此这里只给"根目录活跃总量"作为**规模提示**（INFO），搬不搬按 README 三条件人工裁定。
    """
    root_active = max(0, _md_count(FLOW) - 1)
    archived = sum(_md_count(FLOW / d) for d in ("_已结案", "_存档", "_归档", "DS-DE-199"))
    msg = ("根目录活跃 %d 份、归档分层 %d 份——存量规模如此（历史积压是事实，非本周新增）"
           % (root_active, archived))
    action = ("若要做归档，按 `流转/_归档/README_归档规则.md` 三条件人工筛选；"
              "搬后登记 _移动映射.md 并重跑流转索引。本项只给规模，不判定谁该搬。")
    return INFO, msg, action


def _last_round_date(path):
    """返回最后一条约定格式回合标题的日期；正文中的日期不参与判断。"""
    round_heading_date = re.compile(
        r"^##\s+回合\s+\S+\s+·\s+(20\d{2}-\d{2}-\d{2})(?=\s|$)"
    )
    last = None
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.startswith("## 回合 "):
                    continue
                m = round_heading_date.match(line.rstrip())
                if m:
                    last = m.group(1)
    except Exception:  # noqa: BLE001 - 只读自检，读失败按“无法判断”处理
        return None
    return last


def check_ledger():
    """检查最后一条约定格式回合标题的日期；台账正文日期不影响新鲜度。"""
    if not LEDGER.is_file():
        return FAIL, "台账不存在：%s" % LEDGER, "恢复台账或从 git 取回"
    last = _last_round_date(LEDGER)
    if last is None:
        return WARN, "台账回合标题未见约定日期，无法判断新鲜度", "人工看一眼台账末尾是否写到最近回合"
    try:
        d = datetime.strptime(last, "%Y-%m-%d").date()
    except ValueError:
        return WARN, "台账回合标题日期格式异常：%s" % last, ""
    age = (TODAY - d).days
    if age < 0:
        return WARN, "台账末回合日期 %s 在未来（可能时区/笔误）" % last, ""
    if age <= LEDGER_FRESH_DAYS:
        return OK, "台账末回合 %s（%d 天前），新鲜" % (last, age), ""
    return WARN, "台账末回合 %s（%d 天前），有 %d 天没记新回合" % (last, age, age), \
        "各角色回合末往 05-台账.md 追加一行；PM 每回合同步摘指针"


# ---- 版本控制边界分类（唯一源 = orchestrator/v1/config/versioning_policy.md） ----

def _policy_sections(text):
    """按 `## <n>.` 切分 policy 章节 → {n: body}。"""
    marks = [(m.start(), m.group(1))
             for m in re.finditer(r"^##\s*(\d)\.", text, re.M)]
    out = {}
    for i, (pos, num) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out[num] = text[pos:end]
    return out


def _brace_expand(pat):
    """展开一层 `{a,b,c}`；花括号位于模式末尾时，无通配的条目补 `*`（前缀语义）。"""
    m = re.search(r"\{([^{}]*)\}", pat)
    if not m:
        return [pat]
    pre, post = pat[:m.start()], pat[m.end():]
    out = []
    for part in m.group(1).split(","):
        part = part.strip()
        suffix = ""
        if not post and not re.search(r"[*?]", part) and not part.endswith("/"):
            suffix = "*"
        out.extend(_brace_expand(pre + part + suffix + post))
    return out


def _compact_expand(tok):
    """`a/b/c.ext` 压缩列表 → [a.ext, b.ext, c.ext]（仅无通配且末段带扩展名）。"""
    if re.search(r"[*?{\[]", tok):
        return [tok]
    segs = tok.split("/")
    if (len(segs) >= 2 and "." in segs[-1] and all(segs[:-1])
            and all("." not in s for s in segs[:-1])):
        ext = "." + segs[-1].rsplit(".", 1)[1]
        return [s + ext for s in segs[:-1]] + [segs[-1]]
    return [tok]


def _glob_to_regex(pat):
    out, i = [], 0
    while i < len(pat):
        c = pat[i]
        if c == "*":
            if i + 1 < len(pat) and pat[i + 1] == "*":
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        elif c == "[":
            j = pat.find("]", i)
            if j > i:
                out.append(pat[i:j + 1])
                i = j + 1
                continue
            out.append(r"\[")
        else:
            out.append(re.escape(c))
        i += 1
    return "".join(out)


def _compile_pattern(raw, top_names):
    """policy 路径记号 → 正则。首段是仓库顶层目录则锚定根，否则按后缀匹配。"""
    pats = []
    for b in _brace_expand(raw):
        for tok in _compact_expand(b):
            isdir = tok.endswith("/")
            body_path = tok.rstrip("/")
            anchored = body_path.split("/")[0] in top_names
            pre = "^" if anchored else r"(?:^|/)"
            post = "/" if isdir else "$"
            pats.append(re.compile(pre + _glob_to_regex(body_path) + post))
    return pats


def _policy_patterns():
    """从 versioning_policy.md 解析 A/B/C 三类正则清单。

    → (a_pats, b_pats, c_pats, err)。err 非空表示边界规约缺失/不可解析，
    此时第 6 项须 WARN（不得静默放行）。脚本内不含任何分类清单。
    """
    if not POLICY.is_file():
        return [], [], [], "边界规约缺失：%s" % POLICY
    text = POLICY.read_text(encoding="utf-8", errors="replace")
    sec = _policy_sections(text)
    top_names = {p.name for p in ROOT.iterdir()} if ROOT.is_dir() else set()

    def parse_a(body):
        raws = []
        for line in body.splitlines():
            s = line.strip()
            if not s.startswith("|"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) < 2 or set(cells[0]) <= set("-: "):
                continue
            raws.extend(re.findall(r"`([^`]+)`", cells[0]))
        return raws

    def parse_b(body):
        m = re.search(r"```(.*?)```", body, re.S)
        raws = []
        if m:
            for line in m.group(1).splitlines():
                line = line.split("#", 1)[0].strip()
                if line:
                    raws.append(line)
        return raws

    def parse_c(body):
        # 去掉含空白的反引号命令 span（如 `git add -u orchestrator/`），避免把整根当 C 类
        cleaned = re.sub(r"`[^`]*\s[^`]*`", " ", body)
        raws = re.findall(r"`([^`]+)`", cleaned)
        raws += re.findall(r"[A-Za-z0-9_./*?\-]+/[A-Za-z0-9_./*?\-]*", cleaned)
        return raws

    a_raw = parse_a(sec.get("1", ""))
    b_raw = parse_b(sec.get("2", ""))
    c_raw = parse_c(sec.get("3", ""))
    if not a_raw or not b_raw:
        return [], [], [], "policy A/B 类未解析出路径（章节 1/2 缺失或格式变更）"
    a = [p for r in a_raw for p in _compile_pattern(r, top_names)]
    b = [p for r in b_raw for p in _compile_pattern(r, top_names)]
    c = [p for r in c_raw for p in _compile_pattern(r, top_names)]
    return a, b, c, ""


def _status_entries():
    """git status（-z + untracked-files=all）→ [(code, path)]；返回 (entries, err)。"""
    out, rc = _git(["status", "--porcelain=v1", "-z",
                    "--untracked-files=all"], strip=False)
    if rc != 0:
        return [], out or "git status 失败"
    parts = out.split("\0")
    entries, i = [], 0
    while i < len(parts):
        rec = parts[i]
        i += 1
        if not rec:
            continue
        code, path = rec[:2], rec[3:]
        if code[0] in "RC" or code[1] in "RC":
            i += 1  # 重命名/复制记录的第二段（原路径）
        entries.append((code, path))
    return entries, ""


def _classify_status(entries, a_pats, b_pats, c_pats):
    """逐条 status 归类：A=未跟踪审计件缺失、B=机器态泄漏、C=已跟踪 churn、U=未覆盖。"""
    groups = {"A": [], "B": [], "C": [], "U": []}

    def hit(path, pats):
        return any(p.search(path) for p in pats)

    for code, path in entries:
        untracked = code == "??"
        if hit(path, b_pats):
            groups["B"].append(path)                     # B 本该被 ignore
        elif untracked and hit(path, a_pats):
            groups["A"].append(path)                     # 审计件未纳入 git
        elif (not untracked) and (hit(path, a_pats) or hit(path, c_pats)):
            groups["C"].append(path)                     # 已跟踪 churn/待提交
        else:
            groups["U"].append(path)
    return groups


def _brief(paths, n=8):
    shown = "、".join(paths[:n])
    more = "…（共 %d 条）" % len(paths) if len(paths) > n else ""
    return "（%s%s）" % (shown, more)


def _is_local_remote():
    """识别当前主机即 --with-remote 指向的 Ubuntu 目标（DS-DEV-315）。

    FT_DOC_LOCAL=1/0 可显式覆盖；否则比对 REMOTE_DIR 与 ROOT 是否同一目录，
    并比对本机名/IP 与 REMOTE_HOST 的主机部分。任一确定性匹配即判本机。
    """
    forced = os.environ.get("FT_DOC_LOCAL", "").strip().lower()
    if forced in ("1", "true", "yes"):
        return True
    if forced in ("0", "false", "no"):
        return False
    try:
        if Path(REMOTE_DIR).resolve() == ROOT.resolve():
            return True
    except OSError:
        pass
    host = REMOTE_HOST.split("@", 1)[-1]
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
        return local_ip == socket.gethostbyname(host)
    except OSError:
        return socket.gethostname() == host


def _read_gitea_token():
    """只读取 Gitea token，返回 None 表示无凭据；token 绝不进入日志/输出。"""
    env = os.environ.get("GITEA_TOKEN", "").strip()
    if env:
        return env
    try:
        text = GITEA_TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" in line and not line.startswith("-----"):
            line = line.split("=", 1)[1].strip()
        if line:
            return line
    return None


def _gitea_mirror_status():
    """只读查 Gitea 镜像状态；无凭据或不可达一律返回「未核对」，不升级检查状态。"""
    token = _read_gitea_token()
    if not token:
        return "Gitea 镜像状态：未核对（无只读凭据）"
    try:
        base = "%s/api/v1/repos/%s" % (GITEA_API, GITEA_REPO)
        req = urllib.request.Request(base, headers={"Authorization": "token " + token})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read(65536).decode("utf-8", "replace"))
        branch = (data.get("default_branch") or "master").strip()
        note = "Gitea 镜像状态：分支 %s" % branch
        try:
            creq = urllib.request.Request(
                "%s/branches/%s" % (base, urllib.parse.quote(branch, safe="")),
                headers={"Authorization": "token " + token})
            with urllib.request.urlopen(creq, timeout=8) as resp:
                br = json.loads(resp.read(65536).decode("utf-8", "replace"))
            sha = (br.get("commit") or {}).get("id") or ""
            if sha:
                note += " / HEAD %s" % sha[:7]
        except Exception:  # noqa: BLE001 —— 分支 HEAD 不可读时仍保留仓库可读结论
            pass
        return note
    except Exception:  # noqa: BLE001 —— 只读辅助项失败仅标「未核对」，不泄露凭据/URL 细节
        return "Gitea 镜像状态：未核对（API 不可达或凭据无效）"


def check_backup_and_git(with_remote):
    notes = []
    status = OK
    groups = None
    # 备份新鲜度：只扫 data/ 顶层 backup*，不递归（data/ 约 128G）
    latest = None
    latest_name = ""
    if DATA.is_dir():
        for ent in DATA.iterdir():
            if "backup" in ent.name.lower():
                try:
                    mt = datetime.fromtimestamp(ent.stat().st_mtime).date()
                    if latest is None or mt > latest:
                        latest, latest_name = mt, ent.name
                except OSError:
                    pass
    if latest is None:
        notes.append("data/ 下未见 backup* 痕迹（若近期无写库任务属正常）")
        # 备份痕迹是写库任务触发的副产品，非周期机制；无痕迹不判违规
    else:
        age = (TODAY - latest).days
        tag = "近" if age <= BACKUP_FRESH_DAYS else "距今较久"
        notes.append("最近备份痕迹 %s（%s，%d 天前，%s）" % (latest, latest_name, age, tag))
    # git 本地状态
    head, rc = _git(["rev-parse", "--short", "HEAD"])
    if rc == 0:
        notes.append("本地 HEAD %s" % head)
    entries, err = _status_entries()
    if err:
        notes.append("工作区状态读取失败：%s" % err)
        if status == OK:
            status = WARN
    elif not entries:
        notes.append("本地工作区干净")
    else:
        a_pats, b_pats, c_pats, perr = _policy_patterns()
        if perr:
            notes.append("本地工作区有 %d 处未提交改动；A/B/C 分类不可用：%s"
                         % (len(entries), perr))
            if status == OK:
                status = WARN
        else:
            groups = _classify_status(entries, a_pats, b_pats, c_pats)
            notes.append(
                "本地工作区 %d 处未提交改动 → A 审计游离 %d｜B 机器态泄漏 %d"
                "｜C 已跟踪 churn %d｜U 未分类 %d"
                % (len(entries), len(groups["A"]), len(groups["B"]),
                   len(groups["C"]), len(groups["U"])))
            if groups["A"]:
                notes.append("A 类（审计证据未纳入 git，须处理）" + _brief(groups["A"]))
            if groups["B"]:
                notes.append("B 类（ignore 失效，机器态游离）" + _brief(groups["B"]))
            if groups["C"]:
                notes.append("C 类（已跟踪 churn，正常）" + _brief(groups["C"], 5))
            if groups["U"]:
                notes.append("U 类（policy 未覆盖，建议补 %s 分类）" % POLICY.name
                             + _brief(groups["U"]))
            if groups["A"] or groups["B"]:
                status = WARN
            elif status == OK:
                status = INFO
    sb, rc = _git(["status", "-sb"])
    if rc == 0 and ("ahead" in sb or "behind" in sb):
        notes.append("与 Gitee 有差异：%s" % sb.splitlines()[0])
        if status == OK:
            status = WARN
    # 远端核对（DS-DEV-315）：本机识别后直接本地核对，不再 ssh 自连恒失败
    if with_remote:
        if _is_local_remote():
            try:
                out = subprocess.run(
                    ["bash", "-lc", "cd %s && git rev-parse --short HEAD && git status --porcelain | head -3"
                     % REMOTE_DIR],
                    capture_output=True, text=True, timeout=20)
                txt = (out.stdout or "").strip()
                notes.append("本机识别（%s == 远端目标 %s）→ 直接本地核对 HEAD/状态：%s"
                             % (socket.gethostname(), REMOTE_DIR, txt.replace("\n", " / ") or "无未提交改动"))
            except Exception as e:  # noqa: BLE001
                notes.append("本机核对异常（未核对）：%s" % e)
        else:
            try:
                r = subprocess.run(
                    ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", REMOTE_HOST,
                     "cd %s && git rev-parse --short HEAD && git status --porcelain | head -3" % REMOTE_DIR],
                    capture_output=True, text=True, timeout=20)
                out = (r.stdout or "").strip()
                if r.returncode == 0 and out:
                    notes.append("Ubuntu HEAD/状态：%s" % out.replace("\n", " / "))
                else:
                    notes.append("Ubuntu 未核对（ssh 不通或目录异常）：%s" %
                                 (r.stderr or "").strip()[:80])
            except Exception as e:  # noqa: BLE001
                notes.append("Ubuntu 未核对（ssh 异常）：%s" % e)
    # Gitea 镜像只读状态：无凭据/不可达仅标「未核对」，不升 WARN/FAIL
    notes.append(_gitea_mirror_status())
    action = ""
    if status != OK:
        action = "写库前/里程碑后做一致性快照（sqlite backup API，勿复制 3.8G 整库到仓库）；" \
                 "结案按 05-公共条款 §二 pull→add→commit→push；三处 HEAD 用 ssh 抽查"
    if groups and (groups["A"] or groups["B"] or groups["U"]):
        tips = []
        if groups["A"]:
            tips.append("A 类逐文件 `git add -- <path>` 点名入库（禁 add . / -A；"
                        "SL-* 件留守门人归线）")
        if groups["B"]:
            tips.append("B 类核对 .gitignore 是否被撤销/force-add（禁 force-add）")
        if groups["U"]:
            tips.append("U 类由人判定后补 %s 分类（脚本不猜）" % POLICY.name)
        action = (action + "；" if action else "") + "；".join(tips)
    return status, "；".join(notes), action


def check_guide_version():
    """纲领版本新鲜度：VERSION.md 指纹清单 vs 现存纲领文件（只读）。"""
    if not GUIDE_VERSION.is_file():
        return WARN, "纲领版本登记缺失：虚拟团队/纲领/VERSION.md 不存在", \
            "按 AGENTS.md §〇 第 8 步建立版本登记（登记日期 + 改了哪几条 + 全目录指纹）"
    txt = GUIDE_VERSION.read_text(encoding="utf-8")
    m = re.search(r"```\n(.*?)```", txt, re.S)
    if not m:
        return WARN, "VERSION.md 内未找到指纹清单代码块", \
            "恢复「指纹清单」代码块（每行：sha256 + 两个空格 + 文件名）"
    recorded = {}
    for line in m.group(1).strip().splitlines():
        mm = re.match(r"([0-9a-f]{64})\s+(.+)$", line.strip())
        if mm:
            recorded[mm.group(2).strip()] = mm.group(1)
    if not recorded:
        return WARN, "VERSION.md 指纹清单为空", "补登记 纲领 00~08 各文件 sha256"
    missing, mismatch = [], []
    for name, want in recorded.items():
        f = GUIDE / name
        if not f.is_file():
            missing.append(name)
            continue
        if hashlib.sha256(f.read_bytes()).hexdigest() != want:
            mismatch.append(name)
    extra = [f.name for f in GUIDE.glob("*.md")
             if f.name != "VERSION.md" and f.name not in recorded]
    bad = missing + mismatch + extra
    if bad:
        return WARN, "纲领有 %d 份与 VERSION.md 登记不符（%s）" % (len(bad), "、".join(bad[:4])), \
            "先按 AGENTS.md §〇 第 2~5 步重读现文件（以现文件为准）；再由改纲领的那一人在同回合更新 VERSION.md 指纹（08 §一 动作3）"
    return OK, "纲领 %d 份指纹与 VERSION.md 登记一致" % len(recorded), ""


def main():
    ap = argparse.ArgumentParser(description="文档维护自检（只读）")
    ap.add_argument("--with-remote", action="store_true", help="追加 ssh 核对 Ubuntu HEAD")
    args = ap.parse_args()

    results = [
        ("1. 流转索引（文件清单）", check_index()),
        ("2. 归档积压", check_archive()),
        ("3. 台账新鲜度", check_ledger()),
        ("4. 备份与 git 同步", check_backup_and_git(args.with_remote)),
        ("5. 纲领版本（VERSION.md）", check_guide_version()),
    ]

    print("=" * 62)
    print(" FusionTrader · 文档维护自检（只读，不改动任何文件）")
    print(" 时间：%s ｜ 仓库：%s" % (datetime.now().strftime("%Y-%m-%d %H:%M"), ROOT))
    print("=" * 62)
    for title, (st, msg, action) in results:
        print("\n【%s】%s" % (title, ICON[st] + " " + st))
        print("  结论：%s" % msg)
        if action:
            print("  动作：%s" % action)
    n_need = sum(1 for _, (st, _, _) in results if st in (WARN, FAIL))
    print("\n" + "-" * 62)
    print("总计：%d 项需处理 / %d 项正常" % (n_need, len(results) - n_need))
    print("唯一源：虚拟团队/纲领/08-文档维护机制.md ｜ 判据细节见各处指针，本脚本只提醒不做判断")
    return 0


if __name__ == "__main__":
    sys.exit(main())
