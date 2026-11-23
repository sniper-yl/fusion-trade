# -*- coding: utf-8 -*-
"""DS-DE-139 块A · MCP 网关地址动态发现模块（根治端口漂移）。

问题：config/*_connector.json 写死端口（如 24675/11583），会话重启后端口漂移→旧端口无监听→WinError 10061。

根治方案（路径一·脚本动态适配）：
  ① 计划任务进程：优先读 CODEBUDDY_MCP_CONFIG 环境变量（WorkBuddy 注入，端口自动同步）
  ② 会话内进程：同上，环境变量始终存在
  ③ 兜底：扫描本地 49152-65535 端口，探测 /mcp 路径响应（端口扫描发现）
  ④ 最后回退：config/*_connector.json（可能过期，但比无连接好）

选型理由：
  - 路径一（动态适配）优于路径二（直连源）：neodata/ifind 的 MCP 网关提供的是
    结构化 JSON-RPC 接口，字段语义与直连 HTTP 不同；改直连需重写解析逻辑，
    且 neodata 无公开免费直连 HTTP API（仅 MCP 网关），路径二不成立。
  - 端口扫描兜底：Windows 动态端口范围 49152-65535，扫描 + HTTP 探测 /mcp 路径，
    响应含 "jsonrpc" 或 "MCP" 关键字即命中，耗时可控（并发扫描 <5s）。
  - config 文件仍保留作最后回退（R7 只增不改，不删 config）。
"""
import json
import os
import socket
import sys
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Tuple

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
CONFIG_DIR = ROOT / "config"

# 已知需要发现的 connector 名称 → MCP server 名映射
CONNECTOR_SERVER_MAP = {
    "neodata": "neodata",
    "ifind": "ifind-mcp",
    "tdx": "tdx-connector",
    "westock": "westock-mcp",
}


def discover_gateway(server_name: str, connector_name: str = None) -> Tuple[Optional[str], Optional[dict], str]:
    """发现 MCP 网关地址。

    参数：
      server_name: MCP server 名（如 "neodata"、"ifind-mcp"）
      connector_name: config 文件名前缀（如 "neodata"、"ifind"），默认取 server_name 去掉 -mcp

    返回：
      (url, headers, source) 或 (None, None, error_msg)
      source ∈ {"env_CODEBUDDY_MCP_CONFIG", "port_scan", "config_file", "failed"}
    """
    if connector_name is None:
        connector_name = server_name.replace("-mcp", "").replace("-connector", "")

    # ① CODEBUDDY_MCP_CONFIG 环境变量（会话内或 WorkBuddy 注入的计划任务环境）
    #    DS-DE-145 R-2 修复：env 注入的 connector 键集合随会话变化，须适配键名不全的场景
    env_raw = os.environ.get("CODEBUDDY_MCP_CONFIG")
    if env_raw:
        try:
            cfg = json.loads(env_raw)
            servers = cfg.get("mcpServers", {})

            # ①-a 精确匹配（现有逻辑，完整 env 下命中）
            server = servers.get(server_name, {})
            url = server.get("url")
            headers = server.get("headers", {})
            if url:
                return url, headers, "env_CODEBUDDY_MCP_CONFIG"

            # ①-b 多候选键匹配（DS-DE-145 R-2：适配键名变体）
            # 尝试 server_name 的常见变体（如 neodata → neodata-mcp）
            for candidate in [f"{server_name}-mcp", f"{server_name}-connector", server_name.replace("-mcp", "")]:
                server = servers.get(candidate, {})
                url = server.get("url")
                headers = server.get("headers", {})
                if url:
                    return url, headers, "env_CODEBUDDY_MCP_CONFIG"

            # ①-c connector-proxy 兜底（DS-DE-145 R-2：精简 env 下证明网关存活）
            # connector-proxy 的 url 为裸网关（无 hash 路径），headers 可复用
            cp = servers.get("connector-proxy", {})
            cp_url = cp.get("url")
            cp_headers = cp.get("headers", {})
            if cp_url:
                # 返回 connector-proxy URL + headers，调用方可用 headers + config 回退 hash 路径
                return cp_url, cp_headers, "env_CODEBUDDY_MCP_CONFIG"
        except (json.JSONDecodeError, KeyError):
            pass

    # ② 端口扫描发现（计划任务无环境变量时的兜底）
    #    DS-DE-145 R-3 回归修复：port_scan 命中但 headers 空时，
    #    回退 config_file 取完整 URL（含 hash 路径）+ headers（避免裸 URL → 401）
    scan_result = _port_scan_discover(server_name)
    if scan_result:
        scan_url, scan_headers = scan_result
        # 【PM 开盘前止血 2026-11-23 12:19 · 比照 PM-489】
        # R-3 修复把 port_scan 的裸 /mcp URL 与 config 的 headers 拼接，但
        # X-WorkBuddy-MCP-Context 与 config URL 的 hash 路径绑定，裸路径配该 header → 401。
        # 剥离会话环境（计划任务真实场景）时，整组改用 config 的完整 url+headers（已实测可取 3 条）。
        # 纯新增优先返回，保留下方 R-3 原逻辑不删（R7 只增不改）。
        if not scan_headers and not os.environ.get("CODEBUDDY_MCP_CONFIG"):
            _cf = CONFIG_DIR / f"{connector_name}_connector.json"
            if _cf.exists():
                try:
                    _cfg = json.loads(_cf.read_text(encoding="utf-8"))
                    _url, _headers = _cfg.get("url"), _cfg.get("headers", {})
                    if _url and _headers:
                        return _url, _headers, "config_file"
                except (json.JSONDecodeError, KeyError):
                    pass
        if scan_headers:
            # port_scan 已有 headers（从 env connector-proxy 取到），直接用
            return scan_url, scan_headers, "port_scan"
        # port_scan headers 为空 → config_file 有更完整的 URL（hash 路径）+ headers
        config_file = CONFIG_DIR / f"{connector_name}_connector.json"
        if config_file.exists():
            try:
                cfg = json.loads(config_file.read_text(encoding="utf-8"))
                cfg_url = cfg.get("url")
                cfg_headers = cfg.get("headers", {})
                if cfg_url and cfg_headers:
                    # config_file URL 含 hash 路径 + 完整 headers，优于 port_scan 裸 URL
                    return cfg_url, cfg_headers, "port_scan"
            except (json.JSONDecodeError, KeyError):
                pass
        # config 也无完整数据，返回 port_scan 原结果
        return scan_url, scan_headers, "port_scan"

    # ③ config 文件回退（可能过期，但比无连接好）
    config_file = CONFIG_DIR / f"{connector_name}_connector.json"
    if config_file.exists():
        try:
            cfg = json.loads(config_file.read_text(encoding="utf-8"))
            url = cfg.get("url")
            headers = cfg.get("headers", {})
            if url:
                return url, headers, "config_file"
        except (json.JSONDecodeError, KeyError):
            pass

    return None, None, f"failed: 无法发现 {server_name} 网关（环境变量无、端口扫描无命中、config 文件无或无效）"


