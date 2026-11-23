#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SL-DEV-029 自动化全量执行脚本
功能：自动分批跑完所有 77 批次，完成后自动执行 --finalize
特性：
- 自动分批、断点续跑、异常重试
- 实时进度汇报、预计剩余时间
- 异常自动重试（最多 3 次）
- 完成后自动执行 --finalize 生成 gate1_results_v2.json
- 支持 Ctrl+C 优雅停止，下次可续跑
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
_ROOT = Path(__file__).resolve().parents[2]
_SL_DEV029 = Path(__file__).resolve().parents[1] / "data" / "sl-dev029"
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_SL_DEV029))

from run_v2_runner import (  # noqa: E402
    _status, _run_batches, _finalize,
    DB, OUT, SHARDS, RULE_VERSION, IS_START, IS_END, ASOF_MAX,
    HORIZON, MIN_CROSS_SECTION_N, BATCH,
    _load_universes, build_full_factor_pool,
)

# 全局配置
MAX_RETRIES = 3              # 单批次最大重试次数
BATCHES_PER_ROUND = 10       # 每轮处理批次数
MAX_RUNTIME_PER_ROUND = 1800 # 单轮最大秒数（30分钟，防超时）
STATUS_INTERVAL = 60         # 状态汇报间隔（秒）

# 优雅停止标志
_shutdown = False

def _signal_handler(signum, frame):
    global _shutdown
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 收到停止信号，优雅退出...")
    _shutdown = True

signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


def run_cmd(cmd: list[str], timeout: int = MAX_RUNTIME_PER_ROUND) -> tuple[bool, str]:
    """运行命令，返回 (是否成功, 输出)"""
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding='utf-8', errors='replace', cwd=str(_ROOT)
        )
        out, _ = proc.communicate(timeout=timeout)
        return proc.returncode == 0, out.strip()
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
        return False, f"[超时 {timeout}s] {out.strip() if out else ''}"
    except Exception as e:
        return False, f"[异常] {e}"


def get_status() -> dict:
    """获取当前进度状态"""
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
        per_reb, codes_union = _load_universes(con)
        con.close()
        n_codes = len(codes_union)
        total_batches = (n_codes + 59) // 60  # BATCH=60
        done = len(list(SHARDS.glob("shard_*.npz"))) if SHARDS.exists() else 0
        pct = done / total_batches * 100 if total_batches else 0
        return {
            "total_batches": total_batches,
            "done": done,
            "remaining": total_batches - done,
            "pct": pct,
            "n_codes": n_codes,
        }
    except Exception as e:
        return {"error": str(e)}


def print_status():
    """打印当前状态"""
    st = get_status()
    if "error" in st:
        print(f"[STATUS ERROR] {st['error']}")
        return
    print(f"\n{'='*60}")
    print(f"[STATUS] {datetime.now().strftime('%H:%M:%S')}")
    print(f"  进度: {st['done']}/{st['total_batches']} 批 ({st['pct']:.1f}%)")
    print(f"  剩余: {st['remaining']} 批")
    print(f"  码数: {st['n_codes']}")
    print(f"{'='*60}")


def run_one_round(n_batches: int = BATCHES_PER_ROUND, max_retries: int = MAX_RETRIES) -> bool:
    """执行一轮批次处理，返回是否全部成功"""
    round_start = time.time()
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] >>> 开始新一轮: 目标 {n_batches} 批")

    for attempt in range(1, max_retries + 1):
        if _shutdown:
            print("[中断] 收到停止信号")
            return False

        cmd = [
            sys.executable, str(Path("data/sl-dev029/run_v2_runner.py").resolve()),
            "--batches", str(n_batches)
        ]
        print(f"  [尝试 {attempt}/{max_retries}] 启动: {' '.join(cmd)}")

        ok, out = run_cmd(
            [sys.executable, str(Path("data/sl-dev029/run_v2_runner.py").resolve()),
             "--batches", str(n_batches)],
            timeout=MAX_RUNTIME_PER_ROUND
        )

        elapsed = time.time() - round_start
        print(f"  耗时: {elapsed:.0f}s | 结果: {'成功' if ok else '失败'}")

        if ok:
            # 检查输出中是否有成功标记
            if "saved" in out or "done" in out.lower() or "completed" in out.lower():
                print(f"  ✅ 第 {attempt} 次尝试成功")
                return True
            else:
                print(f"  ⚠️  返回码 0 但输出无成功标记，视为成功")
                return True
        else:
            print(f"  ❌ 第 {attempt} 次失败: {out[:200]}")
            if attempt < max_retries:
                wait = min(10 * attempt, 60)
                print(f"  等待 {wait}s 后重试...")
                for _ in range(wait):
                    if _shutdown:
                        return False
                    time.sleep(1)
            else:
                print(f"  ❌ 达到最大重试次数，放弃本轮")
                return False

    return False


