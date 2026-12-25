"""FastAPI endpoint tests using mocked/temporary local GRID files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import zstandard as zstd
from fastapi.testclient import TestClient

from app.main import app
from app.store import SightlineStore
import app.main as main_mod


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def _write_zst_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cctx = zstd.ZstdCompressor()
    path.write_bytes(cctx.compress("\n".join(json.dumps(r) for r in rows).encode("utf-8")))


def test_api_health_teams_report_and_compare(tmp_path: Path, monkeypatch) -> None:
    sid = "555001"
    bounds = {"min": {"x": 0.0, "y": 0.0}, "max": {"x": 10000.0, "y": 10000.0}}
    _write_csv(
        tmp_path / "val" / "series.csv",
        ["series_id", "event", "stage", "scheduled_start", "teams", "file", "ability_supplement"],
        [{
            "series_id": sid, "event": "VCT Americas", "stage": "Playoffs",
            "scheduled_start": "2026-07-01T10:00:00Z", "teams": "Cloud9 vs Sentinels",
            "file": f"val/events_{sid}_grid.jsonl.zst",
            "ability_supplement": f"val-ability-supplements/{sid}.jsonl.zst",
        }],
    )
    _write_csv(
        tmp_path / "meta" / "teams.csv",
        ["title", "team_id", "name", "other_names", "series_count", "events", "first_seen", "last_seen"],
        [
            {"title": "val", "team_id": "79", "name": "Cloud9", "other_names": "", "series_count": "1", "events": "VCT Americas", "first_seen": "", "last_seen": ""},
            {"title": "val", "team_id": "110", "name": "Sentinels", "other_names": "", "series_count": "1", "events": "VCT Americas", "first_seen": "", "last_seen": ""},
        ],
    )
    _write_csv(
        tmp_path / "meta" / "games.csv",
        ["title", "series_id", "game_id", "game_number", "map", "patch", "started_at", "finished", "winner_team_id", "team1_id", "team2_id", "session", "session_valid"],
        [{"title": "val", "series_id": sid, "game_id": "g1", "game_number": "1", "map": "ascent", "patch": "12", "started_at": "", "finished": "true", "winner_team_id": "79", "team1_id": "79", "team2_id": "110", "session": "1", "session_valid": "true"}],
    )
    _write_zst_jsonl(tmp_path / "val" / f"events_{sid}_grid.jsonl.zst", [
        {"occurredAt": "2026-07-01T10:00:00Z", "events": [{"id": "s1", "type": "series-started-game", "includesFullState": True, "actor": {"type": "series", "id": sid}, "seriesState": {"games": [{"id": "g1", "map": {"name": "ascent", "bounds": bounds}, "teams": []}]}}]},
        {"occurredAt": "2026-07-01T10:00:01Z", "events": [{"id": "r1", "type": "game-started-round", "includesFullState": False, "actor": {"type": "game", "id": "g1", "stateDelta": {"segments": [{"sequenceNumber": 1}]}}}]},
        {"occurredAt": "2026-07-01T10:00:31Z", "events": [{"id": "f1", "type": "round-ended-freezetime", "includesFullState": True, "seriesState": {"games": [{"id": "g1", "map": {"name": "ascent", "bounds": bounds}, "teams": [
            {"id": "79", "name": "Cloud9", "side": "attacker", "players": [{"id": "p1", "name": "OXY", "character": {"id": "jett"}, "money": 100, "loadoutValue": 5700, "position": {"x": 5000, "y": 9000}, "inventory": {"items": [{"id": "operator"}]}}]},
            {"id": "110", "name": "Sentinels", "side": "defender", "players": [{"id": "p2", "name": "Johnqt", "character": {"id": "cypher"}, "money": 300, "loadoutValue": 4300, "position": {"x": 5000, "y": 1000}, "inventory": {"items": [{"id": "vandal"}]}}]},
        ]}]}}]},
    ])
    _write_zst_jsonl(tmp_path / "val-ability-supplements" / f"{sid}.jsonl.zst", [])

    test_store = SightlineStore(data_dir=tmp_path, cache_dir=tmp_path / ".cache")
    monkeypatch.setattr(main_mod, "get_store", lambda: test_store)
    monkeypatch.setenv("STL_DATA_DIR", str(tmp_path))

    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["mode"] == "live_grid"

    r_teams = client.get("/api/teams")
    assert r_teams.status_code == 200
    assert r_teams.json()["count"] == 2

    r_rep = client.get("/api/teams/79/report")
    assert r_rep.status_code == 200
    assert r_rep.json()["sample_summary"]["rounds_count"] == 1

    r_cmp = client.get("/api/compare?opponent_id=110&baseline_id=79")
    assert r_cmp.status_code == 200
    assert r_cmp.json()["opponent"]["team"]["team_name"] == "Sentinels"

    report_calls: list[tuple[str, dict, str]] = []

    def controlled_get_team_report(team_id: str, filters: dict | None = None, max_series: int = 8) -> dict:
        requested_map = (filters or {}).get("map_name")
        default_map = "bind" if team_id == "110" else "lotus"
        active_map = requested_map or default_map
        report_calls.append((team_id, filters or {}, active_map))
        return {
            "active_map": active_map,
            "team": {"team_id": team_id, "team_name": "Sentinels" if team_id == "110" else "Cloud9"},
            "sample_summary": {},
            "tier_breakdown": {},
            "utility_clusters": [],
            "weapon_profiler": {},
        }

    monkeypatch.setattr(test_store, "get_team_report", controlled_get_team_report)
    r_cmp_default_map = client.get("/api/compare?opponent_id=110&baseline_id=79")
    assert r_cmp_default_map.status_code == 200
    assert r_cmp_default_map.json()["map_name"] == "bind"
    assert report_calls == [
        ("110", {"map_name": None, "side": None, "weapon": "operator"}, "bind"),
        ("110", {"map_name": "bind", "side": None, "weapon": "operator"}, "bind"),
        ("79", {"map_name": "bind", "side": None, "weapon": "operator"}, "bind"),
    ]
