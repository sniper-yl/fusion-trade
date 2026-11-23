# -*- coding: utf-8 -*-
"""探测本地 tdx-connector MCP 网关能否 initialize 握手后直连批量取证。"""
import os, json, uuid, sys
import urllib.request

cfg = json.loads(os.environ.get("CODEBUDDY_MCP_CONFIG", "{}"))
t = cfg.get("mcpServers", {}).get("tdx-connector", {})
url = t.get("url")
hdr = t.get("headers", {})
print("gateway:", url)
print("hdr_keys:", list(hdr.keys()))

def post(payload, session_id=None):
    h = {**hdr, "Content-Type": "application/json",
         "Accept": "application/json, text/event-stream"}
    if session_id:
        h["Mcp-Session-Id"] = session_id
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=h)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    r = op.open(req, timeout=30)
    body = r.read().decode("utf-8", "replace")
    sid = r.headers.get("Mcp-Session-Id") or r.headers.get("mcp-session-id")
    return r.status, sid, body

# 1) initialize
init_p = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                     "clientInfo": {"name": "ft-probe", "version": "1"}}}
try:
    st, sid, body = post(init_p)
    print("INIT status=", st, "session=", sid)
    print("INIT body_head=", body[:200].replace("\n", " "))
except Exception as e:
    print("INIT_FAIL", type(e).__name__, e)
    sys.exit(1)

if not sid:
    print("NO_SESSION_ID returned; gateway may be stateless - try tools/call without session")
    sid_test = None
else:
    sid_test = sid

# 2) initialized notification (required by MCP spec)
try:
    notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    st2, _, body2 = post(notif, sid_test)
    print("NOTIF status=", st2)
except Exception as e:
    print("NOTIF_FAIL", type(e).__name__, e)

# 3) tools/call
call_p = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
          "params": {"name": "tdx_api_data",
                     "arguments": {"entry": "TdxSharePCCW.tdxf10_gg_jyds",
                                   "fixedTag": "zjlx", "code": "300122"}}}
try:
    st3, _, body3 = post(call_p, sid_test)
    print("CALL status=", st3, "len=", len(body3))
    print("CALL body_head=", body3[:300].replace("\n", " "))
except Exception as e:
    print("CALL_FAIL", type(e).__name__, e)