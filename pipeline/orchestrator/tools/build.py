# pipeline/orchestrator/tools/build.py
"""Wrapper around build_league_db.py."""

import subprocess
import sys

from pipeline.orchestrator.config import SCRIPTS


def build_league_db(season: str = "2025") -> dict:
    """Rebuild the league SQLite database."""
    cmd = [sys.executable, str(SCRIPTS["build_league_db"]), season]
    # On mininet the build takes minutes and grows with the season's games: 271 s
    # at about 400 games. A 300 s limit killed it from 2026-12-11 on, leaving a
    # league.db without its last tables.
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if result.returncode != 0:
        return {"status": "error", "stderr": result.stderr, "stdout": result.stdout}
    return {"status": "ok", "stdout": result.stdout}
