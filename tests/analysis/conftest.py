"""These tests use made-up data only, so they run anywhere, CI included."""
import sys
import warnings
from importlib.util import find_spec
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

if find_spec("scipy") is None or find_spec("openpyxl") is None:
    collect_ignore_glob = ["test_*.py"]
    warnings.warn("tests/analysis did NOT run: install its packages with uv sync --group analysis", stacklevel=1)
