#!/usr/bin/env python3
"""Automated UDL Scoring Script: Validate Representation, Action, and Engagement tag coverage.

This script delegates to the root scripts/validate_udl_coverage.py when called
from within backend/.

Usage (from backend/):
    python scripts/validate_udl_coverage.py
"""

import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_ROOT))

from scripts.validate_udl_coverage import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
