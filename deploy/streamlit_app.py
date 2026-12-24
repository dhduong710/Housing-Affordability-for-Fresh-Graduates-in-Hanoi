"""Entry point for Streamlit Community Cloud: runs the app in the repo root.

Kept in its own folder so Community Cloud reads deploy/requirements.txt
(only what the app needs) instead of the root requirements.txt.
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
