"""Convenience entry point so this source checkout runs without installing a package."""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
runpy.run_module("plate_pid_autotune", run_name="__main__")
