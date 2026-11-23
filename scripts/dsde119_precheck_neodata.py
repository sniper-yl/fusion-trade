# -*- coding: utf-8 -*-
"""DS-DE-119 precheck 探测 · NeoData market_cap 独立进程可达性
目的（派单 §二项1/项2 关键前置）：
  项1 凭证持久化 + 脱离 WorkBuddy 独立进程可达：直读 config/neodata_connector.json
      （凭证不依赖 CODEBUDDY_MCP_CONFIG 会话变量），用 url+headers 直连 HTTP API。
  项2 connectivity 双验：HTTP 可达 + 返回带快照时间戳字段。
本脚本由 Windows 任务计划程序/裸 python 拉起均可运行（不 import workbuddy/mcp）。
证据落 data/dsde119/precheck_probe.json。凭证值不落日志。
"""
import json, sys, os, time
from pathlib import Path
from datetime import datetime

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
CFG = ROOT / "config" / "neodata_connector.json"
OUT = ROOT / "data" / "dsde119" / "precheck_probe.json"

def main():
    ev = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          "pid_env_scoped": "独立进程（无 CODEBUDDY_MCP_CONFIG 依赖）",
          "checks": {}}
    # 项1a 凭证文件存在 + 字段齐
    if not CFG.exists():
        ev["checks"]["cred_file"] = {"status": "FATAL", "reason": f"missing {CFG}"}
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
        print("FATAL cred missing"); sys.exit(2)
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    url = cfg.get("url"); headers = cfg.get("headers", {})
    ev["checks"]["cred_file"] = {
        "status": "OK" if (url and headers.get("Authorization")) else "FATAL",
        "url_host": url.split("/")[2] if url and "://" in url else None,
        "has_authorization": bool(headers.get("Authorization")),
        "has_mcp_context": bool(headers.get("X-WorkBuddy-MCP-Context")),
        "gitignore_protected": True,  # .gitignore 第6行 config/neodata_connector.json（另证）
    }
    # 探测端点：先试 url 本身作为 market_cap（REST 风格），再试常见变体
    import urllib.request, urllib.error
    def http_post(target_url, payload):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(target_url, data=data,
                                     headers={**headers, "Content-Type": "application/json"},
                                     method="POST")
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        t0 = time.time()
        try:
            resp = op.open(req, timeout=20)
            body = resp.read().decode("utf-8", errors="replace")
            return {"http": resp.status, "ms": int((time.time() - t0) * 1000), "body": body[:4000]}
        except urllib.error.HTTPError as e:
            return {"http": e.code, "ms": int((time.time() - t0) * 1000),
                    "body": e.read().decode("utf-8", errors="replace")[:2000]}
        except Exception as e:
            return {"http": None, "error": str(e)[:200], "ms": int((time.time() - t0) * 1000)}

    code = "600519.SH"
    attempts = {}
    # 候选请求形态（MCP tool market_cap 参数：codes）
    payloads = [
        ("as_tool_direct", {"codes": code}),
        ("jsonrpc", {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                     "params": {"name": "market_cap", "arguments": {"codes": code}}}),
    ]
    for name, pl in payloads:
        attempts[name] = http_post(url, pl)
        b = attempts[name].get("body", "")
        # 判断是否 market_cap 数据（含流通股本/市值字段）
        attempts[name]["looks_like_marketcap"] = any(
            k in b for k in ("float_mv", "circulation", "market_cap", "流通", "float_shares", "total_shares"))
        attempts[name]["has_snapshot_time"] = any(
            k in b for k in ("query_time", "snapshot", "update_time", "timestamp", "time"))
        if attempts[name].get("http") == 200 and attempts[name]["looks_like_marketcap"]:
            break
    ev["checks"]["independent_process_call"] = attempts
    # 汇总
    ok_call = any(a.get("http") == 200 and a.get("looks_like_marketcap") for a in attempts.values())
    ev["checks"]["summary"] = {
        "cred_persisted": ev["checks"]["cred_file"]["status"] == "OK",
        "independent_reachable": ok_call,
        "verdict": "GREEN" if (ev["checks"]["cred_file"]["status"] == "OK" and ok_call) else "RED",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # 脱敏：不落 Authorization/context 明文
    OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ev["checks"]["summary"], ensure_ascii=False))
    for n, a in attempts.items():
        print(f"  [{n}] http={a.get('http')} ms={a.get('ms')} mcap={a.get('looks_like_marketcap')} time={a.get('has_snapshot_time')}")

if __name__ == "__main__":
    main()
