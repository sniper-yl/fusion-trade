#!/usr/bin/env python3
"""scripts/evidence_precheck.py —— 证据机检前置（seal 前自动验，治本第 2 件）

seal 前对交付件 Evidence Matrix 逐项机检，不齐当场退回、不进粗评：

  硬拦（exit 1 + 逐项清单，证据缺失/数字不一致，05 §十二红线）：
    - 无 Evidence Matrix / 无 E1–E5 行 / E 项重复
    - 每行命令为空、占位，或非可执行命令（纯中文描述，如「A3 一致性核验（…）」）
    - 每行输出摘要为空/占位
    - 每行产物路径为空/占位/—、实物不存在或是目录
    - size / MD5 格式非法，或与实物重算不一致
    - 每行无 rc 记录（输出摘要与产物文本中均无 `rc=<数字>`）
    - 矩阵非生成器产物（2027-01-01 强制）：无 `evidence_gen:v1` 指纹标记、
      标记 rows/fp 与 E 行原文不一致、摘要非生成器格式
      `[tag] rc=N，Xs，首行：…`、产物非生成器留痕格式
      （`$ <命令>` + `rc=N` + `--- stdout ---`）——手写矩阵 seal 前硬拦
  提示不硬拦（05 §十二纯形式缺项，受理人补齐并台账登记）：
    - `## Evidence Matrix` 标题级别/后缀不精确、三必答字段缺失
      （复用 scripts/form_precheck.py 的判定，不重造）
    - mtime 与实物不一致但 size/MD5 一致（疑似拷贝触碰，受理人核）
    - 输出摘要明示 rc≠0（须受理人核说明/复跑证据，见派单模板 §六）

证据矩阵必须由 scripts/evidence_gen.py 实跑生成（delivery_selfcheck 一条
命令跑命令→拼矩阵→自检），手写/手改矩阵在 seal 前被本机检硬拦，不进粗评。
另含源码引用内容机检（check_source_citations）：扫描交付正文 + 矩阵产物
文本件（.md/.txt/.log，2MB 上限）中反引号 .py 引用行的行号/标识符/代码
片段/数据文件/否定声称，对源码实物核验；默认 --citation-mode block 硬拦
当场退回，warn 为应急降级（只提示）。证据矩阵请用 scripts/evidence_gen.py
生成、勿手写；交付前一条自检见 scripts/delivery_selfcheck.py。

用法：
  .venv/bin/python scripts/evidence_precheck.py --delivery <交付件.md> \
      [--repo-root <仓库根>] [--outbox-dir <outbox/单号.次数 目录>] \
      [--citation-mode block|warn]
  .venv/bin/python scripts/evidence_precheck.py --outbox-dir <目录> --tid <单号> --role <角色>
  .venv/bin/python scripts/evidence_precheck.py --delivery <文件> --citations-only \
      [--scan-file <产物文本件>]... [--citation-mode block|warn]

退出码：0 = 放行（可带提示清单）；1 = 硬拦（清单逐项指出哪项）；2 = 用法错误。
queue_ticket.py cmd_seal 以钩子方式调用 check_evidence()，逻辑只此一份。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MATRIX_HEADER = ("E 项", "命令", "输出摘要", "产物路径", "mtime", "size", "MD5")
REQUIRED_E = tuple(f"E{k}" for k in range(1, 6))
PLACEHOLDER_RE = re.compile(r"\bTBD\b|待填|占位|见下|见\s*log|xx:xx|^[-—–]+$|^[（(].*[）)]$", re.I)
RC_RE = re.compile(r"\brc\s*=\s*(-?\d+)|\bexit(?:\s+code)?\s*[:=]\s*(-?\d+)|\breturncode\s*[:=]\s*(-?\d+)", re.I)
# 可执行命令判据：含已知工具/解释器/脚本路径/env 前缀之一即算命令；
# 纯中文描述（无任何 ASCII 命令 token）判为非命令。
COMMAND_TOKEN_RE = re.compile(
    r"(\.venv/bin/python|python3?\b|pytest\b|grep\b|git\b|sqlite3\b|bash\b|sh\b|"
    r"echo\b|true\b|false\b|printf\b|sleep\b|test\b|sed\b|awk\b|sort\b|uniq\b|cut\b|tee\b|xargs\b|du\b|df\b|ps\b|date\b|pwd\b|env\b|which\b|chmod\b|mkdir\b|ls\b|cat\b|stat\b|md5sum\b|sha256sum\b|diff\b|curl\b|find\b|wc\b|head\b|tail\b|"
    r"PYTHONPATH=|[A-Z_]+=\S+\s+\S|[\w./-]+\.py\b|[\w./-]+\.sh\b|\./\S|scripts/\S|"
    r"orchestrator/\S|\.venv/\S)"
)
RC_SCAN_MAX_BYTES = 2_000_000
# 生成器指纹标记：与 evidence_gen.py 同口径，改一处须同步另一处（单测覆盖）
GEN_MARKER_RE = re.compile(r"<!--\s*evidence_gen:v1\s+rows=(\d+)\s+fp=([0-9a-f]{32})\s*-->")
GEN_SUMMARY_RE = re.compile(r"^\[[^\]]+\] rc=-?\d+，\d+\.\d+s，首行：")
GEN_ARTIFACT_RC_RE = re.compile(r"(?m)^rc=-?\d+$")


def _matrix_fingerprint(rows: list[list[str]]) -> str:
    canon = "\n".join("|".join(cells) for cells in rows)
    return hashlib.md5(canon.encode("utf-8"), usedforsecurity=False).hexdigest()


def _check_generator_marker(text: str, rows: list[list[str]]) -> list[str]:
    """生成器产物硬验：标记在位且 rows/fp 与 E 行七列原文一致。"""
    m = GEN_MARKER_RE.search(text)
    if m is None:
        return ["Evidence Matrix 无 evidence_gen 生成器指纹标记"
                "（手写矩阵禁止 seal；须用 scripts/evidence_gen.py 实跑验收命令生成，"
                "或 scripts/delivery_selfcheck.py 一条命令生成+自检）"]
    problems = []
    if int(m.group(1)) != len(rows):
        problems.append(f"生成器标记 rows={m.group(1)} ≠ E 行数 {len(rows)}"
                        "（矩阵被手改，须重跑 evidence_gen.py）")
    if m.group(2) != _matrix_fingerprint(rows):
        problems.append("生成器标记 fp 与 E 行原文指纹不一致"
                        "（矩阵被手改，须重跑 evidence_gen.py，禁手改行后沿用旧标记）")
    return problems


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def parse_matrix(text: str) -> tuple[list[list[str]], bool, bool]:
    """返回 (E 行列表, 有 Evidence Matrix 字样, 七列表头合规)。

    表体界定与 queue_ticket._check_matrix 同口径：表头后至下一个标题间的表格行；
    无合规表头时退化为全文扫描七列 E 行（表头问题归形式提示，不掩盖证据行）。
    """
    lines = text.split("\n")
    has_matrix = any("Evidence Matrix" in ln for ln in lines)
    header_idx = None
    for i, ln in enumerate(lines):
        if "Evidence Matrix" in ln:
            for j in range(i, min(i + 8, len(lines))):
                cols = _split_row(lines[j])
                if len(cols) == 7 and all(h in cols for h in MATRIX_HEADER):
                    header_idx = j
                    break
            if header_idx is not None:
                break
    rows: list[list[str]] = []
    if header_idx is not None:
        for ln in lines[header_idx + 1:]:
            s = ln.strip()
            if s.startswith("#"):
                break
            cols = _split_row(ln)
            if len(cols) == 7 and re.fullmatch(r"E\d+", cols[0]):
                rows.append(cols)
    else:
        for ln in lines:
            cols = _split_row(ln)
            if len(cols) == 7 and re.fullmatch(r"E\d+", cols[0]):
                rows.append(cols)
    return rows, has_matrix, header_idx is not None


def _form_hints(text: str) -> list[str]:
    """纯形式缺项提示（05 §十二）：复用 form_precheck 判定，失败只提示不硬拦。"""
    hints: list[str] = []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import form_precheck  # noqa: PLC0415  # 同目录复用，避免重造判定
        for name, fn in (("Evidence Matrix 标题", form_precheck.check_exact_heading),
                         ("三必答字段", form_precheck.check_mandatory_fields)):
            ok, detail = fn(text)
            if not ok:
                hints.append(f"[形式·05§十二] {name}：{detail}（受理人补齐并台账登记，不硬拦）")
    except Exception as e:  # noqa: BLE001  # 提示档故障不得掩盖证据硬检
        hints.append(f"[形式·05§十二] form_precheck 复用失败（仅提示档受影响）：{e}")
    return hints


def _resolve_artifact(raw: str, repo_root: Path, outbox_dir: Path | None,
                      delivery_dir: Path) -> Path | None:
    """产物路径解析：取首个反引号/空白 token，依次按绝对路径、仓库根、outbox、交付件目录找实物。"""
    token = raw.strip()
    m = re.search(r"`([^`]+)`", token)
    if m:
        token = m.group(1).strip()
    else:
        token = token.split()[0].strip("`，,；;") if token.split() else ""
    if not token or "*" in token:
        return None
    p = Path(token)
    cands = [p] if p.is_absolute() else [repo_root / p, delivery_dir / p]
    if outbox_dir is not None and not p.is_absolute():
        cands.insert(1, outbox_dir / p)
    for c in cands:
        if c.exists():
            return c
    return None


def _md5_of(path: Path) -> str:
    h = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


import os as _os  # noqa: E402

# ---------------------------------------------------------------------------
# 源码引用内容机检（证据内容层）：交付正文/矩阵产物文本件里凡以反引号引用
# .py 源码文件并对它下断言（行号/标识符/代码片段/数据文件/否定声称）者，
# 逐项对源码实物核验。手写描述与源码不符（DS-DE-300.2 A7 行 2/3 类）在
# seal 前当场硬拦退回，不再等 R11 复核才发现。
#
# 口径（精度优先，宁漏勿误伤正常交付）：
#   - 只核「同一行内有反引号 .py 路径」的行（表格行/段落行）；该行其它反引号
#     token 与 Lx/Lx-y 行号引用归属到其前方最近的所引文件，否定声称归属首个
#     所引文件。无 .py 引用的行、围栏代码块（命令与实测输出）不核。
#   - 反驳语境行跳过：含 不符/错误/FAIL/不成立/反驳/引述 等词的行是在引述
#     别人的错误说法（如 QA 复核报告），不是本交付的断言。仅「更正」二字
#     不跳过（更正后的正确断言仍须核），「0 引用」是可核的否定声称不跳过。
#   - 硬拦：所引文件不存在、L 越界、标识符在所引文件缺席、带运算符代码
#     片段非源码子串（归一空白/引号后）、声称的数据文件名不在源码、
#     文件级否定声称（全文件无 X / 不读 X / X 0 引用）与源码相反。
#   - 警告不硬拦：标识符在文件内但不在所引行号区间、片段部分命中
#     （SQL 改写/省略号/同行 token 子序列）、行为关键词与所引区间不符、
#     同名文件多处命中取最短路径。
#   - 对象级否定（payload 不含 `calendar`、非 `missing`）作用域不是文件，
#     不核也不当正面断言。行为级否定（无 sleep 轮询）同理不核。
#   - 本段自身异常由调用方降级为提示，绝不崩 seal。
# ---------------------------------------------------------------------------

CITATION_TEXT_MAX_BYTES = 2_000_000
CITATION_TEXT_EXTS = {".md", ".txt", ".log"}
_REBUTTAL_RE = re.compile(r"不符|错误|FAIL|不成立|反驳|引述|引用原|原引用|误判为|错写|写错")
_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_PY_TOKEN_RE = re.compile(r"^[\w./-]+\.py(?::\d+(?:-\d+)?)?$")
_LINE_REF_RE = re.compile(r"\bL(\d+)(?:\s*[-–~]\s*L?(\d+))?(?:\s*/\s*L?(\d+))?")
_DATA_FILE_RE = re.compile(r"^[\w./-]+\.(?:json|db|sqlite3?|csv|parquet|ya?ml|toml|ini|cfg)$")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_CITATION_STOPWORDS = {
    "rc", "ok", "True", "False", "None", "null", "true", "false", "pass",
    "fail", "PASS", "FAIL", "exit", "return", "import", "from", "def",
    "class", "if", "else", "elif", "for", "while", "with", "as", "not",
    "and", "or", "in", "is", "lambda", "try", "except", "finally",
    "raise", "yield", "await", "async", "global", "nonlocal", "assert",
    "del", "pass", "break", "continue", "self", "cls",
    # Python 内置/异常名与 SQL 关键词是通用词，非所引文件专属标识符
    "Path", "dict", "list", "set", "str", "int", "float", "bool", "len",
    "print", "range", "type", "isinstance", "hasattr", "getattr", "setattr",
    "ValueError", "TypeError", "KeyError", "IndexError", "RuntimeError",
    "NameError", "FileNotFoundError", "PermissionError", "TimeoutError",
    "Exception", "ImportError", "ModuleNotFoundError", "AssertionError",
    "VACUUM", "DROP", "CREATE", "INSERT", "UPDATE", "DELETE", "SELECT",
    "PRAGMA", "COUNT", "ORDER", "WHERE", "FROM",
}
# 行为关键词 -> 源码中应出现的痕迹（仅警告档；带行号引用时核所引区间）
_BEHAVIOR_KEYWORDS = (
    ("sleep", ("sleep",)),
    ("轮询", ("sleep", "while")),
    ("静默退出", ("return 0", "exit(0)", "exit 0", "sys.exit(0)")),
    ("周一", ("weekday", "monday", "周一")),
    ("30 分钟", ("30",)),
    ("30分钟", ("30",)),
)
# 中文否定短语 -> 若源码含任一痕迹则声称与源码相反（硬拦）
_NEGATED_PHRASES = (
    (re.compile(r"无交易日(?:集合)?判定|不参与休市日判定|无休市日判定"),
     ("load_trade_calendar", "expected_trading_day", "trade_calendar")),
    (re.compile(r"无周一兜底|无周一"),
     ("weekday", "monday")),
)


def _norm_code(s: str) -> str:
    """代码片段归一：统一引号、去空白（TARGET_MAX = "x" 与 TARGET_MAX="x" 等价）。"""
    s = s.replace("'", '"').replace("‘", '"').replace("’", '"')
    s = s.replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", "", s)


class _SourceFile:
    """所引源码实物缓存：行、全文、归一全文、逐行归一。"""

    def __init__(self, path: Path, repo_root: Path | None = None):
        self.path = path
        self.text = path.read_text(encoding="utf-8", errors="replace")
        self.lines = self.text.split("\n")
        self.norm = _norm_code(self.text)
        self.norm_lines = [_norm_code(ln) for ln in self.lines]
        # patch 未入主树时同一路径的 worktree 版本（新标识符只在其中）：
        # 缺席判定降警告而非硬拦，避免误伤引用 patch 内容的交付。
        self.alt_text = ""
        if repo_root is not None:
            try:
                rel = path.relative_to(repo_root)
            except ValueError:
                rel = None
            if rel is not None and ".worktrees" not in rel.parts:
                for wt in sorted((repo_root / ".worktrees").glob(f"*/{rel}")):
                    if wt.is_file():
                        self.alt_text += wt.read_text(encoding="utf-8", errors="replace") + "\n"

    def has_ident(self, ident: str) -> bool:
        return re.search(rf"\b{re.escape(ident)}\b", self.text) is not None

    def has_ident_alt(self, ident: str) -> bool:
        return bool(self.alt_text) and re.search(
            rf"\b{re.escape(ident)}\b", self.alt_text) is not None

    def interval_text(self, lo: int, hi: int) -> str:
        return "\n".join(self.lines[max(lo, 1) - 1:hi])


_INDEX_CACHE: dict[Path, dict[str, list[Path]]] = {}


def _basename_index(repo_root: Path) -> dict[str, list[Path]]:
    """仓库内 .py 文件名索引（裸文件名/部分路径解析用），跳过 .git/.venv/data 等。

    进程内缓存（seal 单次进程口径；长驻调用方新建文件后需重启进程刷新）。
    """
    if repo_root in _INDEX_CACHE:
        return _INDEX_CACHE[repo_root]
    index: dict[str, list[Path]] = {}
    skip = {".git", ".venv", "__pycache__", "node_modules", ".worktrees"}
    count = 0
    for dirpath, dirnames, filenames in _os.walk(repo_root):
        rel = Path(dirpath).relative_to(repo_root)
        # 剪枝：隐藏目录/.venv/worktree 不进；仓库根 data/ 是数据区不进（src/data 是源码保留）
        dirnames[:] = [d for d in dirnames
                       if d not in skip and not d.startswith(".")
                       and not (rel == Path(".") and d == "data")]
        for fn in filenames:
            if fn.endswith(".py"):
                index.setdefault(fn, []).append(Path(dirpath) / fn)
                count += 1
        if count > 20000:
            break
    _INDEX_CACHE[repo_root] = index
    return index


def _resolve_cited_py(token: str, repo_root: Path, extra_dirs: list[Path],
                      index: dict[str, list[Path]] | None) -> tuple[Path | None, str | None]:
    """解析反引号 .py token -> (实物路径, 警告)。不存在返回 (None, None)。"""
    raw = token.split(":")[0].strip().lstrip("./") if token.startswith("./") else token.split(":")[0].strip()
    p = Path(raw)
    if p.is_absolute():
        return (p, None) if p.is_file() else (None, None)
    if "/" in raw:
        for base in [repo_root, *extra_dirs]:
            cand = base / p
            if cand.is_file():
                return cand, None
        # 部分路径（dsde213/refresh_calendar.py）/ worktree 前缀路径：
        # 逐级剥离前导目录按后缀在仓库内找实物，找到则警告口径后核验
        parts = p.parts
        for i in range(1, len(parts)):
            cand = repo_root.joinpath(*parts[i:])
            if cand.is_file():
                return cand, (f"所引路径 `{token}` 在仓库根下不存在，按后缀 "
                              f"{'/'.join(parts[i:])} 核验（引用请写仓库相对全路径）")
        hits = [h for h in (index or {}).get(p.name, [])
                if str(h.relative_to(repo_root)).endswith(raw)]
        if len(hits) == 1:
            return hits[0], (f"所引路径 `{token}` 为部分路径，按 "
                             f"{hits[0].relative_to(repo_root)} 核验（引用请写仓库相对全路径）")
        # patch 新增文件尚在 worktree 未入主树：按 worktree 实物核验并警告口径
        wt_hits = sorted((repo_root / ".worktrees").glob(f"*/{raw}"),
                         key=lambda h: h.stat().st_mtime, reverse=True)
        wt_hits = [h for h in wt_hits if h.is_file()]
        if wt_hits:
            return wt_hits[0], (f"所引路径 `{token}` 不在主树，按 worktree 实物 "
                                f"{wt_hits[0].relative_to(repo_root)} 核验（入主树后以主树为准）")
        return None, None
    # 裸文件名：仓库索引找同名
    hits = (index or {}).get(raw, [])
    if not hits:
        for base in extra_dirs:
            cand = base / p
            if cand.is_file():
                return cand, None
            deep = [h for h in base.rglob(raw) if h.is_file()]
            if deep:
                return deep[0], (f"裸文件名 `{raw}` 按 {deep[0]} 核验（引用请写全路径）")
        # 证据脚本常落在 data/<单号>/ 下（索引剪枝区），一层 glob 找
        data_hits = [h for h in (repo_root / "data").glob(f"*/{raw}") if h.is_file()]
        if data_hits:
            return data_hits[0], (f"裸文件名 `{raw}` 按 "
                                  f"{data_hits[0].relative_to(repo_root)} 核验（引用请写全路径）")
        return None, None
    hits = sorted(hits, key=lambda h: (len(h.parts), str(h)))
    warn = None
    if len(hits) > 1:
        warn = (f"裸文件名 `{raw}` 仓库内 {len(hits)} 处同名，取 {hits[0].relative_to(repo_root)} 核验"
                "（引用请写全路径）")
    return hits[0], warn


def _fragment_tokens(fragment: str) -> list[str]:
    """片段 token 化（标识符/数字/运算符），供同行子序列部分命中判定。"""
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|==|!=|>=|<=|->|[^\sA-Za-z0-9_]",
                      fragment)


def _is_subsequence(needle: list[str], hay: list[str]) -> bool:
    it = iter(hay)
    return all(any(tok == h for h in it) for tok in needle)


def check_source_citations(texts: list[tuple[str, str]], repo_root: Path,
                           extra_dirs: list[Path] | None = None) -> tuple[list[str], list[str]]:
    """核验源码引用断言。texts=[(标签, 全文)]，返回 (硬拦, 警告)。

    标签用于定位（如交付件名/产物名），行号为该文本内行号。
    """
    extra_dirs = extra_dirs or []
    hard: list[str] = []
    warns: list[str] = []
    seen: set[tuple] = set()
    sources: dict[Path, _SourceFile] = {}
    index: dict[str, list[Path]] | None = None

    def emit(bucket: list[str], label: str, lineno: int, msg: str) -> None:
        key = (label, lineno, msg)
        if key not in seen:
            seen.add(key)
            bucket.append(f"[引用] {label}:{lineno} {msg}")

    def load(path: Path) -> _SourceFile:
        if path not in sources:
            sources[path] = _SourceFile(path, repo_root)
        return sources[path]

    for label, text in texts:
        in_fence = False
        for lineno, line in enumerate(text.split("\n"), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or "`" not in line:
                continue
            tokens = [(m.start(), m.end(), m.group(1).strip())
                      for m in _BACKTICK_RE.finditer(line)]
            cited_all = [(s, e, t) for s, e, t in tokens
                         if _PY_TOKEN_RE.match(t) and "*" not in t and "{" not in t]
            if not cited_all:
                continue
            # 主体引用 = 其分句（|；。分隔）内首个反引号 token 的 .py；
            # 括号内旁引（在 `monitor_tasks.py:180`）只验存在/行号，不抢归属。
            # 全行只有旁引时主体靠上下文隐含，整行跳过（宁漏勿误伤）。
            def _is_subject(pos: int) -> bool:
                # 括号内旁引（在/见/如 `x.py`）非主体；其余引用（含与/、列举的
                # 第二个文件）均为主体，归属随最近主体切换。
                before = line[max(0, pos - 6):pos]
                return not re.search(r"[（(](?:在|见|如|即)\s*$", before)
            cited = [c for c in cited_all if _is_subject(c[0])]
            if not cited:
                continue
            if _REBUTTAL_RE.search(line):
                continue  # 反驳/引述语境：行内是别人的错误说法，不是本交付断言

            # 所引文件解析（不存在=硬拦；该行其余断言无从核，跳过）
            cited_src: list[tuple[int, int, str, _SourceFile | None]] = []
            bad_file = False
            for s, e, t in cited_all:  # 旁引也验存在/行号
                if c_is_side := (s, e, t) not in cited:
                    pass
                if index is None:
                    index = _basename_index(repo_root)
                path, warn = _resolve_cited_py(t, repo_root, extra_dirs, index)
                if warn:
                    emit(warns, label, lineno, warn)
                if path is None:
                    # 改名/提案语境（派单写 X、实际落 Y、命名偏差）引的是不存在的
                    # 旧名/拟名，降警告；其余不存在仍硬拦。
                    ctx = line[max(0, s - 40):e + 40]
                    if re.search(r"偏差|改名|实际落|拟|原名|不存在|未落盘|已删除", ctx) \
                            or line[e:e + 6].lstrip().startswith("→"):
                        emit(warns, label, lineno,
                             f"所引文件 `{t}` 不存在（改名/提案语境，请核是否为旧名/拟名）")
                        cited_src.append((s, e, t, None))
                        continue
                    emit(hard, label, lineno, f"所引源码文件不存在：`{t}`")
                    bad_file = True
                    cited_src.append((s, e, t, None))
                else:
                    cited_src.append((s, e, t, load(path)))
            if bad_file:
                continue

            subject_src = [(s, src) for (s, e, t, src) in cited_src
                           if (s, e, t) in cited and src is not None]
            if not subject_src:
                continue
            primary = subject_src[0][1]
            assert primary is not None

            def owner(pos: int) -> _SourceFile:
                """token/行号归属：前方最近的主体所引文件；旁引不抢归属。"""
                chosen = subject_src[0][1]
                for s, src in subject_src:
                    if s <= pos:
                        chosen = src
                assert chosen is not None
                return chosen

            # ---- 行号引用 Lx / Lx-y / path.py:N ----
            line_refs: list[tuple[int, int, int, _SourceFile]] = []  # (pos, lo, hi, src)
            for m in _LINE_REF_RE.finditer(line):
                lo = int(m.group(1))
                hi = int(m.group(2)) if m.group(2) else lo
                src = owner(m.start())
                line_refs.append((m.start(), lo, hi, src))
                if m.group(3):  # L658/750 形式：第二个单行引用
                    line_refs.append((m.start(), int(m.group(3)), int(m.group(3)), src))
                if lo < 1 or hi < lo or hi > len(src.lines):
                    emit(hard, label, lineno,
                         f"行号引用 L{lo}" + (f"-{hi}" if hi != lo else "")
                         + f" 越界：{src.path.name} 共 {len(src.lines)} 行")
            for s, _e, t, src in cited_src:
                m = re.search(r":(\d+)(?:-(\d+))?$", t)
                if m and src is not None:
                    lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
                    line_refs.append((s, lo, hi, src))
                    if lo < 1 or hi > len(src.lines):
                        emit(hard, label, lineno,
                             f"行号引用 `{t}` 越界：{src.path.name} 共 {len(src.lines)} 行")

            # ---- 中文否定短语（无交易日集合判定类）----
            for pat, traces in _NEGATED_PHRASES:
                if pat.search(line) and any(primary.has_ident(tr) for tr in traces):
                    emit(hard, label, lineno,
                         f"否定声称「{pat.search(line).group(0)}」与源码相反："
                         f"{primary.path.name} 含 {'/'.join(tr for tr in traces if primary.has_ident(tr))}")

            # ---- 反引号 token 逐项核 ----
            cited_spans = {(s, e) for s, e, _t in cited_all}
            negated_until = -1  # 文件级否定声称作用域（同分句内 /、列举延续）
            negated_spans: set[tuple[int, int]] = set()
            prev_token_end = -1
            first_subject_pos = subject_src[0][0]
            stems = {Path(n).stem for n in (index or {})}
            for s, e, tok in tokens:
                if (s, e) in cited_spans:
                    prev_token_end = e
                    continue
                if s < first_subject_pos:
                    prev_token_end = e
                    continue  # 首个主体引用之前的 token 归属不明（清单/背景），不核
                tok_clean = tok.strip().strip("。；：、，】」”’")
                if not tok_clean:
                    prev_token_end = e
                    continue
                before = line[max(0, s - 24):s]
                after = line[e:e + 12]
                # 对象级否定/非 X：作用域非文件，不核
                if re.search(r"(?:不含|不包含|没有|未包含|非|缺|缺少|未导入|没有导入)\s*$", before):
                    prev_token_end = e
                    continue
                # 文件级否定：无 X / 全文件无 X / 不读 X / X（0 引用），及同分句列举延续
                negated = bool(re.search(
                    r"(?:全文件|文件中|文件内|源码中|源码内)?\s*(?:无任何|无|不存在|未出现|不读|未读|不引用|未引用)\s*$",
                    before))
                if not negated and re.match(r"\s*[（(]?\s*0\s*引用", after):
                    negated = True
                if not negated and s < negated_until and prev_token_end >= 0:
                    between = _BACKTICK_RE.sub("", line[prev_token_end:s])
                    if re.fullmatch(r"[\s/、，,（()）在:：\d.-]*", between):
                        negated = True
                if negated:
                    negated_spans.add((s, e))
                    # 作用域延至本分句末（；。| 止）
                    ends = [line.find(c, e) for c in "；。|"]
                    ends = [x for x in ends if x != -1]
                    negated_until = min(ends) if ends else len(line)
                    src = primary
                    core = tok_clean.split("(")[0].strip()
                    if "=" in tok_clean or "→" in tok_clean:
                        prev_token_end = e
                        continue  # 公式级否定多为改前状态描述，作用域非当前源码
                    if (tok_clean.startswith(".") or "/" in tok_clean) \
                            and not _DATA_FILE_RE.match(tok_clean):
                        prev_token_end = e
                        continue  # 路径/环境级否定（如无 `.venv`），非源码内容
                    # 裸「无 X」且同分句前方有行号引用：作用域为所引区间
                    # （如 L73 返回 list，无 `set(`），非全文件；全文件无/不读/0引用为文件级
                    file_scope = bool(re.search(
                        r"(?:全文件|文件中|文件内|源码中|源码内|不读|未读|不引用|未引用)\s*$", before)) \
                        or bool(re.match(r"\s*[（(]?\s*0\s*引用", after))
                    seg_start = max(line.rfind(c, 0, s) for c in "|；。") + 1
                    near_refs = [(lo, hi) for pos, lo, hi, rsrc in line_refs
                                 if rsrc is src and seg_start <= pos < s
                                 and 1 <= lo <= hi <= len(src.lines)]
                    if not file_scope and near_refs:
                        lo, hi = near_refs[-1]
                        scope_text = src.interval_text(lo, hi)
                        if _norm_code(tok_clean) in _norm_code(scope_text) or (
                                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", core)
                                and re.search(rf"\b{re.escape(core.split('.')[-1])}\b", scope_text)):
                            emit(hard, label, lineno,
                                 f"否定声称与源码相反：声称 {src.path.name} L{lo}"
                                 + (f"-{hi}" if hi != lo else "")
                                 + f" 无 `{tok_clean}`，实际存在")
                        prev_token_end = e
                        continue
                    if _DATA_FILE_RE.match(tok_clean):
                        if Path(tok_clean).name in src.text:
                            emit(hard, label, lineno,
                                 f"否定声称与源码相反：声称 {src.path.name} 无 `{tok_clean}`，"
                                 f"实际含 {Path(tok_clean).name}")
                    elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", core) and len(core) >= 2:
                        if src.has_ident(core.split(".")[-1]):
                            emit(hard, label, lineno,
                                 f"否定声称与源码相反：声称 {src.path.name} 无 `{tok_clean}`，实际存在")
                    elif _norm_code(tok_clean) and _norm_code(tok_clean) in src.norm:
                        emit(hard, label, lineno,
                             f"否定声称与源码相反：声称 {src.path.name} 无 `{tok_clean}`，实际存在")
                    prev_token_end = e
                    continue

                src = owner(s)
                attr = re.match(r"\s*[（(]\s*`([^`]+\.py)(?::\d+(?:-\d+)?)?`", line[e:e + 80])
                if attr:
                    for cs, _ce, ct, csrc in cited_src:
                        if ct.split(":")[0] == attr.group(1) and csrc is not None:
                            src = csrc
                _check_citation_token(tok_clean, src, label, lineno, emit, hard, warns,
                                      stems=stems, n_subjects=len(subject_src),
                                      index=index, repo_root=repo_root, load=load)
                prev_token_end = e

            # ---- 行号区间与紧邻标识符配对（在文件内但不在区间±10行=警告）----
            interval_warned: set[str] = set()
            for m in _LINE_REF_RE.finditer(line):
                lo = int(m.group(1))
                hi = int(m.group(2)) if m.group(2) else lo
                src = owner(m.start())
                if lo < 1 or hi > len(src.lines) or hi < lo:
                    continue
                # 配对 token：行号后首个反引号 token（间隔≤24字、无分句符），
                # 或行号前紧邻 token（`foo` L10 / `foo`（L10）形式）
                paired = None
                for s, e, tok in tokens:
                    if (s, e) in cited_spans or (s, e) in negated_spans:
                        continue
                    if m.end() <= s <= m.end() + 24 and not re.search(r"[；。|]", line[m.end():s]):
                        paired = tok
                        break
                    if e <= m.start() and re.fullmatch(r"[\s（(:：]*", line[e:m.start()]):
                        paired = tok
                if paired is None:
                    continue
                core = paired.strip().split("(")[0].strip()
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", core):
                    continue
                if core in _CITATION_STOPWORDS or len(core) < 3 or core in interval_warned:
                    continue
                interval = src.interval_text(max(1, lo - 10), min(len(src.lines), hi + 10))
                if src.has_ident(core) and not re.search(rf"\b{re.escape(core)}\b", interval):
                    interval_warned.add(core)
                    emit(warns, label, lineno,
                         f"`{core}` 在 {src.path.name} 内但不在所引 L{lo}"
                         + (f"-{hi}" if hi != lo else "") + " 区间±10行（行号或归属请核）")

            # ---- 行为关键词（警告档）----
            for kw, traces in _BEHAVIOR_KEYWORDS:
                idx = line.find(kw)
                if idx == -1:
                    continue
                seg_start = max(line.rfind(c, 0, idx) for c in "|；。") + 1
                if re.search(r"(?:无|不|非|未)[^；。|]*$", line[seg_start:idx]):
                    continue  # 行为级否定作用域非文件，不核
                src = owner(idx)
                seg_end = min([x for x in (line.find(c, idx) for c in "|；。") if x != -1]
                              or [len(line)])
                near_refs = [(abs(pos - idx), lo, hi) for pos, lo, hi, rsrc in line_refs
                             if rsrc is src and seg_start <= pos < seg_end
                             and 1 <= lo <= hi <= len(src.lines)]
                if near_refs:
                    _d, lo, hi = min(near_refs)
                    if not any(tr in src.interval_text(max(1, lo - 3),
                                                       min(len(src.lines), hi + 3))
                               for tr in traces):
                        emit(warns, label, lineno,
                             f"行为声称「{kw}」在所引 {src.path.name} L{lo}"
                             + (f"-{hi}" if hi != lo else "") + " 区间无痕迹（请核）")
                elif not any(tr in src.text for tr in traces):
                    emit(warns, label, lineno,
                         f"行为声称「{kw}」在 {src.path.name} 全文无痕迹（请核）")
    return hard, warns


def _check_citation_token(tok: str, src: _SourceFile, label: str, lineno: int,
                          emit, hard: list[str], warns: list[str],
                          stems: set[str] | None = None, n_subjects: int = 1,
                          index: dict | None = None, repo_root: Path | None = None,
                          load=None) -> None:
    """单个正面断言 token 对所引源码核验（分类见文件头口径）。"""
    if "*" in tok or ("{" in tok and "…" not in tok and "..." not in tok
                      and not tok.startswith("import")):
        return  # glob/花括号路径清单非具体断言
    if re.fullmatch(r":\d+(?:-\d+)?", tok):
        return  # 纯行号 token
    if tok.startswith("import {") or tok.startswith("import{"):
        return  # JS/TS import，非所引 .py 内容
    if "→" in tok:
        idents = [i for i in _IDENT_RE.findall(tok)
                  if len(i) >= 3 and i not in _CITATION_STOPWORDS]
        absent = [i for i in idents if not src.has_ident(i)]
        if absent:
            emit(warns, label, lineno,
                 f"流程链 `{tok}` 中 {absent} 未出现在 {src.path.name}（改写请核）")
        return
    if tok.startswith(("http://", "https://")):
        return
    if re.fullmatch(r"[0-9a-f]{7,64}|[0-9a-f]{8}-[0-9a-f-]{27,}", tok):
        return  # MD5/git 指纹，非源码断言
    if re.fullmatch(r"[EAR]\d+[a-z]?|v?\d+(?:\.\d+)+|\d{4}-\d{2}-\d{2}|\d+", tok):
        return  # E/R/A 项号、版本号、日期、纯数字非源码断言
    if tok.endswith((".md", ".txt", ".log", ".patch", ".diff")):
        return  # 证据/文档产物路径，非源码内容断言
    if tok.startswith("/tmp/"):
        return  # 临时快照/产物路径，非源码数据源声称
    if _DATA_FILE_RE.match(tok):
        if Path(tok).name not in src.text:
            emit(hard, label, lineno,
                 f"声称的数据文件不在源码：`{tok}` 的文件名 {Path(tok).name} "
                 f"未出现在 {src.path.name}")
        return
    if "/" in tok:
        # 路径型 token（文件清单/目录/字段列举）非源码内容断言；仅当带扩展名
        # 且文件名不在源码时警告归属。数据文件已在上方硬拦口径处理。
        if re.search(r"\.[A-Za-z0-9]+$", tok) and Path(tok).name not in src.text:
            emit(warns, label, lineno,
                 f"所引路径 `{tok}` 文件名未出现在 {src.path.name}（请核归属）")
        return
    if tok.endswith("/") or tok in (".", ".."):
        return
    if re.fullmatch(r"--[A-Za-z0-9][\w-]*", tok):
        if tok not in src.text:
            emit(warns, label, lineno,
                 f"声称的命令行参数 `{tok}` 未出现在 {src.path.name}"
                 "（可能是外部工具参数，请核归属）")
        return
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok):
        if len(tok) < 2 or tok in _CITATION_STOPWORDS:
            return
        if tok in (stems or set()):
            return  # 模块名引用（如 `evidence_precheck`、`sldev069_panel_screen`）
        if not src.has_ident(tok):
            if tok.endswith("_"):
                emit(warns, label, lineno,
                     f"前缀片段 `{tok}` 未出现在 {src.path.name}（请核）")
            elif src.has_ident_alt(tok):
                emit(warns, label, lineno,
                     f"标识符 `{tok}` 不在主树 {src.path.name}，仅在 worktree 版本"
                     "（patch 未入主树口径，请核）")
            elif re.fullmatch(r"[a-z]+", tok):
                emit(warns, label, lineno,
                     f"词 `{tok}` 未出现在 {src.path.name}（可能是标签/通用词，请核归属）")
            elif n_subjects >= 3:
                emit(warns, label, lineno,
                     f"标识符 `{tok}` 未出现在 {src.path.name}"
                     "（本行多主体文件，归属可能在其它所引文件，请核）")
            else:
                emit(hard, label, lineno,
                     f"标识符在所引源码缺席：`{tok}` 未出现在 {src.path.name}")
        return
    if re.fullmatch(r"[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)+", tok):
        if tok.rsplit(".", 1)[-1] in ("tsx", "jsx", "ts", "js", "vue", "css", "html"):
            return  # 前端文件名，非 .py 内容
        if _norm_code(tok) in src.norm:
            return
        last = tok.split(".")[-1]
        if src.has_ident(last):
            emit(warns, label, lineno,
                 f"点分引用 `{tok}` 非 {src.path.name} 子串（末段 {last} 存在，部分命中请核）")
        elif src.has_ident_alt(last):
            emit(warns, label, lineno,
                 f"点分引用 `{tok}` 末段 {last} 仅在 worktree 版本 {src.path.name}（请核）")
        else:
            emit(hard, label, lineno,
                 f"标识符在所引源码缺席：`{tok}`（末段 {last}）未出现在 {src.path.name}")
        return
    _cmd = re.match(r"([A-Za-z_]\w*)\s+--", tok)
    if _cmd and _cmd.group(1) in (stems or set()):
        return  # 本仓脚本命令片段（如 `evidence_precheck --role de`）
    if re.match(r"(?:git|grep|pytest|python3?|ls|cat|echo|apply|sed|awk|diff|"
                r"md5sum|sha256sum|sqlite3|curl|find|wc|head|tail|bash|sh|"
                r"systemctl|journalctl|crontab|stat|du|df|ps)\b.*\s", tok):
        return  # shell 命令片段（如 `apply --check`），非源码内容断言
    _mod = re.match(r"([A-Za-z_]\w*)\.", tok)
    if _mod and _mod.group(1) in (stems or set()) and index and load and repo_root:
        hits = index.get(f"{_mod.group(1)}.py", [])
        if hits:
            mod_src = load(sorted(hits, key=lambda h: (len(h.parts), str(h)))[0])
            rest_idents = [i for i in _IDENT_RE.findall(tok.split(".", 1)[1])
                           if len(i) >= 3 and i not in _CITATION_STOPWORDS]
            absent_mod = [i for i in rest_idents if not mod_src.has_ident(i)]
            if absent_mod:
                emit(hard, label, lineno,
                     f"模块引用 `{tok}` 中 {absent_mod} 未出现在 {mod_src.path.name}")
            return
    # 其余为代码片段/改写片段
    idents = [i for i in _IDENT_RE.findall(tok)
              if len(i) >= 3 and i not in _CITATION_STOPWORDS]
    if "…" in tok or "..." in tok:
        absent = [i for i in idents if not src.has_ident(i)]
        if absent:
            emit(warns, label, lineno,
                 f"省略片段 `{tok}` 中标识符 {absent} 未出现在 {src.path.name}（部分命中请核）")
        return
    if re.match(r"(?i)(?:SELECT|INSERT|UPDATE|DELETE|PRAGMA|CREATE|DROP|VACUUM)\b", tok):
        absent = [i for i in idents if not src.has_ident(i)
                  and i.upper() not in ("SELECT", "INSERT", "UPDATE", "DELETE",
                                        "FROM", "WHERE", "AND", "OR", "SET", "VALUES")]
        if absent:
            emit(hard, label, lineno,
                 f"SQL 片段 `{tok}` 中 {absent} 未出现在 {src.path.name}")
        elif _norm_code(tok) not in src.norm and _norm_code(tok.upper()) not in _norm_code(src.text.upper()):
            emit(warns, label, lineno,
                 f"SQL 片段 `{tok}` 为改写非 {src.path.name} 原文子串（部分命中请核）")
        return
    if _CJK_RE.search(tok) and not re.match(r"[A-Za-z_][\w.]*\(", tok):
        # 中文叙述型 token：只核其中 ASCII 标识符
        absent = [i for i in idents if not src.has_ident(i)]
        if absent:
            emit(hard, label, lineno,
                 f"标识符在所引源码缺席：`{tok}` 中 {absent} 未出现在 {src.path.name}")
        return
    if "<" in tok and ">" in tok or "YYYY" in tok or "$" in tok:
        return  # 占位模板非具体断言
    if _norm_code(tok) in src.norm:
        return
    absent = [i for i in idents if not src.has_ident(i)]
    # 示例演算/公式改写（commission_cost(20000)=5.0、alpha_bonf=0.05/m、
    # mode=ro、trial_cells=170）：含数字字面量的等式多为说明而非源码引文
    if re.fullmatch(r"[A-Za-z_][\w.]*\s*(?:>=|<=|==|!=|>|<)\s*[A-Za-z_][\w.]*", tok):
        emit(warns, label, lineno,
             f"公式片段 `{tok}` 非 {src.path.name} 原文子串（改写请核）")
        return
    if re.search(r"[=<>]=?\s*-?\d|\(\s*-?\d", tok) and not re.match(
            r"(?:if|elif|while|for|return)\b", tok):
        emit(warns, label, lineno,
             f"公式/示例片段 `{tok}` 非 {src.path.name} 原文子串（改写请核）")
        return
    if re.match(r"(?:from\s+[\w.]+\s+import|import\s+[\w.]+)\b", tok):
        emit(warns, label, lineno,
             f"import 片段 `{tok}` 未出现在 {src.path.name}（请核归属/是否缺导入）")
        return
    if re.fullmatch(r"[A-Za-z_][\w.]*\(.*\)", tok, re.S) and not _CJK_RE.search(tok):
        func = tok.split("(")[0].split(".")[-1]
        if src.has_ident(func) or func in _CITATION_STOPWORDS:
            emit(warns, label, lineno,
                 f"调用片段 `{tok}` 为示例改写非 {src.path.name} 原文子串（请核）")
            return
    if re.search(r":\s*(?:\[\]|\{\})\s*$", tok) or re.fullmatch(
            r"[A-Za-z_][\w-]*=[A-Za-z0-9_./-]+(?:&[A-Za-z_][\w-]*=[A-Za-z0-9_./-]+)*", tok):
        emit(warns, label, lineno,
             f"配置片段 `{tok}` 未出现在 {src.path.name}（请核归属）")
        return
    if " " in tok and len(tok.split()) >= 4 and not re.search(r"[=<>+*/()\[\]]", tok) \
            and not re.match(r"(?:if|elif|while|for|return|def|class)\b", tok):
        emit(warns, label, lineno,
             f"叙述片段 `{tok}` 非 {src.path.name} 原文（请核）")
        return
    if absent and all(src.has_ident_alt(i) for i in absent):
        emit(warns, label, lineno,
             f"代码片段 `{tok}` 仅在 worktree 版本 {src.path.name}（patch 未入主树口径，请核）")
        return
    if not absent:
        # 标识符全在：同行 token 子序列（is_open!=1 类改写）降警告，否则硬拦
        frag_toks = _fragment_tokens(tok)
        if any(_is_subsequence(frag_toks, _fragment_tokens(ln)) for ln in src.lines):
            emit(warns, label, lineno,
                 f"代码片段 `{tok}` 为改写非 {src.path.name} 原文子串（部分命中请核）")
            return
    emit(hard, label, lineno,
         f"代码片段非源码子串：`{tok}` 未出现在 {src.path.name}"
         + (f"（其中标识符 {absent} 亦缺席）" if absent else ""))


def _apply_citations(hard: list[str], hints: list[str],
                     texts: list[tuple[str, str]], repo_root: Path,
                     citation_mode: str, extra_dirs: list[Path]) -> None:
    """引用机检结果并入 hard/hints；自身异常降级提示，绝不崩 seal。"""
    try:
        c_hard, c_warn = check_source_citations(texts, repo_root, extra_dirs)
    except Exception as e:  # noqa: BLE001  # 机检故障不得阻断 seal 主流程
        hints.append(f"[引用] 源码引用机检异常降级（仅提示，未核）：{e}")
        return
    hints.extend(c_warn)
    if citation_mode == "warn":
        hints.extend(f"[引用·warn] {h}" for h in c_hard)
    else:
        hard.extend(c_hard)


def check_evidence(delivery: Path, repo_root: Path | None = None,
                   outbox_dir: Path | None = None,
                   citation_mode: str = "block") -> tuple[list[str], list[str]]:
    """返回 (硬拦清单, 提示清单)。硬拦非空 = seal 前退回、不进粗评。

    citation_mode=block（默认）：源码引用内容机检硬拦并入硬拦清单；
    warn：引用硬拦降级提示（应急通道，seal 默认不用）。
    """
    repo_root = repo_root or REPO_ROOT
    hard: list[str] = []
    if not delivery.is_file():
        return [f"交付件不存在：{delivery}"], []
    text = delivery.read_text(encoding="utf-8", errors="replace")
    hints = _form_hints(text)

    rows, has_matrix, header_ok = parse_matrix(text)
    extra_dirs = [d for d in (outbox_dir, delivery.parent) if d is not None]
    if not has_matrix:
        hard.append("无 '## Evidence Matrix' 段（证据缺失）")
        _apply_citations(hard, hints, [(delivery.name, text)], repo_root,
                         citation_mode, extra_dirs)
        return hard, hints
    if not header_ok:
        if rows:
            hints.append("[形式·05§十二] Evidence Matrix 七列表头不合规（受理人补齐，不硬拦；E 行已按七列解析）")
        else:
            hard.append("Evidence Matrix 后无合规七列表头且无可解析 E 行（证据缺失）")
            _apply_citations(hard, hints, [(delivery.name, text)], repo_root,
                             citation_mode, extra_dirs)
            return hard, hints

    tags = [r[0] for r in rows]
    for tag in REQUIRED_E:
        if tag not in tags:
            hard.append(f"{tag} 行缺失（E1–E5 逐项须有产物路径）")
    for tag in sorted({t for t in tags if tags.count(t) > 1}):
        hard.append(f"{tag} 行重复出现 {tags.count(tag)} 次")
    hard.extend(_check_generator_marker(text, rows))

    artifact_paths: list[Path] = []
    for tag, cmd, summary, path_raw, mtime_s, size_s, md5_s in rows:
        # 命令：非空、非占位、须是可执行命令而非描述
        if not cmd or PLACEHOLDER_RE.search(cmd.strip("` ")):
            hard.append(f"{tag} 命令为空/占位：{cmd!r}")
        elif not COMMAND_TOKEN_RE.search(cmd):
            hard.append(f"{tag} 命令非可执行命令（疑似文字描述，须贴真实命令）：{cmd!r}")
        # 输出摘要
        if not summary or PLACEHOLDER_RE.search(summary):
            hard.append(f"{tag} 输出摘要为空/占位：{summary!r}")
        elif not GEN_SUMMARY_RE.match(summary):
            hard.append(f"{tag} 输出摘要非生成器格式（须 `[tag] rc=N，Xs，首行：…`，"
                        f"手写摘要禁止 seal）：{summary!r}")
        # 产物路径与实物重算
        artifact: Path | None = None
        if not path_raw or PLACEHOLDER_RE.search(path_raw.strip("` ")):
            hard.append(f"{tag} 产物路径为空/占位：{path_raw!r}")
        else:
            artifact = _resolve_artifact(path_raw, repo_root, outbox_dir, delivery.parent)
            if artifact is None:
                hard.append(f"{tag} 产物实物不存在：{path_raw!r}（按仓库根/outbox/交付件目录均未找到）")
            elif artifact.is_dir():
                hard.append(f"{tag} 产物路径是目录而非文件：{path_raw!r}")
                artifact = None
        if artifact is not None:
            artifact_paths.append(artifact)
            real_size = artifact.stat().st_size
            if not re.fullmatch(r"\d+", size_s) or int(size_s) <= 0:
                hard.append(f"{tag} size 非正整数：{size_s!r}（实物 {real_size}）")
            elif int(size_s) != real_size:
                hard.append(f"{tag} size 与实物不一致：矩阵 {size_s} ≠ 实算 {real_size}（{artifact}）")
            if not re.fullmatch(r"[0-9a-f]{32}", md5_s) or md5_s == "0" * 32:
                hard.append(f"{tag} MD5 非法/全零：{md5_s!r}")
            else:
                real_md5 = _md5_of(artifact)
                if real_md5 != md5_s:
                    hard.append(f"{tag} MD5 与实物不一致：矩阵 {md5_s} ≠ 实算 {real_md5}（{artifact}）")
            try:
                with artifact.open("rb") as _f:
                    _head = _f.read(65536).decode("utf-8", errors="replace")
            except OSError:
                _head = ""
            if not (_head.startswith("$ ") and GEN_ARTIFACT_RC_RE.search(_head)
                    and "--- stdout ---" in _head):
                hard.append(f"{tag} 产物非生成器留痕格式（须 `$ <命令>` + `rc=N` + "
                            f"`--- stdout ---` 全文留痕，手写产物禁止 seal）：{artifact}")
            if re.fullmatch(r"\d+", mtime_s) and int(mtime_s) != int(artifact.stat().st_mtime):
                hints.append(f"{tag} mtime 与实物不一致（矩阵 {mtime_s} ≠ 实物 "
                             f"{int(artifact.stat().st_mtime)}），size/MD5 以重算为准，受理人核是否拷贝触碰")
        # rc 记录：输出摘要或产物文本中至少一处
        rc_vals = [next(g for g in m.groups() if g is not None) for m in RC_RE.finditer(summary)]
        if not rc_vals and artifact is not None and artifact.stat().st_size <= RC_SCAN_MAX_BYTES:
            body = artifact.read_bytes().decode("utf-8", errors="replace")
            rc_vals = [next(g for g in m.groups() if g is not None) for m in RC_RE.finditer(body)]
        if not rc_vals:
            hard.append(f"{tag} 无 rc 记录（输出摘要与产物文本均无 rc=<数字>，验收项须命令+输出+rc）")
        elif any(v != "0" for v in rc_vals) and RC_RE.search(summary):
            hints.append(f"{tag} 输出摘要含 rc≠0（{rc_vals}），受理人核说明/复跑证据（派单模板 §六）")
    # 源码引用内容机检：交付正文 + 矩阵产物文本件（去重、2MB 上限）
    cite_texts: list[tuple[str, str]] = [(delivery.name, text)]
    seen_paths = {delivery.resolve()}
    for art in artifact_paths:
        try:
            rp = art.resolve()
            if rp in seen_paths or art.suffix.lower() not in CITATION_TEXT_EXTS:
                continue
            if art.stat().st_size > CITATION_TEXT_MAX_BYTES:
                hints.append(f"[引用] 产物 {art.name} 超 2MB，引用机检跳过（请拆分证据件）")
                continue
            seen_paths.add(rp)
            cite_texts.append((art.name, art.read_text(encoding="utf-8", errors="replace")))
        except OSError as e:
            hints.append(f"[引用] 产物 {art} 读取失败，引用机检跳过：{e}")
    _apply_citations(hard, hints, cite_texts, repo_root, citation_mode, extra_dirs)
    return hard, hints


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="证据机检前置：seal 前验 Evidence Matrix 逐项产物/size/MD5/rc")
    ap.add_argument("--delivery", default=None, help="交付件 .md 路径")
    ap.add_argument("--outbox-dir", default=None, help="outbox/<单号>.<次数> 目录（产物相对路径解析 + 无 --delivery 时找主交付件）")
    ap.add_argument("--tid", default=None, help="单号（与 --outbox-dir 联用找主交付件）")
    ap.add_argument("--role", default=None, help="角色 dev/qa/de/ar（找主交付件前缀）")
    ap.add_argument("--repo-root", default=str(REPO_ROOT), help="仓库根（产物相对路径基准）")
    ap.add_argument("--citation-mode", choices=("block", "warn"), default="block",
                    help="源码引用机检档位：block=硬拦当场退回（默认）；warn=只提示（应急）")
    ap.add_argument("--citations-only", action="store_true",
                    help="只跑源码引用机检（不验 Evidence Matrix），供单件证据/影子跑")
    ap.add_argument("--scan-file", action="append", default=[],
                    help="--citations-only 时一并扫描的文本件（可重复）")
    args = ap.parse_args(argv)

    outbox_dir = Path(args.outbox_dir) if args.outbox_dir else None
    delivery = Path(args.delivery) if args.delivery else None
    if delivery is None:
        if outbox_dir is None or not args.tid:
            ap.error("须给 --delivery，或 --outbox-dir + --tid")
        prefix = {"qa": "复核报告", "ar": "裁定"}.get(args.role or "", "交付")
        cands = sorted(outbox_dir.glob(f"{prefix}-{args.tid}-*.md"))
        if not cands:
            print(f"[evidence_precheck] 硬拦：{outbox_dir} 下无主交付件 {prefix}-{args.tid}-*.md")
            return 1
        delivery = cands[0]

    if args.citations_only:
        texts = [(delivery.name, delivery.read_text(encoding="utf-8", errors="replace"))]
        for sf in args.scan_file:
            p = Path(sf)
            if p.is_file() and p.stat().st_size <= CITATION_TEXT_MAX_BYTES:
                texts.append((p.name, p.read_text(encoding="utf-8", errors="replace")))
            else:
                print(f"[evidence_precheck] 提示：--scan-file {sf} 不存在或超 2MB，跳过")
        c_hard, c_warn = check_source_citations(
            texts, Path(args.repo_root),
            [d for d in (outbox_dir, delivery.parent) if d is not None])
        for w in c_warn:
            print(f"[evidence_precheck] 引用警告：{w}")
        if c_hard and args.citation_mode == "block":
            print(f"[evidence_precheck] 引用硬拦 {len(c_hard)} 项（{delivery.name}）：")
            for i, item in enumerate(c_hard, 1):
                print(f"  {i}. {item}")
            return 1
        for h in c_hard:
            print(f"[evidence_precheck] 引用提示（warn 档）：{h}")
        print(f"[evidence_precheck] 引用机检放行：{delivery.name}"
              f"（硬拦级 {len(c_hard)} 项、警告 {len(c_warn)} 项，档位 {args.citation_mode}）")
        return 0

    hard, hints = check_evidence(delivery, Path(args.repo_root), outbox_dir,
                                 citation_mode=args.citation_mode)
    for h in hints:
        print(f"[evidence_precheck] 提示：{h}")
    if hard:
        print(f"[evidence_precheck] 硬拦 {len(hard)} 项（{delivery.name}）→ seal 前退回、不进粗评：")
        for i, item in enumerate(hard, 1):
            print(f"  {i}. {item}")
        return 1
    print(f"[evidence_precheck] 放行：{delivery.name} Evidence Matrix 逐项产物/size/MD5/rc 机检通过"
          + (f"（提示 {len(hints)} 项，受理人补齐）" if hints else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
