"""Integration tests for streaming GRID + supplement parsing and edge-case handling."""

from __future__ import annotations

import json
from pathlib import Path

import zstandard as zstd

from app.parser import SeriesMetadata, parse_val_series


def _write_zst_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cctx = zstd.ZstdCompressor()
    payload = "\n".join(json.dumps(r) for r in rows).encode("utf-8")
    path.write_bytes(cctx.compress(payload))


def test_parser_handles_rollback_and_operator_pickup_and_ingrid_false(tmp_path: Path) -> None:
    sid = "999999"
    bounds = {"min": {"x": 0.0, "y": 0.0}, "max": {"x": 10000.0, "y": 10000.0}}
    feed_rows = [
        {
            "occurredAt": "2026-07-01T10:00:00.000Z",
            "events": [{"id": "e0", "type": "grid-started-feed", "includesFullState": False}],
        },
        # Rolled-back abandoned map g_bad
        {
            "occurredAt": "2026-07-01T10:01:00.000Z",
            "events": [{
                "id": "e1",
                "type": "series-started-game",
                "includesFullState": True,
                "actor": {"type": "series", "id": sid},
                "seriesState": {"games": [{"id": "g_bad", "map": {"name": "bind", "bounds": bounds}, "teams": []}]},
            }],
        },
        {
            "occurredAt": "2026-07-01T10:02:00.000Z",
            "events": [{
                "id": "e2",
                "type": "series-!started-game",
                "includesFullState": False,
                "target": {"type": "game", "id": "g_bad"},
            }],
        },
        # Valid map g_good
        {
            "occurredAt": "2026-07-01T10:03:00.000Z",
            "events": [{
                "id": "e3",
                "type": "series-started-game",
                "includesFullState": True,
                "actor": {"type": "series", "id": sid},
                "seriesState": {"games": [{"id": "g_good", "map": {"name": "ascent", "bounds": bounds}, "teams": []}]},
            }],
        },
        {
            "occurredAt": "2026-07-01T10:03:01.000Z",
            "events": [{
                "id": "e4",
                "type": "game-started-round",
                "includesFullState": True,
                "actor": {"type": "game", "id": "g_good", "stateDelta": {"segments": [{"sequenceNumber": 1}]}},
                "seriesState": {"games": [{"id": "g_good", "map": {"name": "ascent", "bounds": bounds}, "teams": [
                    {"id": "t1", "name": "OppTeam", "side": "defender", "players": [
                        {"id": "p1", "name": "SentinelPro", "character": {"id": "cypher"}},
                        {"id": "p2", "name": "SniperPro", "character": {"id": "jett"}},
                    ]},
                ]}]},
            }],
        },
        # Freezetime ends at 10:03:31 -> Operator in inventory
        {
            "occurredAt": "2026-07-01T10:03:31.000Z",
            "events": [{
                "id": "e5",
                "type": "round-ended-freezetime",
                "includesFullState": True,
                "seriesState": {"games": [{"id": "g_good", "map": {"name": "ascent", "bounds": bounds}, "teams": [
                    {"id": "t1", "name": "OppTeam", "side": "defender", "players": [
                        {
                            "id": "p1", "name": "SentinelPro", "character": {"id": "cypher"},
                            "money": 200, "loadoutValue": 4300, "position": {"x": 2000.0, "y": 2000.0},
                            "inventory": {"items": [{"id": "vandal"}]},
                        },
                        {
                            "id": "p2", "name": "SniperPro", "character": {"id": "jett"},
                            "money": 100, "loadoutValue": 5700, "position": {"x": 2200.0, "y": 2100.0},
                            "inventory": {"items": [{"id": "operator"}]},
                        },
                    ]},
                    {"id": "t2", "name": "Cloud9", "side": "attacker", "players": [
                        {
                            "id": "p3", "name": "C9Player", "character": {"id": "sova"},
                            "money": 500, "loadoutValue": 4100, "position": {"x": 8000.0, "y": 8000.0},
                            "inventory": {"items": [{"id": "vandal"}]},
                        },
                    ]},
                ]}]},
            }],
        },
        # Cypher casts trapwire at +5s (0-20s)
        {
            "occurredAt": "2026-07-01T10:03:36.000Z",
            "events": [{
                "id": "ab_ev_1",
                "type": "player-used-ability",
                "includesFullState": False,
                "actor": {"type": "player", "id": "p1", "state": {"id": "p1", "name": "SentinelPro", "teamId": "t1", "side": "defender"}},
                "target": {"type": "ability", "id": "trapwire"},
            }],
        },
        # SniperPro gets an Operator kill at +10s (0-20s) forward at (6000, 6000)
        {
            "occurredAt": "2026-07-01T10:03:41.000Z",
            "events": [{
                "id": "kill_1",
                "type": "player-killed-player",
                "includesFullState": False,
                "actor": {
                    "type": "player", "id": "p2",
                    "stateDelta": {"round": {"weaponKills": {"operator": 1}, "firstKill": True}},
                    "state": {"game": {"position": {"x": 6000.0, "y": 6000.0}}},
                },
                "target": {"type": "player", "id": "p3", "state": {"game": {"position": {"x": 6500.0, "y": 6500.0}}}},
            }],
        },
        {
            "occurredAt": "2026-07-01T10:04:10.000Z",
            "events": [{"id": "win_1", "type": "team-won-round", "includesFullState": False, "actor": {"type": "team", "id": "t1"}}],
        },
        {
            "occurredAt": "2026-07-01T10:04:11.000Z",
            "events": [{"id": "end_r1", "type": "game-ended-round", "includesFullState": False}],
        },
    ]

    sup_rows = [
        {
            "series_id": sid, "game_id": "g_good", "grid_event_id": "ab_ev_1", "in_grid": True,
            "occurred_at": "2026-07-01T10:03:36.000Z", "player_id": "p1", "ability": "trapwire", "quality": "ok",
            "interpolated": {"position": {"x": 3000.0, "y": 3000.0, "z": 0.0}, "view": {"x": 0.9, "y": 0.0, "z": -0.43}, "velocity": {"x": 0, "y": 0, "z": 0}},
        },
        # Buy-phase cast not in GRID feed
        {
            "series_id": sid, "game_id": "g_good", "grid_event_id": None, "in_grid": False,
            "occurred_at": "2026-07-01T10:03:15.000Z", "player_id": "p1", "ability": "cyber-cage", "quality": "ok",
            "interpolated": {"position": {"x": 2900.0, "y": 3100.0, "z": 0.0}, "view": {"x": 0.7, "y": 0.7, "z": 0.1}, "velocity": {"x": 0, "y": 0, "z": 0}},
        },
    ]

    _write_zst_jsonl(tmp_path / "val" / f"events_{sid}_grid.jsonl.zst", feed_rows)
    _write_zst_jsonl(tmp_path / "val-ability-supplements" / f"{sid}.jsonl.zst", sup_rows)

    meta = SeriesMetadata(
        series_id=sid, event="VCT Test", stage="Playoffs", scheduled_start="2026-07-01T10:00:00Z",
        teams_label="OppTeam vs Cloud9", feed_rel=f"val/events_{sid}_grid.jsonl.zst",
        supplement_rel=f"val-ability-supplements/{sid}.jsonl.zst",
    )
    res = parse_val_series(meta, valid_game_ids={"g_good"}, data_dir=tmp_path)

    assert len(res.casts) == 2  # both GRID + in_grid:false buy-phase cast
    assert {c.ability for c in res.casts} == {"trapwire", "cyber-cage"}
    assert all(c.map_name == "ascent" for c in res.casts)
    assert any(c.time_bucket == "buy_phase" for c in res.casts)
    assert len(res.loadouts) == 3
    op_obs = [w for w in res.weapon_obs if w.weapon == "operator" and w.obs_kind == "kill"]
    assert len(op_obs) == 1
    assert op_obs[0].first_kill is True
    assert op_obs[0].time_bucket == "0-20s"
