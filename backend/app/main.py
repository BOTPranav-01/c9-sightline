"""FastAPI application exposing C9 Sightline VALORANT tactical intelligence endpoints."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .ability_catalog import TIER_LABELS, TIER_PRIORITY
from .config import PROJECT_ROOT, get_data_dir, has_local_grid_data
from .store import get_store

app = FastAPI(
    title="C9 Sightline API",
    description="VALORANT & Game Changers Tactical Scouting, 3D Utility Projection & Operator Profiler",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    live = has_local_grid_data()
    return {
        "status": "ok",
        "mode": "live_grid" if live else "no_data_dir",
        "data_dir": str(get_data_dir()),
        "tiers": [
            {"tier": t, "label": TIER_LABELS[t], "priority": TIER_PRIORITY[t]}
            for t in sorted(TIER_PRIORITY, key=lambda k: TIER_PRIORITY[k])
        ],
    }


@app.get("/api/teams")
def list_teams(q: str | None = Query(default=None, description="Optional team name filter")) -> dict:
    store = get_store()
    if not store.is_live():
        raise HTTPException(
            status_code=503,
            detail=f"GRID starter data not found at {store.data_dir}. Set STL_DATA_DIR to your local clone.",
        )
    teams = store.list_teams()
    if q:
        ql = q.strip().lower()
        teams = [t for t in teams if ql in t["name"].lower() or ql in t["other_names"].lower()]
    return {"count": len(teams), "teams": teams}


@app.get("/api/teams/{team_id}/report")
def team_report(
    team_id: str,
    map_name: str | None = None,
    side: str | None = None,
    player_id: str | None = None,
    agent: str | None = None,
    tier: str | None = None,
    ability: str | None = None,
    time_bucket: str | None = None,
    event_name: str | None = None,
    weapon: str = "operator",
    include_buy_phase: bool = True,
    max_series: int = Query(default=8, ge=1, le=50),
) -> dict:
    store = get_store()
    if not store.is_live():
        raise HTTPException(
            status_code=503,
            detail=f"GRID starter data not found at {store.data_dir}.",
        )
    filters = {
        "map_name": map_name,
        "side": side,
        "player_id": player_id,
        "agent": agent,
        "tier": tier,
        "ability": ability,
        "time_bucket": time_bucket,
        "event_name": event_name,
        "weapon": weapon,
        "include_buy_phase": "true" if include_buy_phase else "false",
    }
    return store.get_team_report(team_id=team_id, filters=filters, max_series=max_series)


@app.get("/api/compare")
def compare_teams(
    opponent_id: str,
    baseline_id: str = "79",
    map_name: str | None = None,
    side: str | None = None,
    weapon: str = "operator",
) -> dict:
    store = get_store()
    if not store.is_live():
        raise HTTPException(status_code=503, detail="GRID starter data not found.")
    return store.get_team_comparison(
        opponent_id=opponent_id,
        baseline_id=baseline_id,
        map_name=map_name,
        side=side,
        weapon=weapon,
    )


_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
if _DIST_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_DIST_DIR), html=True), name="frontend")
