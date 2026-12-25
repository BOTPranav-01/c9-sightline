"""Runtime configuration and path resolution for C9 Sightline."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT.parent / "stl-hackathon-2026-grid-starter"


def get_data_dir() -> Path:
    """Resolve the local clone of stl-hackathon-2026-grid-starter."""
    raw = os.environ.get("STL_DATA_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    return DEFAULT_DATA_DIR.resolve()


def get_cache_dir() -> Path:
    """Return gitignored local directory for derived DuckDB/index caches."""
    raw = os.environ.get("SIGHTLINE_CACHE_DIR")
    path = Path(raw).expanduser().resolve() if raw else (PROJECT_ROOT / ".cache")
    path.mkdir(parents=True, exist_ok=True)
    return path


def has_local_grid_data() -> bool:
    """Check whether the local GRID starter dataset is present on disk."""
    d = get_data_dir()
    return (d / "meta" / "games.csv").is_file() and (d / "val" / "series.csv").is_file()


# Valorant constants (in cm / seconds)
ROUND_CLOCK_SECONDS = 100.0
EYE_HEIGHT_CM = 155.0
GRAVITY_CM_S2 = 981.0

# High-impact weapons tracked by the Sniper / Heavy Weapon Profiler
TRACKED_HIGH_IMPACT_WEAPONS = frozenset({"operator", "odin", "marshal", "outlaw"})
PRIMARY_SNIPER_WEAPONS = frozenset({"operator", "marshal", "outlaw"})

# Economy tiers (team average loadout value or round loadout sum in Valorant credits)
# Standard 5-player team full buy >= 19,500 credits; half/force 10,000-19,499; eco < 10,000
TEAM_FULL_BUY_MIN = 19500
TEAM_FORCE_BUY_MIN = 10000
