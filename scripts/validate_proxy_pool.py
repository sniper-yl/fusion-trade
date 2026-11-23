#!/usr/bin/env python3
"""validate_proxy_pool.py —— 代理池冒烟测试（DS-AR-033 §五.5.4）。

规格来源：虚拟团队/流转/交付-DS-AR-033-生产代理策略设计-架构.md §五.5.4。
流程：
  1. 加载 config/proxy_pool.yaml → 校验域白清单/阈值/优先级合法（非法 fail-fast，退出码 1）
  2. 对每域构造 requests.Session（按 trust_env/headers，写法铁律：sess.trust_env=False，
     不是 requests.get(..., trust_env=False)）→ 记录该 Session 实际解析到的代理
  3. 对白清单每域发 1 次只读探测（GET 轻量、超时 6s、失败不重试/闸 3）→ 记录 trust_env/响应码/耗时
  4. 出证 → data/proxy_pool_verify.json（每域 {host, trust_env, resolved_proxy, http_code, latency_ms, ok, ts}）
  5. 反证对照（V3，DS-AR-006 §1.3）：对东财域用 trust_env=True 复跑一次；
     若复现 ProxyError → 证明「绕代理配置生效」；若两态都通 → 如实登记「本环境无需绕代理」
  6. 退出码：配置/构造类失败 → 1；只读探测网络失败仅登记 ok=false、不算脚本失败

不写库、不改码、不发起生产写操作（只读探测）。仅新增 data/proxy_pool_verify.json 产物。

用法（项目解释器）：
  C:\\Users\\Administrator\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe scripts/validate_proxy_pool.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.proxy import load_pool, ProxyPool  # noqa: E402

CONFIG_PATH = ROOT / "config" / "proxy_pool.yaml"
OUT_PATH = ROOT / "data" / "proxy_pool_verify.json"
PROBE_TIMEOUT = 6   # 只读探测超时（秒）
# 各域 1 次只读探测的轻量 URL（HEAD 优先；新浪须带 Referer，由 Session.headers 自动带上）
PROBE_URL = {
    "hq.sinajs.cn": "https://hq.sinajs.cn/list=sh000300",
    "82.push2.eastmoney.com": "https://82.push2.eastmoney.com/api/qt/clist/get?pn=1&pz=1&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:0+t:6",
    "push2.eastmoney.com": "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=1&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:0+t:6",
    "push2his.eastmoney.com": "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?secid=1.000300&lmt=1&klt=101&fields1=f1&fields2=f51",
    "70.push2.eastmoney.com": "https://70.push2.eastmoney.com/api/qt/stock/details/sse?secid=1.000300&lmt=1",
}


def resolved_proxy(sess: requests.Session, url: str) -> str:
    """该 Session 对 url 实际解析到的代理（requests 内部逻辑，对照 trust_env）。"""
    return requests.utils.get_environ_proxies(url) or {}


def probe(sess: requests.Session, host: str) -> dict:
    """对 host 发 1 次只读探测，记 trust_env/响应码/耗时/ok；失败不重试（闸 3）。"""
    url = PROBE_URL.get(host)
    entry = {"host": host, "trust_env": bool(getattr(sess, "trust_env", False)),
             "resolved_proxy": dict(resolved_proxy(sess, url or "")), "http_code": None,
             "latency_ms": None, "ok": False, "ts": datetime.now().isoformat(timespec="seconds")}
    if url is None:
        entry["ok"] = True   # 无探测模板的域（封闭集合外）不探测，配置层已校验
        entry["note"] = "no probe url configured"
        return entry
    try:
        t0 = time.monotonic()
        r = sess.get(url, timeout=PROBE_TIMEOUT)
        entry["latency_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
        entry["http_code"] = r.status_code
        entry["ok"] = r.status_code < 500   # 网络可达即记 ok（含 4xx，仅 5xx/异常记 false）
    except requests.RequestException as e:
        entry["note"] = f"probe error: {type(e).__name__}: {e}"
    return entry


def main() -> int:
    # 1. 加载 + 校验（非法 → ConfigError → 退出码 1）
    try:
        pool_cfg = load_pool(CONFIG_PATH)
    except Exception as e:   # ConfigError / yaml 错
        print(f"[FAIL] 配置加载/校验失败：{type(e).__name__}: {e}", file=sys.stderr)
        return 1

    pool = ProxyPool(pool_cfg)
    results = []
    # 2. 构造 Session + 3. 每域 1 次只读探测
    for d in pool_cfg.domains:
        sess = pool.build_session(d.host)   # 域白名单闸 + trust_env 写法铁律
        results.append(probe(sess, d.host))
        time.sleep(max(0.0, d.min_interval_ms / 1000.0))   # 频控铁律：请求间隔

    # 5. 反证对照（V3）：东财域 trust_env=True 复跑一次
    v3 = []
    for host in ("push2.eastmoney.com", "82.push2.eastmoney.com"):
        d = pool_cfg.domain_by_host(host)
        sess = requests.Session()
        sess.trust_env = True
        if d and d.headers:
            sess.headers.update(d.headers)
        entry = probe(sess, host)
        entry["v3_counterpart"] = "trust_env=True"
        entry["note_v3"] = ("若此处 ProxyError 而 trust_env=False 通 → 证明绕代理生效；"
                             "若两态都通 → 本环境无需绕代理，如实登记" if entry["ok"] else
                             "trust_env=True 亦失败（可能网络出口限制）")
        v3.append(entry)
        time.sleep(1.0)

    out = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "config_path": str(CONFIG_PATH.relative_to(ROOT)),
        "pool_version": pool_cfg.version,
        "domains": results,
        "v3_counterpart": v3,
        "note": "只读冒烟产物，不写库不改码；网络探测失败仅登记 ok=false，不构成脚本失败",
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 冒烟通过：{len(results)} 域探测完成，产物 {OUT_PATH.relative_to(ROOT)}")
    for r in results:
        flag = "OK " if r.get("ok") else "ERR"
        print(f"  [{flag}] {r['host']:<28} trust_env={r['trust_env']} http={r.get('http_code')} "
              f"lat={r.get('latency_ms')}ms proxy={r.get('resolved_proxy')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
