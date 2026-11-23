"""因子注册表（SL-DEV-009 Phase 1）。

职责：因子的**元数据**单一真相源——schema 校验、版本管理、血缘记录、持久化。
不含任何因子计算逻辑（计算在 src/indicators 与 src/factors/{margin,custom}.py）。

设计要点
--------
1. **纯状态层**：本模块只读写元数据，不碰行情数据、不 import 指标实现（避免循环依赖）。
2. **版本自增**：`update(..., bump="patch"|"minor"|"major")` 按语义化版本自增；
   状态流转（见 lifecycle.py）也会记血缘但不擅自改版本号。
3. **血缘**：`FactorMeta.lineage` 保留父因子与最近变更记录（截断到最近 50 条），
   完整审计流水在 `factor_lineage` 表（append-only，不删不改）。
4. **持久化**：SQLite（`data/factor_registry/factor_registry.sqlite`），与生产库物理隔离；
   `FactorRegistry(":memory:")` 用于单测。

边界：不写生产库、不做 gate 判定、不写验证结论。
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB = os.path.join(ROOT, "data", "factor_registry", "factor_registry.sqlite")

CATEGORIES = ("price", "volume", "fundamental", "technical", "margin", "alternative")
STATUSES = ("draft", "verified", "production", "deprecated")
GATE_STATUSES = ("not_evaluated", "pending", "passed", "failed", "blocked")

_FACTOR_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,63}$")
_SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_LINEAGE_KEEP = 50  # meta.lineage["changes"] 最多保留条数（审计全量在 factor_lineage 表）


class FactorMetaError(ValueError):
    """元数据不合法。"""


class FactorExistsError(ValueError):
    """factor_id 已存在。"""


class FactorNotFoundError(KeyError):
    """factor_id 不存在。"""


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def parse_version(v: str) -> tuple:
    m = _SEMVER_RE.match(str(v or "").strip())
    if not m:
        raise FactorMetaError(f"version 必须为语义化版本 major.minor.patch，收到 {v!r}")
    return tuple(int(x) for x in m.groups())


def bump_version(version: str, part: str = "patch") -> str:
    major, minor, patch = parse_version(version)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise FactorMetaError(f"bump 只支持 major/minor/patch，收到 {part!r}")


class FactorMeta:
    """因子元数据（派单 §3.1 最小字段集）。"""

    __slots__ = (
        "factor_id", "name", "category", "formula", "params", "dependencies",
        "version", "status", "author", "created_at", "updated_at",
        "lineage", "metrics", "gate_status",
    )

    def __init__(self, factor_id, name, category, formula, *, params=None,
                 dependencies=None, version="0.1.0", status="draft",
                 author="unknown", created_at=None, updated_at=None,
                 lineage=None, metrics=None, gate_status="not_evaluated"):
        self.factor_id = factor_id
        self.name = name
        self.category = category
        self.formula = formula
        # 不做隐式强制转换：错误类型必须由 validate() 显式拒绝
        # （历史缺陷：dict(params) 会把 ["a"] 抛成 ValueError、list("close") 会把字符串拆成字符）
        self.params = {} if params is None else params
        self.dependencies = [] if dependencies is None else dependencies
        self.version = version
        self.status = status
        self.author = author
        self.created_at = created_at or _now()
        self.updated_at = updated_at or self.created_at
        self.lineage = {"parents": [], "changes": []} if lineage is None else lineage
        self.metrics = {} if metrics is None else metrics
        self.gate_status = gate_status

    # ---------------- 校验 ----------------
    def validate(self):
        if not _FACTOR_ID_RE.match(str(self.factor_id or "")):
            raise FactorMetaError(
                f"factor_id 须匹配 ^[A-Za-z][A-Za-z0-9_]{{1,63}}$，收到 {self.factor_id!r}")
        if not str(self.name or "").strip():
            raise FactorMetaError("name 不能为空")
        if self.category not in CATEGORIES:
            raise FactorMetaError(f"category 须为 {CATEGORIES} 之一，收到 {self.category!r}")
        if not str(self.formula or "").strip():
            raise FactorMetaError("formula 不能为空（口径必须可追溯，不接受空描述）")
        if not isinstance(self.params, dict):
            raise FactorMetaError("params 必须为 dict")
        if not isinstance(self.dependencies, (list, tuple)):
            raise FactorMetaError("dependencies 必须为 list")
        if any(not isinstance(d, str) for d in self.dependencies):
            raise FactorMetaError("dependencies 元素必须为字符串")
        parse_version(self.version)
        if self.status not in STATUSES:
            raise FactorMetaError(f"status 须为 {STATUSES} 之一，收到 {self.status!r}")
        if self.gate_status not in GATE_STATUSES:
            raise FactorMetaError(
                f"gate_status 须为 {GATE_STATUSES} 之一，收到 {self.gate_status!r}")
        if not isinstance(self.metrics, dict):
            raise FactorMetaError("metrics 必须为 dict")
        if not isinstance(self.lineage, dict):
            raise FactorMetaError("lineage 必须为 dict")
        self.lineage.setdefault("parents", [])
        self.lineage.setdefault("changes", [])
        return self

    # ---------------- 序列化 ----------------
    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    @classmethod
    def from_dict(cls, d):
        known = {k: d[k] for k in cls.__slots__ if k in d}
        missing = [k for k in ("factor_id", "name", "category", "formula") if k not in known]
        if missing:
            raise FactorMetaError(f"元数据缺字段：{missing}")
        return cls(**known)

    def __repr__(self):
        return (f"FactorMeta({self.factor_id!r}, v{self.version}, "
                f"status={self.status!r}, category={self.category!r})")


_SCHEMA = """
CREATE TABLE IF NOT EXISTS factor_meta (
    factor_id  TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    version    TEXT NOT NULL,
    status     TEXT NOT NULL,
    payload    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS factor_lineage (
    seq          INTEGER PRIMARY KEY AUTOINCREMENT,
    factor_id    TEXT NOT NULL,
    ts           TEXT NOT NULL,
    action       TEXT NOT NULL,
    from_version TEXT,
    to_version   TEXT,
    actor        TEXT,
    detail       TEXT
);
CREATE INDEX IF NOT EXISTS idx_lineage_factor ON factor_lineage(factor_id, seq);
"""


class FactorRegistry:
    """因子注册表。纯元数据 CRUD + 版本 + 血缘。"""

    def __init__(self, path=DEFAULT_DB, *, readonly=False):
        self.path = path
        self.readonly = bool(readonly)
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        if not self.readonly:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    # ---------------- 连接 ----------------
    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def _require_writable(self):
        if self.readonly:
            raise PermissionError("注册表以只读方式打开，禁止写入")

    # ---------------- 写 ----------------
    def register(self, meta, *, actor="system"):
        """新增因子。factor_id 重复抛 FactorExistsError（不静默覆盖）。"""
        self._require_writable()
        if not isinstance(meta, FactorMeta):
            meta = FactorMeta.from_dict(meta)
        meta.validate()
        if self.get(meta.factor_id) is not None:
            raise FactorExistsError(f"factor_id 已存在：{meta.factor_id}")
        meta.created_at = meta.created_at or _now()
        meta.updated_at = meta.updated_at or meta.created_at
        self._write(meta)
        self.add_event(meta.factor_id, "register", None, meta.version, actor,
                       {"category": meta.category, "status": meta.status})
        return meta

    def update(self, factor_id, changes, *, bump="patch", actor="system", reason=""):
        """更新元数据并（默认）自增 patch 版本；变更写入血缘。

        changes 只允许改元数据字段，不允许改 factor_id。
        """
        self._require_writable()
        cur = self.get(factor_id)
        if cur is None:
            raise FactorNotFoundError(f"factor_id 不存在：{factor_id}")
        if "factor_id" in changes:
            raise FactorMetaError("factor_id 不可修改（身份字段）")
        before = cur.version
        if bump not in (None, "none"):
            if bump == "auto":
                # 口径变更（formula/params/dependencies）→ minor；其余 → patch
                structural = any(k in changes for k in ("formula", "params", "dependencies"))
                bump = "minor" if structural else "patch"
            changes = dict(changes)
            changes["version"] = bump_version(before, bump)

        for k, v in changes.items():
            if k not in FactorMeta.__slots__:
                raise FactorMetaError(f"未知字段：{k}")
            setattr(cur, k, v)
        cur.updated_at = _now()
        cur.validate()

        entry = {"ts": cur.updated_at, "from": before, "to": cur.version,
                 "fields": sorted(changes.keys()), "actor": actor, "reason": reason}
        changes_log = list(cur.lineage.get("changes", []))
        changes_log.append(entry)
        cur.lineage["changes"] = changes_log[-_LINEAGE_KEEP:]

        self._write(cur)
        self.add_event(factor_id, "update", before, cur.version, actor,
                       {"fields": entry["fields"], "reason": reason})
        return cur

    def delete(self, factor_id, *, hard=False, actor="system"):
        """默认软删除（置 deprecated 保留血缘）；hard=True 物理删除。"""
        self._require_writable()
        cur = self.get(factor_id)
        if cur is None:
            raise FactorNotFoundError(f"factor_id 不存在：{factor_id}")
        if hard:
            self._conn.execute("DELETE FROM factor_meta WHERE factor_id=?", (factor_id,))
            self._conn.commit()
            self.add_event(factor_id, "hard_delete", cur.version, None, actor, {})
        else:
            self.update(factor_id, {"status": "deprecated"}, bump="patch",
                        actor=actor, reason="soft delete")
        return True

    def set_metrics(self, factor_id, metrics, *, actor="system", reason="metrics update"):
        """写入指标快照（IC/IR/换手等）。不改版本号（指标是观测值，不是口径）。"""
        return self.update(factor_id, {"metrics": dict(metrics)}, bump=None,
                           actor=actor, reason=reason)

    def set_gate_status(self, factor_id, gate_status, *, actor="system", reason=""):
        if gate_status not in GATE_STATUSES:
            raise FactorMetaError(f"gate_status 非法：{gate_status!r}")
        return self.update(factor_id, {"gate_status": gate_status}, bump=None,
                           actor=actor, reason=reason)

    def _write(self, meta):
        self._conn.execute(
            """INSERT INTO factor_meta(factor_id,name,category,version,status,payload,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)
               ON CONFLICT(factor_id) DO UPDATE SET
                 name=excluded.name, category=excluded.category, version=excluded.version,
                 status=excluded.status, payload=excluded.payload, updated_at=excluded.updated_at""",
            (meta.factor_id, meta.name, meta.category, meta.version, meta.status,
             json.dumps(meta.to_dict(), ensure_ascii=False, sort_keys=True),
             meta.created_at, meta.updated_at),
        )
        self._conn.commit()

    def add_event(self, factor_id, action, from_version, to_version, actor, detail):
        self._require_writable()
        self._conn.execute(
            """INSERT INTO factor_lineage(factor_id,ts,action,from_version,to_version,actor,detail)
               VALUES(?,?,?,?,?,?,?)""",
            (factor_id, _now(), action, from_version, to_version, actor,
             json.dumps(detail or {}, ensure_ascii=False)),
        )
        self._conn.commit()

    # ---------------- 读 ----------------
    def get(self, factor_id):
        row = self._conn.execute(
            "SELECT payload FROM factor_meta WHERE factor_id=?", (factor_id,)).fetchone()
        if row is None:
            return None
        return FactorMeta.from_dict(json.loads(row["payload"]))

    def list(self, *, category=None, status=None, limit=None):
        sql, args = "SELECT payload FROM factor_meta WHERE 1=1", []
        if category:
            sql += " AND category=?"
            args.append(category)
        if status:
            sql += " AND status=?"
            args.append(status)
        sql += " ORDER BY factor_id"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [FactorMeta.from_dict(json.loads(r["payload"]))
                for r in self._conn.execute(sql, args)]

    def __contains__(self, factor_id):
        return self.get(factor_id) is not None

    def __len__(self):
        return self._conn.execute("SELECT COUNT(*) c FROM factor_meta").fetchone()["c"]

    def lineage_events(self, factor_id=None, limit=None):
        sql = "SELECT * FROM factor_lineage"
        args = []
        if factor_id:
            sql += " WHERE factor_id=?"
            args.append(factor_id)
        sql += " ORDER BY seq"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [dict(r) for r in self._conn.execute(sql, args)]

    def export_json(self, path):
        payload = {
            "generated_at": _now(),
            "count": len(self),
            "factors": [m.to_dict() for m in self.list()],
        }
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return path


# ---------------------------------------------------------------------------
# 内置因子清单（23 个指标因子）：名与 src.indicators.compute_all 输出逐字一致
# ---------------------------------------------------------------------------
_BUILTIN_SPECS = [
    # (factor_id, name, category, formula, params, dependencies)
    ("ma_5", "5 日均线", "technical", "close.rolling(5).mean()", {"window": 5}, ["close"]),
    ("ma_10", "10 日均线", "technical", "close.rolling(10).mean()", {"window": 10}, ["close"]),
    ("ma_20", "20 日均线", "technical", "close.rolling(20).mean()", {"window": 20}, ["close"]),
    ("ma_60", "60 日均线", "technical", "close.rolling(60).mean()", {"window": 60}, ["close"]),
    ("ma_bias_20", "20 日乖离率", "technical", "(close / close.rolling(20).mean() - 1) * 100",
     {"window": 20}, ["close"]),
    ("macd_dif", "MACD DIF", "technical", "EMA(close,12) - EMA(close,26)",
     {"fast": 12, "slow": 26}, ["close"]),
    ("macd_dea", "MACD DEA", "technical", "EMA(macd_dif,9)", {"signal": 9}, ["close"]),
    ("macd_hist", "MACD 柱", "technical", "(macd_dif - macd_dea) * 2",
     {"fast": 12, "slow": 26, "signal": 9}, ["close"]),
    ("rsi_14", "RSI 14", "technical", "100 - 100 / (1 + RS(14))", {"period": 14}, ["close"]),
    ("boll_mid", "布林中轨", "technical", "close.rolling(20).mean()", {"period": 20}, ["close"]),
    ("boll_upper", "布林上轨", "technical", "mid + 2 * std(close,20)",
     {"period": 20, "k": 2}, ["close"]),
    ("boll_lower", "布林下轨", "technical", "mid - 2 * std(close,20)",
     {"period": 20, "k": 2}, ["close"]),
    ("boll_width", "布林带宽", "technical", "(upper - lower) / mid",
     {"period": 20, "k": 2}, ["close"]),
    ("boll_pctb", "布林 %B", "technical", "(close - lower) / (upper - lower)",
     {"period": 20, "k": 2}, ["close"]),
    ("dollar_volume_proxy", "成交额代理（close×volume）", "volume",
     "close * volume", {}, ["close", "volume"]),
    ("amount_ma5", "成交额 5 日均", "volume", "amount.rolling(5).mean()",
     {"window": 5}, ["amount"]),
    ("amount_ratio", "成交额比（/20 日均）", "volume",
     "amount / amount.rolling(20).mean()", {"window": 20}, ["amount"]),
    ("vol_ma5", "成交量 5 日均", "volume", "volume.rolling(5).mean()",
     {"window": 5}, ["volume"]),
    ("vol_ratio", "量比（/20 日均）", "volume", "volume / volume.rolling(20).mean()",
     {"window": 20}, ["volume"]),
    ("flow_proxy", "主力净流入代理", "volume", "close.pct_change() * volume",
     {}, ["close", "volume"]),
    ("limit_up_flag", "涨停标记（≥9.5%）", "alternative",
     "(close.pct_change() >= 0.095).astype(int)", {"threshold": 0.095}, ["close"]),
    ("turnover_anomaly", "换手异动（量比 20 日）", "alternative",
     "volume / volume.rolling(20).mean()", {"window": 20}, ["volume"]),
    ("limit_streak", "连板天数", "alternative",
     "连续满足 close.pct_change() >= 0.095 的天数", {"threshold": 0.095}, ["close"]),
]

MARGIN_FACTORS = ("A3_short_ratio", "A5_buy_turnover", "A6_buy_to_balance", "A7_short_to_mv")


def builtin_metas(author="sl-dev-009"):
    """返回 27 个内置因子的元数据（23 指标 + 4 两融），状态 draft。"""
    metas = []
    for fid, name, cat, formula, params, deps in _BUILTIN_SPECS:
        metas.append(FactorMeta(fid, name, cat, formula, params=params,
                                dependencies=deps, author=author))
    from .margin import MARGIN_SPECS  # 延迟导入：避免与 margin 模块循环
    for spec in MARGIN_SPECS:
        metas.append(FactorMeta(spec["factor_id"], spec["name"], "margin", spec["formula"],
                                params=spec.get("params", {}),
                                dependencies=spec.get("dependencies", []), author=author))
    return metas


def seed_builtin(registry, *, author="sl-dev-009", skip_existing=True):
    """把 27 个内置因子灌入注册表（幂等：已存在则跳过）。返回 (新增, 跳过)。"""
    added, skipped = [], []
    for meta in builtin_metas(author=author):
        if registry.get(meta.factor_id) is not None:
            if not skip_existing:
                raise FactorExistsError(f"factor_id 已存在：{meta.factor_id}")
            skipped.append(meta.factor_id)
            continue
        registry.register(meta, actor="seed")
        added.append(meta.factor_id)
    return added, skipped