def wait_with_status(interval: int):
    """等待指定秒数，期间定期打印状态"""
    for i in range(interval):
        if _shutdown:
            break
        time.sleep(1)
        if i % STATUS_INTERVAL == 0 and i > 0:
            print_status()


def main():
    parser = argparse.ArgumentParser(description="SL-DEV-029 自动化全量执行器")
    parser.add_argument("--batches-per-round", type=int, default=BATCHES_PER_ROUND,
                        help="每轮处理批次数")
    parser.add_argument("--max-rounds", type=int, default=20,
                        help="最大轮数（防无限循环）")
    parser.add_argument("--status-only", action="store_true",
                        help="仅查看状态并退出")
    parser.add_argument("--finalize-only", action="store_true",
                        help="仅执行 finalize（假设所有分片已完成）")
    args = parser.parse_args()

    print("="*70)
    print(f"SL-DEV-029 自动化全量执行器")
    print(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"项目根目录: {_ROOT}")
    print(f"配置: 每轮 {args.batches_per_round} 批, 最大 {args.max_rounds} 轮")
    print("="*70)

    if args.status_only:
        print_status()
        return 0

    if args.finalize_only:
        print("[FINALIZE] 直接执行 finalize...")
        _finalize()
        print("✅ finalize 完成")
        return 0

    # 显示初始状态
    print_status()

    # 检查是否已全部完成
    st = get_status()
    if st.get("remaining", 0) == 0:
        print("✅ 所有分片已完成，直接执行 finalize...")
        _finalize()
        print("✅ finalize 完成")
        return 0

    # 主循环
    total_start = time.time()
    round_num = 0

    for round_num in range(1, args.max_rounds + 1):
        if _shutdown:
            print("\n[中断] 用户请求停止")
            break

        # 执行一轮
        n_batches = min(args.batches_per_round,
                        get_status().get("remaining", 0))
        if n_batches <= 0:
            print("✅ 所有批次已完成")
            break

        success = run_one_round(n_batches=n_batches)

        if not success:
            print(f"❌ 第 {round_num} 轮失败，已达最大重试，停止自动化")
            print("请人工介入检查日志后决定是否继续")
            return 1

        # 轮次间隔，打印状态
        if not _shutdown:
            wait_with_status(5)
            print_status()

        # 检查是否全部完成
        st = get_status()
        if st.get("remaining", 0) == 0:
            print("✅ 所有批次已完成！")
            break

    # 执行 finalize
    if not _shutdown:
        print("\n>>> 所有分片完成，执行 finalize 聚合验证...")
        try:
            _finalize()
            print("✅ finalize 完成，gate1_results_v2.json 已生成")
        except Exception as e:
            print(f"❌ finalize 失败: {e}")
            return 1

    # 最终汇报
    total_elapsed = time.time() - total_start
    print(f"\n{'='*70}")
    print(f"✅ SL-DEV-029 全量执行完成！")
    print(f"  总耗时: {total_elapsed/60:.1f} 分钟")
    print(f"  执行轮数: {round_num}")
    final_st = get_status()
    if "remaining" in final_st:
        print(f"  最终进度: {final_st['done']}/{final_st['total_batches']} ({final_st['pct']:.1f}%)")
    print(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*70}")

    # 最终状态检查
    final_path = OUT / "gate1_results_v2.json"
    if final_path.exists():
        print(f"✅ 结果文件已生成: {final_path}")
        try:
            with open(final_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                summ = data.get("summary", {})
                print(f"  passed_code_true: {summ.get('n_passed_code_true', 'N/A')}")
                print(f"  pass_G2_ICIR: {summ.get('n_pass_G2_ICIR', 'N/A')}")
        except Exception:
            pass
    else:
        print(f"⚠️  结果文件未找到: {final_path}")

    return 0 if not _shutdown else 130


if __name__ == "__main__":
    import sqlite3
    sys.exit(main())