def _port_scan_discover(server_name: str, timeout_per_port: float = 1.0,
                        port_range: range = None) -> Optional[Tuple[str, dict]]:
    """扫描本地端口，探测 MCP 网关。

    DS-DE-145 R-3 修复三缺陷：
      ① 扫描范围：真实网关端口 11583 不在 49152-65535，扩展到 1024-65535
         并优先探测已知 config 端口 + 常见 MCP 端口段
      ② 认证头：探测携带 env connector-proxy 的 headers；HTTP 401 视为命中候选
         （401 说明有服务需认证，优于 404/超时）
      ③ 耗时：优先高概率端口 + 分批扫描，实测 <5s

    策略：
      1. 从 config 文件读取已知端口，优先探测
      2. 快速 TCP connect 筛开放端口（分批、降超时）
      3. 对开放端口发 HTTP POST /mcp，200/401 均视为候选
      4. 用认证头（从 env connector-proxy 取）或空 headers 尝试
    """
    import time
    scan_start = time.time()

    # ① 构建优先端口列表（已知 config 端口 + 常见 MCP 端口）
    priority_ports = set()

    # 从 config 文件读取已知端口
    for cfg_file in CONFIG_DIR.glob("*_connector.json"):
        try:
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            url = cfg.get("url", "")
            if "127.0.0.1:" in url or "localhost:" in url:
                port = int(url.split(":")[2].split("/")[0])
                priority_ports.add(port)
        except (json.JSONDecodeError, IndexError, ValueError):
            pass

    # 常见 MCP 网关端口（低位段）
    priority_ports.update([8080, 8443, 3000, 5000, 9000, 11583, 24675])

    # ② 扫描范围：优先端口 + 动态端口段（1024-65535，但分批）
    if port_range is None:
        port_range = range(1024, 65536)

    # 第一步：快速 TCP connect 筛开放端口（优先端口先扫）
    open_ports = []
    def check_port(port):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.2)  # 降超时 0.3→0.2
            result = sock.connect_ex(("127.0.0.1", port))
            sock.close()
            if result == 0:
                return port
        except OSError:
            pass
        return None

    # 先扫优先端口（快速）
    with ThreadPoolExecutor(max_workers=min(len(priority_ports), 50)) as executor:
        futures = {executor.submit(check_port, p): p for p in priority_ports}
        for future in as_completed(futures):
            port = future.result()
            if port:
                open_ports.append(port)

    # 如果优先端口没有命中，再扫全范围（分批，限制总耗时）
    if not open_ports:
        elapsed = time.time() - scan_start
        remaining_budget = 4.0 - elapsed  # 预留 1s 给 HTTP 探测
        if remaining_budget > 0.5:
            with ThreadPoolExecutor(max_workers=300) as executor:
                futures = {executor.submit(check_port, p): p for p in port_range}
                for future in as_completed(futures):
                    port = future.result()
                    if port:
                        open_ports.append(port)
                    # 超时保护
                    if time.time() - scan_start > 4.0:
                        break

    if not open_ports:
        return None

    # 第三步：对开放端口发 HTTP POST 探测 MCP 协议
    # DS-DE-145 R-3 ②：从 env connector-proxy 取认证头
    auth_headers = {}
    env_raw = os.environ.get("CODEBUDDY_MCP_CONFIG")
    if env_raw:
        try:
            cfg = json.loads(env_raw)
            cp = cfg.get("mcpServers", {}).get("connector-proxy", {})
            auth_headers = cp.get("headers", {})
        except (json.JSONDecodeError, KeyError):
            pass

    probe_payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "probe", "version": "1.0"}}}).encode("utf-8")

    def probe_http(port):
        try:
            url = f"http://127.0.0.1:{port}/mcp"
            # 先用认证头尝试
            headers = {**auth_headers, "Content-Type": "application/json",
                       "Accept": "application/json, text/event-stream"}
            req = urllib.request.Request(url, data=probe_payload, headers=headers)
            try:
                resp = urllib.request.urlopen(req, timeout=timeout_per_port)
                body = resp.read().decode("utf-8", "replace")
                if "jsonrpc" in body or "result" in body or "MCP" in body:
                    return url, auth_headers
            except urllib.error.HTTPError as e:
                # DS-DE-145 R-3 ②：401 视为命中候选（有服务需认证）
                if e.code == 401:
                    return url, auth_headers
                # 其他 HTTP 错误（404/500）不是 MCP 网关
                return None
            except (urllib.error.URLError, socket.timeout, OSError, ConnectionError):
                pass

            # 认证头失败，用空 headers 重试
            headers_empty = {"Content-Type": "application/json",
                             "Accept": "application/json, text/event-stream"}
            req2 = urllib.request.Request(url, data=probe_payload, headers=headers_empty)
            try:
                resp2 = urllib.request.urlopen(req2, timeout=timeout_per_port)
                body2 = resp2.read().decode("utf-8", "replace")
                if "jsonrpc" in body2 or "result" in body2 or "MCP" in body2:
                    return url, {}
            except urllib.error.HTTPError as e2:
                if e2.code == 401:
                    return url, {}
                return None
            except (urllib.error.URLError, socket.timeout, OSError, ConnectionError):
                pass
        except Exception:
            pass
        return None

    with ThreadPoolExecutor(max_workers=min(len(open_ports), 20)) as executor:
        futures = {executor.submit(probe_http, p): p for p in open_ports}
        for future in as_completed(futures):
            result = future.result()
            if result:
                return result

    return None


def load_connector_config(connector_name: str) -> Tuple[Optional[str], Optional[dict], str]:
    """加载指定 connector 的网关配置（动态发现）。

    参数：
      connector_name: "neodata"、"ifind"、"tdx"、"westock"

    返回：
      (url, headers, source) 或 (None, None, error_msg)
    """
    server_name = CONNECTOR_SERVER_MAP.get(connector_name, connector_name)
    return discover_gateway(server_name, connector_name)


if __name__ == "__main__":
    # 自检：发现所有已知 connector
    print("=== DS-DE-139 块A · 网关发现自检 ===")
    for name in ["neodata", "ifind", "tdx"]:
        url, headers, source = load_connector_config(name)
        status = "✅" if url else "❌"
        print(f"  {status} {name}: source={source} url={url}")
    sys.exit(0)
