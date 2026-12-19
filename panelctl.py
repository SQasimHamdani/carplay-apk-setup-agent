"""Run from a clone without installing anything:  python panelctl.py doctor"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from panelctl.cli import main  # noqa: E402

sys.exit(main())
