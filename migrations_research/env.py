"""Research database migrations reuse the execution chain's async environment."""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[1] / "migrations" / "env.py"))
