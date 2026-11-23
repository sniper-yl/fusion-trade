#!/usr/bin/env python3
"""DS-DE-068 一键入口 — 调用 de067_explore_all.py 但输出到 de068/"""
import os, sys
os.environ["FT_TASK"] = "de068"
sys.argv[0] = "de067_explore_all.py"
exec(open(os.path.join(os.path.dirname(__file__), "de067_explore_all.py")).read())
