# -*- coding: utf-8 -*-
"""公共路径与日志工具"""
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
CLEAN = os.path.join(ROOT, "data", "clean")
os.makedirs(RAW, exist_ok=True)
os.makedirs(CLEAN, exist_ok=True)


def log(msg, path=None):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(path or os.path.join(RAW, "pipeline_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")
