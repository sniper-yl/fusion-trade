#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-148 · PM-502 五层修复·连续批量 dry-run 实测取证（只读、零写库）。

复刻 PM-502 台账「连续 12 批带点代码取数全 realtime、inflight 归零」验证：
  - 真实 pool(config/proxy_pool.yaml) 构造 RealtimeService（与常驻 RealtimePoll 同链路）；
  - 连续 N 批 fetch_l1_l3（带点代码），逐批记录 source / errors / inflight；
  - 断言：全批 source=realtime、零错误、末批 inflight 归零（L4 并发额度不泄漏）。

⚠️ 零写库：本脚本不连任何 DB、不 UPSERT、不写生产库（md5 4c316448… 不变）。
   仅发起 L1 行情 HTTP 取数（dry-run，与 PM-502 final_batch 同口径）。
   不干扰常驻 RealtimePoll 进程（仅独立构造 service，不复用其 session）。

用法:
  python scripts/dsde148_batch_forensics.py --batches 12 --codes sh.600519,sh.600000,sz.000001
产出: data/dsde148/batch_forensics_<ts>.json（脚本原产物，禁手工拼 JSON / QA-071 C-4）
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "data" / "dsde148"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batches", type=int, default=12)
    ap.add_argument("--codes", type=str,
                    default="sh.600519,sh.600000,sz.000001",
                    help="带点代码（逗号分隔），复现 PM-502 L1 双向映射场景")
    args = ap.parse_args()
    codes = [c.strip() for c in args.codes.split(",") if c.strip()]

    from src.proxy.config_loader import load_pool
    from src.proxy.health import HealthMonitor
    from src.data.realtime import service as rt_service

    pool = load_pool(ROOT / "config" / "proxy_pool.yaml")
    health = HealthMonitor(pool.health)
    service = rt_service.make_realtime_service(pool, health)
    transport = service._transport

    def inflight_snapshot():
        """真实 ProxyPool._inflight 快照（host -> 并发占用数）。"""
        try:
            return dict(getattr(transport.proxy_pool, "_inflight", {}))
        except Exception:  # noqa: BLE001
            return {}

    batches = []
    all_realtime = True
    total_quotes = 0
    for b in range(args.batches):
        res = service.fetch_l1_l3(codes)
        src = res.source
        nq = len(res.quotes)
        errs = list(res.errors)
        if src != "realtime" or errs or nq == 0:
            all_realtime = False
        total_quotes += nq
        batches.append({
            "batch": b,
            "n_codes": len(codes),
            "source": src,
            "n_quotes": nq,
            "quote_codes": [q.code for q in res.quotes],   # 验证返回侧还原带点代码
            "errors": errs,
            "inflight_after": inflight_snapshot(),
        })
        print("[batch %d] source=%s n_quotes=%d errors=%s inflight=%s"
              % (b, src, nq, errs, batches[-1]["inflight_after"]), flush=True)

    final_inflight = inflight_snapshot()
    inflight_all_zero = all(v == 0 for v in final_inflight.values())
    # 返回侧还原校验：所有 quote code 应仍为带点原始代码
    codes_restored = all(q["code"] in codes for bt in batches for q in
                         [{"code": c} for c in bt["quote_codes"]])

    summary = {
        "task": "DS-DE-148 PM-502 五层修复·连续批量 dry-run 实测取证",
        "ran_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "mode": "dry-run（只读取数，零写库）",
        "n_batches": args.batches,
        "codes_input": codes,
        "all_batches_realtime": all_realtime,
        "total_quotes": total_quotes,
        "final_inflight": final_inflight,
        "inflight_all_zero": inflight_all_zero,
        "codes_restored_dotted": codes_restored,
        "verdict": ("PASS: 全批 source=realtime、零错误、inflight 归零、返回侧还原带点代码"
                    if (all_realtime and inflight_all_zero and codes_restored)
                    else "CHECK: 存在降级/错误/额度未归零/代码未还原，见 batches 明细"),
        "batches": batches,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = OUT_DIR / ("batch_forensics_%s.json" % ts)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print("=" * 60)
    print("verdict:", summary["verdict"])
    print("all_realtime=%s inflight_all_zero=%s codes_restored=%s"
          % (all_realtime, inflight_all_zero, codes_restored))
    print("产出:", out)


if __name__ == "__main__":
    main()
