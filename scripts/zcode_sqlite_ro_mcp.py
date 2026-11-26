#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZCode · SQLite 只读 MCP 服务器（零依赖，stdlib only）
═══════════════════════════════════════════════════════════════════
背景（PM-596 / ZCode 扩展能力配置）：
  本机无 npx/uvx 载体、系统 python 无 mcp 包、venv 为 3.14（mcp SDK 兼容性未验证），
  故自研最小 MCP stdio 服务器，专供只读查询 data/fusiontrader.db。

安全设计（三层）：
  L1 连接层：sqlite3 URI `?mode=ro` —— 物理只读，任何写/DDL 由 SQLite 直接拒绝；
  L2 语句层：白名单动词（SELECT/WITH/EXPLAIN/PRAGMA），多语句分号注入拒绝；
  L3 资源层：row 上限 + busy_timeout + 只暴露配置指定的单一库（无法指向其它库）。

协议：MCP stdio（newline-delimited JSON-RPC 2.0）。
  方法：initialize / notifications/initialized / ping / tools/list / tools/call
工具：query{sql} → {columns, rows(≤max_rows), truncated}
"""
import json
import os
import re
import sqlite3
import sys

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "fusiontrader-sqlite-ro"
SERVER_VERSION = "1.0.0"

# 库路径：默认取仓库根（由启动 cwd 或 ZCODE 项目路径决定），可用环境变量覆盖
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get(
    "FT_MCP_DB",
    os.path.join(_REPO_ROOT, "data", "fusiontrader.db"),
)
if not os.path.isabs(DB_PATH):  # 相对路径一律锚定仓库根，不依赖 cwd
    DB_PATH = os.path.join(_REPO_ROOT, DB_PATH)
MAX_ROWS = int(os.environ.get("FT_MCP_MAX_ROWS", "500"))
BUSY_TIMEOUT_S = 30
QUERY_TIMEOUT_S = float(os.environ.get("FT_MCP_TIMEOUT_S", "60"))  # 超时中断，防全表扫描拖死会话

_READ_ONLY_HEAD = re.compile(r"^\s*(select|with|explain|pragma)\b", re.IGNORECASE)


def _log(msg: str) -> None:
    sys.stderr.write(f"[{SERVER_NAME}] {msg}\n")
    sys.stderr.flush()


def _run_query(sql: str) -> dict:
    """只读执行。mode=ro 物理兜底：SQLite 层拒绝一切写。"""
    s = sql.strip().rstrip(";").strip()
    if not s:
        raise ValueError("空语句")
    if ";" in s:
        raise ValueError("拒绝多语句（分号注入）")
    if not _READ_ONLY_HEAD.match(s):
        raise ValueError("仅允许 SELECT / WITH / EXPLAIN / PRAGMA（只读白名单）")
    uri = f"file:{DB_PATH}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=BUSY_TIMEOUT_S)
    try:
        # 超时中断（墙钟看门狗）：progress handler 数的是 VM step，纯扫表 step 少行多、
        # 拦不住（实测 1426 万行 count 仅 1.9s）→ 独立线程 sleep 后 con.interrupt()。
        import threading
        import time as _t
        _cancelled = []

        def _watchdog():
            _t.sleep(QUERY_TIMEOUT_S)
            try:
                con.interrupt()
                _cancelled.append(True)
            except Exception:
                pass

        wd = threading.Timer(QUERY_TIMEOUT_S, _watchdog)
        wd.daemon = True
        wd.start()
        try:
            cur = con.execute(s)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchmany(MAX_ROWS + 1)
        finally:
            wd.cancel()
        if _cancelled:
            raise TimeoutError(f"查询超墙钟 {QUERY_TIMEOUT_S:.0f}s 已中断（大表请改带索引的点查/LIMIT 查询）")
        truncated = len(rows) > MAX_ROWS
        rows = [list(r) for r in rows[: MAX_ROWS]]
        return {"columns": cols, "rows": rows, "truncated": truncated,
                "db": os.path.basename(DB_PATH), "mode": "ro"}
    finally:
        con.close()


def _tools_spec() -> list:
    return [{
        "name": "query",
        "description": (
            "对 fusiontrader.db 执行只读 SQL（SELECT/WITH/EXPLAIN/PRAGMA）。"
            "物理 mode=ro：任何写操作/DDL/多语句一律被拒绝。禁改回滚基线库。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "单条只读 SQL"}},
            "required": ["sql"],
        },
    }]


def _reply(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        out["error"] = {"code": error[0], "message": error[1]}
    else:
        out["result"] = result
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    _log(f"启动；db={DB_PATH} exists={os.path.exists(DB_PATH)}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = req.get("method", "")
        msg_id = req.get("id")

        if method == "initialize":
            _reply(msg_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            })
        elif method.startswith("notifications/"):
            continue  # 通知无回执
        elif method == "ping":
            _reply(msg_id, {})
        elif method == "tools/list":
            _reply(msg_id, {"tools": _tools_spec()})
        elif method == "tools/call":
            params = req.get("params", {}) or {}
            args = params.get("arguments", {}) or {}
            try:
                res = _run_query(str(args.get("sql", "")))
                _reply(msg_id, {"content": [
                    {"type": "text", "text": json.dumps(res, ensure_ascii=False, default=str)}]})
            except Exception as e:  # noqa: BLE001
                _reply(msg_id, {"content": [
                    {"type": "text", "text": f"REJECTED: {e}"}], "isError": True})
        elif method in ("shutdown", "exit"):
            break
        else:
            if msg_id is not None:
                _reply(msg_id, error=(-32601, f"method not found: {method}"))


if __name__ == "__main__":
    main()