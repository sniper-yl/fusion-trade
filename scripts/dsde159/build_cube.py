#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DEV-029 · shard → memmap 转换器。

把 77 个 shard npz（4.2GB 压缩）一次性转成单个 float32 memmap：
  shape = [n_factors, n_periods, n_codes]，磁盘 454×200×4603×4B ≈ 1.67GB。
读取每个 shard **一次**，填充 memmap 对应切片；OS 按需分页，进程 RSS 有界。
产物：data/sl-dev029/factor_cube.dat（+ meta.json 记录因子顺序）。

后续 --finalize-validate 直接 memmap 读该 cube 逐因子验证，零重复解压、零 OOM。
"""
from __future__ import annotations

import gc
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from run_gate1_v2_batched import (  # noqa: E402
    build_full_factor_pool, _load_universes, SHARDS, OUT, DB,
)

CUBE = OUT / "factor_cube.dat"
CUBE_META = OUT / "factor_cube_meta.json"


def main():
    t0 = time.time()
    factor_pool = build_full_factor_pool()
    n_factors = len(factor_pool)
    fmap = {f: i for i, f in enumerate(factor_pool)}

    con = __import__("sqlite3").connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    per_reb, codes_union = _load_universes(con)
    con.close()
    n_periods = len(per_reb)
    n_codes = len(codes_union)
    code_pos = {c: i for i, c in enumerate(codes_union)}

    total_batches = len(list(SHARDS.glob("shard_*.npz")))
    print(f"[cube] factors={n_factors} periods={n_periods} codes={n_codes} batches={total_batches}", flush=True)

    # 建 memmap（磁盘 1.67GB，进程 RSS 不涨）
    cube = np.lib.format.open_memmap(
        CUBE, mode="w+", dtype=np.float32, shape=(n_factors, n_periods, n_codes))
    # R-1 返工（SL-QA-055 FAIL 根因）：全片预填 NaN。
    # open_memmap w+ 磁盘初值为 0；shard 未写入的空洞 cell 若默认 0.0，finalize_validate
    # 的 np.isfinite 过滤会把 0.0 当真实样本混入截面统计（假值，R1 违反）。
    # 预填 NaN 后，只有 shard 真正算出的 finite 值才写入，其余保持 NaN → isfinite 正确剔除。
    cube[:] = np.float32(np.nan)
    cube.flush()
    print("[cube] pre-filled NaN (R-1 空洞假样本修复)", flush=True)

    for bi in range(total_batches):
        path = SHARDS / f"shard_{bi:04d}.npz"
        if not path.exists():
            continue
        z = np.load(path, allow_pickle=True)
        codes_b = z["codes"].tolist()
        for j, code in enumerate(codes_b):
            ci = code_pos.get(code)
            if ci is None:
                continue
            try:
                d = json.loads(json.loads(z[f"v_{j}"].item()))
            except Exception:
                continue
            for fname, per in d.items():
                fi = fmap.get(fname)
                if fi is None:
                    continue
                for pi_s, v in per.items():
                    cube[fi, int(pi_s), ci] = np.float32(v)
        z.close()
        del z
        # 每 10 个 shard flush 一次
        if (bi + 1) % 10 == 0:
            cube.flush()
            gc.collect()
            print(f"[cube] shard {bi+1}/{total_batches}  t={time.time()-t0:.0f}s", flush=True)
    cube.flush()
    del cube
    gc.collect()

    CUBE_META.write_text(json.dumps({
        "factor_pool": factor_pool, "n_factors": n_factors,
        "n_periods": n_periods, "n_codes": n_codes,
        "reb_list": list(per_reb.keys()), "codes_union": codes_union,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False))
    print(f"[cube] DONE t={time.time()-t0:.0f}s → {CUBE}", flush=True)


if __name__ == "__main__":
    main()
