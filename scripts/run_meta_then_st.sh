#!/usr/bin/env bash
# 串行跑 meta 补缺 → st_history 补缺（Baostock 限流严重，串行比并发总吞吐更高）。
# 两个阶段都以「剩余缺失数=0」为完成判据，分批硬超时 + 断点续传。
set -u
cd "D:/文档/WorkBuddy/FusionTrader" || exit 1
export TDX_DIR="D:\\new_tdx"
PY="/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"

echo "########## STAGE 1: meta only-missing ##########"
bash scripts/run_meta_batches.sh only-missing
echo "########## STAGE 2: st_history only-missing ##########"
bash scripts/run_st_history_batches.sh only-missing
echo "########## ALL DONE ##########"
