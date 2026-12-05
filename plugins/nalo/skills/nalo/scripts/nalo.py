#!/usr/bin/env python3
"""Nalo CLI: punto di ingresso. Solo libreria standard, Python 3.11+."""
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.stderr.write("Nalo richiede Python 3.11 o successivo.\n")
    sys.exit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nalolib.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
