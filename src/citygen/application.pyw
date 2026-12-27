"""Run MC CityGen from a checkout: ``pythonw src/citygen/application.pyw``; the release build starts here too.

Run as a script, Python puts this folder (the package) on sys.path, which would make its modules importable a second
time as top-level ones (``paths`` beside ``citygen.paths``). Put src/, the package's parent, there instead. In the
release build this folder is where PyInstaller finds every module, so there sys.path is left alone.
"""

from __future__ import annotations

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    HERE = Path(__file__).resolve().parent
    sys.path[:] = [entry for entry in sys.path if Path(entry or ".").resolve() != HERE]
    sys.path.insert(0, str(HERE.parent))

from citygen.gui.app import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
