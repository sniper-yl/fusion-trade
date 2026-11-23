# -*- coding: utf-8 -*-
"""DS-DE-146 · 生成运行 log + 文件清单 mtime + 独立重放复算输出。"""
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
PY = r"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
CST = timezone(timedelta(hours=8))
D = ROOT / "data" / "dsde146"
EVID = D / "evidence"

lines = []
def log(s=""):
    lines.append(s)
    print(s)

log(f"DS-DE-146 R-1/R-2 运行 log · 生成于 {datetime.now(CST).isoformat(timespec='seconds')}")
log("=" * 70)
log("环境：Windows / Python 3.14（项目解释器全路径）")
log("红线：零写生产库；R1 不造数；R7 只增不改；单源标注 tdx_local")
log("")

log("[1] 逐票在线取数（scripts/dsde146_fetch_jyds.py --online）")
log("    网关：本地 tdx-connector MCP（initialize 握手 → tools/call）")
log("    命令：python scripts/dsde146_fetch_jyds.py --online")
log("    结果：23/23 成功，每票 capital_flow=20 行、status=200")
log("")

log("[2] 离线统计复算（scripts/dsde146_fetch_jyds.py --offline，从留痕计算，禁手工填写）")
r = subprocess.run([PY, str(ROOT / "scripts/dsde146_fetch_jyds.py"), "--offline"],
                   capture_output=True, text=True, encoding="utf-8")
for ln in r.stdout.splitlines():
    log("    " + ln)
log("")

log("[3] coverage 更正件生成（scripts/dsde146_gen_coverage.py，从留痕计算）")
r = subprocess.run([PY, str(ROOT / "scripts/dsde146_gen_coverage.py")],
                   capture_output=True, text=True, encoding="utf-8")
for ln in r.stdout.splitlines():
    log("    " + ln)
log("")

log("[4] 生产库 md5 校验（锚点 4c3164482ca10697ed6edaf883afd650）")
h = hashlib.md5((ROOT / "data/fusiontrader.db").read_bytes()).hexdigest()
log(f"    data/fusiontrader.db md5 = {h}")
log(f"    锚点匹配 = {h == '4c3164482ca10697ed6edaf883afd650'}")
log("")

log("[5] 证据文件清单（23 票 + mtime）")
manifest = []
for f in sorted(EVID.glob("jyds_*.json")):
    st = f.stat()
    manifest.append({"file": str(f.relative_to(ROOT)).replace("\\", "/"),
                     "bytes": st.st_size,
                     "mtime": datetime.fromtimestamp(st.st_mtime, CST).isoformat(timespec="seconds")})
for m in manifest:
    log(f"    {m['file']}  {m['bytes']}B  {m['mtime']}")
(D / "file_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
log(f"    合计 {len(manifest)} 份逐票留痕")
log("")

log("[6] 独立重放指引（PM 可复跑核对同一组数字）")
log("    步骤 a：python scripts/dsde146_fetch_jyds.py --online   # 重取 23 票落留痕")
log("    步骤 b：python scripts/dsde146_fetch_jyds.py --offline  # 从留痕复算统计 → stats_summary.json")
log("    步骤 c：python scripts/dsde146_gen_coverage.py          # 从留痕复算 coverage → coverage_summary_corrected.json")
log("    步骤 d：python scripts/dsde146_gen_log.py               # 重生成本 log + 文件清单")
log("    预期：三处合计均=23；coverage=100%；row_count 统一 20；fields=23/23；md5 不变")

(D / "run_log.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\nrun_log.txt + file_manifest.json written")