#!/usr/bin/env python3
"""Convenience wrapper around retarget/retarget.py."""
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "retarget")]
runpy.run_path(str(HERE / "retarget" / "retarget.py"), run_name="__main__")
