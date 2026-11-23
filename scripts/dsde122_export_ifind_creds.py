# -*- coding: utf-8 -*-
"""DS-DE-122 凭证导出 · iFinD 独立进程凭证生成（会话内人工执行一次）
在 ifind-mcp 已连接的 WorkBuddy 会话中运行：从 CODEBUDDY_MCP_CONFIG（会话级 Process 变量）
导出 ifind-mcp server 的 url+headers 到 config/ifind_connector.json（.gitignore 已保护）。

用法（会话内 Bash）：
  python scripts/dsde122_export_ifind_creds.py [--force]
产出：config/ifind_connector.json（type/url/headers/source_server/tool/note）
纪律：凭证值不落日志；与 neodata_connector.json 同型（DS-DE-113 范式 V4）。
"""
import json, os, sys
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
OUT = ROOT / "config" / "ifind_connector.json"
SERVER_KEY = "ifind-mcp"

def main():
    force = "--force" in sys.argv
    if OUT.exists() and not force and "0" in ["--force" in sys.argv] and not any(a == "--force" for a in sys.argv):
        print(f"skip: {OUT} 已存在（用 --force 覆盖）")
        return 0
    env = os.environ.get("CODEBUDDY_MCP_CONFIG")
    if not env:
        print("FATAL: 会话内无 CODEBUDDY_MCP_CONFIG 环境变量——须在本机 WorkBuddy 会话（ifind-mcp 已连接）中运行")
        return 2
    cfg = json.loads(env)
    servers = cfg.get("mcpServers", {})
    entry = None
    for k, v in servers.items():
        if SERVER_KEY in k.lower() or "ifind" in k.lower():
            entry = (k, v)
            break
    if entry is None:
        # 找 http/url 型 server 中 description/name 含 ifind 的
        for k, v in servers.items():
            blob = json.dumps(v, ensure_ascii=False).lower()
            if "ifind" in blob:
                entry = (k, v)
                break
    if entry is None:
        print(f"FATAL: CODEBUDDY_MCP_CONFIG 未找到 {SERVER_KEY} server；现有 keys: {list(servers.keys())}")
        return 2
    key, v = entry
    url = v.get("url") or (v.get("mcp") or {}).get("url")
    headers = v.get("headers", {})
    if not url or not headers.get("Authorization"):
        print(f"FATAL: {key} 缺 url 或 headers.Authorization：{json.dumps(v, ensure_ascii=False)[:300]}")
        return 2
    out = {
        "type": "http",
        "url": url,
        "headers": {k: v2 for k, v2 in headers.items() if k in ("Authorization", "X-WorkBuddy-MCP-Context", "X-Session-Id") and v2},
        "note": "ifind-mcp（同花顺 iFinD）独立进程凭证，DS-DE-122 专用；只被 scripts/dsde122_monthly_spotcheck.py 引用。凭证值不落日志；.gitignore 保护。",
        "source_server": key,
        "tool": "get_security_indicators",
        "exported_from": "CODEBUDDY_MCP_CONFIG（会话级，仅导出当次快照；ifind-mcp 重连后凭证可能失效，届时重新本脚本导出）",
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK 写入 {OUT}（url host={url.split('/')[2]}，Authorization 前缀={out['headers'].get('Authorization','')[:12]}…）")
    return 0

if __name__ == "__main__":
    sys.exit(main())
