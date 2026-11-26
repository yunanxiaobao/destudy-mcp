#!/usr/bin/env python3
"""Standalone Skill script entrypoint — requires ZERO third-party packages."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from destudy_mcp.cli import main

if __name__ == "__main__":
    main()
