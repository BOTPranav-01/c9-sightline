"""Streaming Zstandard GRID + Ability Supplement parser for VALORANT.

Handles all documented GRID data caveats:
- Streams `.jsonl.zst` line-by-line (never bulk-decompresses).
- Filters invalid sessions (`session_valid`) and rolled-back maps (`series-!started-game`).
- Handles multi-session feeds (`grid-started-feed` resets session index).
- Computes round elapsed time from `round-ended-freezetime` and tracks `buy_phase`, `0-20s`, `20-40s`, `40s+`.
- Captures Operator/Odin buys, barrier-drop positions, mid-round pickups/drops (handoffs), and combat angle coordinates.
- Joins `val-ability-supplements` by `grid_event_id` (and matches `in_grid: false` buy-phase casts by timestamp).
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import zstandard as zstd

from .ability_catalog import classify_ability
from .config import (
    TEAM_FORCE_BUY_MIN,
    TEAM_FULL_BUY_MIN,
    TRACKED_HIGH_IMPACT_WEAPONS,
    get_data_dir,
)
from .physics import normalize_to_map, project_ability_landing, resolve_cast_pose


def _parse_iso(ts: str | None) -> float:
    if not ts:
        return 0.0
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


def _econ_tier(team_loadout: int, round_num: int) -> str:
    if round_num in (1, 13):
        return "pistol"
    if team_loadout >= TEAM_FULL_BUY_MIN:
        return "full_buy"
    if team_loadout >= TEAM_FORCE_BUY_MIN:
        return "force_half"
    return "eco"


def _time_bucket(elapsed_s: float, in_freezetime: bool) -> str:
    if in_freezetime or elapsed_s < 0:
        return "buy_phase"
    if elapsed_s < 20.0:
        return "0-20s"
    if elapsed_s < 40.0:
        return "20-40s"
    return "40s+"


def stream_jsonl_zst(path: Path) -> Iterator[dict[str, Any]]:
    """Stream JSON objects line by line from a .jsonl.zst file."""
    dctx = zstd.ZstdDecompressor()
    with path.open("rb") as fh:
        with dctx.stream_reader(fh) as reader:
            text_stream = io.TextIOWrapper(reader, encoding="utf-8")
            for line in text_stream:
                line = line.strip()
                if line:
                    yield json.loads(line)


@dataclass
class SeriesMetadata:
    series_id: str
    event: str
    stage: str
    scheduled_start: str
    teams_label: str
    feed_rel: str
    supplement_rel: str


@dataclass
class TeamSummary:
    team_id: str
    name: str
    other_names: str
    series_count: int
    events: list[str]
    is_cloud9: bool


@dataclass
class ParsedAbilityCast:
    series_id: str
    game_id: str
    event_id: str
    event_name: str
    map_name: str
    round_num: int
    team_id: str
    team_name: str
    side: str
    player_id: str
    player_name: str
    agent: str
    ability: str
    ability_display: str
    tier: str
    time_bucket: str
    round_elapsed_s: float
    in_freezetime: bool
    in_grid: bool
    origin_x: float
    origin_y: float
    landing_x: float
    landing_y: float
    origin_nx: float
    origin_ny: float
    landing_nx: float
    landing_ny: float
    view_x: float
    view_y: float
    distance_cm: float
    projection_mode: str
    confidence: float
    quality: str
    is_low_rate_1hz: bool
    occurred_at: str


@dataclass
class ParsedRoundLoadout:
    series_id: str
    game_id: str
    event_name: str
    map_name: str
    round_num: int
    team_id: str
    team_name: str
    side: str
    player_id: str
    player_name: str
    agent: str
    econ_tier: str
    team_loadout_value: int
    player_loadout_value: int
    money: int
    primary_heavy: str | None  # "operator" | "odin" | "marshal" | "outlaw" | None
    spawn_x: float
    spawn_y: float
    spawn_nx: float
    spawn_ny: float
    round_won: bool | None = None


@dataclass
class ParsedWeaponObservation:
    series_id: str
    game_id: str
    event_name: str
    map_name: str
    round_num: int
    team_id: str
    team_name: str
    side: str
    player_id: str
    player_name: str
    agent: str
    weapon: str
    obs_kind: str  # "barrier_drop" | "kill" | "death" | "ability_while_holding" | "pickup"
    time_bucket: str
    round_elapsed_s: float
    x: float
    y: float
    nx: float
    ny: float
    dist_from_spawn_cm: float
    first_kill: bool
    econ_tier: str
    occurred_at: str


@dataclass
class ParsedCalibrationPair:
    ability: str
    origin_x: float
    origin_y: float
    predicted_x: float
    predicted_y: float
    damage_x: float
    damage_y: float
    error_cm: float
    map_name: str


@dataclass
class ParsedBombPlant:
    map_name: str
    nx: float
    ny: float


@dataclass
class ParsedSeriesResult:
    series_id: str
    event_name: str
    casts: list[ParsedAbilityCast] = field(default_factory=list)
    loadouts: list[ParsedRoundLoadout] = field(default_factory=list)
    weapon_obs: list[ParsedWeaponObservation] = field(default_factory=list)
    calibrations: list[ParsedCalibrationPair] = field(default_factory=list)
    bomb_plants: list[ParsedBombPlant] = field(default_factory=list)
    map_bounds_by_name: dict[str, dict[str, Any]] = field(default_factory=dict)
    valid_games_count: int = 0


def load_val_index(data_dir: Path | None = None) -> dict[str, Any]:
    """Load VALORANT metadata indexes from meta/*.csv and val/series.csv without opening .zst feeds."""
    root = data_dir or get_data_dir()
    series_rows: list[SeriesMetadata] = []
    with (root / "val" / "series.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            series_rows.append(
                SeriesMetadata(
                    series_id=r["series_id"],
                    event=r["event"],
                    stage=r["stage"],
                    scheduled_start=r["scheduled_start"],
                    teams_label=r["teams"],
                    feed_rel=r["file"],
                    supplement_rel=r.get("ability_supplement", ""),
                )
            )

    teams: dict[str, TeamSummary] = {}
    with (root / "meta" / "teams.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("title") != "val":
                continue
            tid = r["team_id"]
            ev_list = [e.strip() for e in (r.get("events") or "").split(";") if e.strip()]
            teams[tid] = TeamSummary(
                team_id=tid,
                name=r["name"],
                other_names=r.get("other_names", ""),
                series_count=int(r.get("series_count") or 0),
                events=ev_list,
                is_cloud9=("cloud9" in r["name"].lower()),
            )

    games_by_series: dict[str, list[dict[str, str]]] = {}
    team_series_map: dict[str, set[str]] = {}
    with (root / "meta" / "games.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("title") != "val":
                continue
            if str(r.get("session_valid", "true")).lower() != "true":
                continue
            sid = r["series_id"]
            games_by_series.setdefault(sid, []).append(r)
            for col in ("team1_id", "team2_id"):
                tid = r.get(col)
                if tid:
                    team_series_map.setdefault(tid, set()).add(sid)

    return {
        "series": {s.series_id: s for s in series_rows},
        "teams": teams,
        "games_by_series": games_by_series,
        "team_series_map": team_series_map,
    }


def parse_val_series(
    series_meta: SeriesMetadata,
    valid_game_ids: set[str] | None = None,
    data_dir: Path | None = None,
) -> ParsedSeriesResult:
    """Parse one VALORANT series feed + its ability supplement into structured tactical records."""
    root = data_dir or get_data_dir()
    feed_path = root / series_meta.feed_rel
    result = ParsedSeriesResult(series_id=series_meta.series_id, event_name=series_meta.event)
    if not feed_path.is_file():
        return result

    sup_by_event_id: dict[str, dict[str, Any]] = {}
    sup_unlinked: list[dict[str, Any]] = []
    if series_meta.supplement_rel:
        sup_path = root / series_meta.supplement_rel
        if sup_path.is_file():
            for row in stream_jsonl_zst(sup_path):
                gid_ev = row.get("grid_event_id")
                if row.get("in_grid") and gid_ev:
                    sup_by_event_id[gid_ev] = row
                else:
                    sup_unlinked.append(row)

    rolled_back_games: set[str] = set()
    active_game_id: str | None = None
    active_map_name: str = "unknown"
    map_bounds: dict[str, Any] | None = None
    current_round_num: int = 0
    in_freezetime: bool = True
    freezetime_ended_ts: float = 0.0
    round_started_ts: float = 0.0

    # Per-game / round state caches (keyed by game_id so multi-map series retain all maps)
    player_info_by_game: dict[tuple[str, str], dict[str, str]] = {}  # (game_id, player_id) -> {name, team_id, team_name, side, agent}
    player_side_by_round: dict[tuple[str, int, str], str] = {}
    player_heavy_weapon: dict[str, str | None] = {}  # player_id -> weapon in current round
    player_spawn_pos: dict[str, tuple[float, float]] = {}
    team_econ_by_id: dict[str, str] = {}
    round_loadout_index: dict[tuple[str, int, str], ParsedRoundLoadout] = {}
    recent_throw_casts: dict[tuple[str, str, str], tuple[float, ProjectedLanding]] = {}

    # Track time spans of rounds so we can attribute `in_grid: false` supplement casts accurately
    round_windows: list[tuple[float, float, str, str, int, dict[str, Any] | None]] = []

    def _finalize_round_window(end_ts: float) -> None:
        nonlocal round_started_ts
        if active_game_id and current_round_num > 0 and round_started_ts > 0:
            round_windows.append((round_started_ts, end_ts, active_game_id, active_map_name, current_round_num, map_bounds))
            round_started_ts = 0.0

    def _sync_players_from_game(g: dict[str, Any]) -> None:
        gid = str(g.get("id", ""))
        if not gid:
            return
        for tm in g.get("teams") or []:
            tid = str(tm.get("id", ""))
            tname = str(tm.get("name", ""))
            side = str(tm.get("side", "unknown"))
            for p in tm.get("players") or []:
                pid = str(p.get("id", ""))
                if not pid:
                    continue
                agent = str(((p.get("character") or {}).get("id")) or "unknown").lower()
                existing = player_info_by_game.get((gid, pid))
                if existing and agent == "unknown":
                    agent = existing["agent"]
                player_info_by_game[(gid, pid)] = {
                    "name": str(p.get("name", existing["name"] if existing else pid)),
                    "team_id": tid or (existing["team_id"] if existing else ""),
                    "team_name": tname or (existing["team_name"] if existing else ""),
                    "side": side if side != "unknown" else (existing["side"] if existing else "unknown"),
                    "agent": agent,
                }
                if current_round_num > 0 and side != "unknown":
                    player_side_by_round[(gid, current_round_num, pid)] = side

    for env in stream_jsonl_zst(feed_path):
        occ_str = env.get("occurredAt", "")
        occ_ts = _parse_iso(occ_str)
        for ev in env.get("events", []):
            etype = ev.get("type", "")

            if etype == "grid-started-feed":
                active_game_id = None
                current_round_num = 0
                continue

            if etype == "series-!started-game":
                tgt_id = (ev.get("target") or {}).get("id") or (ev.get("actor") or {}).get("id")
                if tgt_id:
                    rolled_back_games.add(tgt_id)
                continue

            if etype == "series-started-game":
                actor = ev.get("actor") or {}
                state_games = (ev.get("seriesState") or {}).get("games") or []
                if state_games:
                    g = state_games[-1]
                    active_game_id = g.get("id")
                    m = g.get("map") or {}
                    active_map_name = str(m.get("name") or "unknown").lower()
                    map_bounds = m.get("bounds")
                    if map_bounds:
                        result.map_bounds_by_name[active_map_name] = map_bounds
                elif actor.get("id"):
                    active_game_id = actor["id"]
                current_round_num = 0
                player_heavy_weapon.clear()
                player_spawn_pos.clear()
                if state_games:
                    _sync_players_from_game(state_games[-1])
                continue

            # Update map_bounds / player roster whenever full state appears
            if ev.get("includesFullState") and ev.get("seriesState"):
                for g in ev["seriesState"].get("games") or []:
                    gid = g.get("id")
                    if gid and gid not in rolled_back_games and (valid_game_ids is None or gid in valid_game_ids):
                        m = g.get("map") or {}
                        if m.get("name") and m.get("bounds"):
                            result.map_bounds_by_name[str(m["name"]).lower()] = m["bounds"]
                        _sync_players_from_game(g)
                    if gid == active_game_id:
                        m = g.get("map") or {}
                        if m.get("name"):
                            active_map_name = str(m["name"]).lower()
                        if m.get("bounds"):
                            map_bounds = m["bounds"]

            if not active_game_id or active_game_id in rolled_back_games:
                continue
            if valid_game_ids is not None and active_game_id not in valid_game_ids:
                continue

            if etype == "game-started-round":
                _finalize_round_window(occ_ts)
                seg_delta = ((ev.get("actor") or {}).get("stateDelta") or {}).get("segments") or []
                if seg_delta:
                    current_round_num = int(seg_delta[-1].get("sequenceNumber") or (current_round_num + 1))
                else:
                    current_round_num += 1
                in_freezetime = True
                freezetime_ended_ts = 0.0
                round_started_ts = occ_ts
                player_heavy_weapon.clear()
                player_spawn_pos.clear()
                continue

            if etype == "round-started-freezetime":
                in_freezetime = True
                continue

            if etype == "round-ended-freezetime":
                in_freezetime = False
                freezetime_ended_ts = occ_ts
                ss = ev.get("seriesState") or {}
                for g in ss.get("games") or []:
                    if g.get("id") != active_game_id:
                        continue
                    for tm in g.get("teams") or []:
                        tid = str(tm.get("id", ""))
                        tname = str(tm.get("name", ""))
                        side = str(tm.get("side", "unknown"))
                        players = tm.get("players") or []
                        team_lv = sum(int(p.get("loadoutValue") or 0) for p in players)
                        econ = _econ_tier(team_lv, current_round_num)
                        team_econ_by_id[tid] = econ
                        for p in players:
                            pid = str(p.get("id", ""))
                            pname = str(p.get("name", ""))
                            agent = str(((p.get("character") or {}).get("id")) or "unknown").lower()
                            player_info_by_game[(active_game_id, pid)] = {
                                "name": pname,
                                "team_id": tid,
                                "team_name": tname,
                                "side": side,
                                "agent": agent,
                            }
                            player_side_by_round[(active_game_id, current_round_num, pid)] = side
                            items = [str(it.get("id", "")).lower() for it in ((p.get("inventory") or {}).get("items") or [])]
                            heavy = None
                            for cand in ("operator", "odin", "outlaw", "marshal"):
                                if cand in items:
                                    heavy = cand
                                    break
                            player_heavy_weapon[pid] = heavy
                            pos = p.get("position") or {}
                            sx = float(pos.get("x", 0.0))
                            sy = float(pos.get("y", 0.0))
                            player_spawn_pos[pid] = (sx, sy)
                            snx, sny = normalize_to_map(sx, sy, map_bounds)
                            rl = ParsedRoundLoadout(
                                series_id=series_meta.series_id,
                                game_id=active_game_id,
                                event_name=series_meta.event,
                                map_name=active_map_name,
                                round_num=current_round_num,
                                team_id=tid,
                                team_name=tname,
                                side=side,
                                player_id=pid,
                                player_name=pname,
                                agent=agent,
                                econ_tier=econ,
                                team_loadout_value=team_lv,
                                player_loadout_value=int(p.get("loadoutValue") or 0),
                                money=int(p.get("money") or 0),
                                primary_heavy=heavy,
                                spawn_x=sx,
                                spawn_y=sy,
                                spawn_nx=snx,
                                spawn_ny=sny,
                            )
                            result.loadouts.append(rl)
                            round_loadout_index[(active_game_id, current_round_num, pid)] = rl
                            if heavy in TRACKED_HIGH_IMPACT_WEAPONS:
                                result.weapon_obs.append(
                                    ParsedWeaponObservation(
                                        series_id=series_meta.series_id,
                                        game_id=active_game_id,
                                        event_name=series_meta.event,
                                        map_name=active_map_name,
                                        round_num=current_round_num,
                                        team_id=tid,
                                        team_name=tname,
                                        side=side,
                                        player_id=pid,
                                        player_name=pname,
                                        agent=agent,
                                        weapon=heavy,
                                        obs_kind="barrier_drop",
                                        time_bucket="buy_phase",
                                        round_elapsed_s=0.0,
                                        x=sx,
                                        y=sy,
                                        nx=snx,
                                        ny=sny,
                                        dist_from_spawn_cm=0.0,
                                        first_kill=False,
                                        econ_tier=econ,
                                        occurred_at=occ_str,
                                    )
                                )
                continue

            if etype == "team-won-round":
                winner_id = str((ev.get("actor") or {}).get("id", ""))
                for key, rl in round_loadout_index.items():
                    if key[0] == active_game_id and key[1] == current_round_num:
                        rl.round_won = (rl.team_id == winner_id)
                continue

            if etype == "game-ended-round":
                _finalize_round_window(occ_ts)
                continue

            # Mid-round pickups/drops for Operator & Odin handoff tracking
            if etype in ("player-pickedUp-item", "player-dropped-item") and not in_freezetime:
                actor = ev.get("actor") or {}
                pid = str(actor.get("id", ""))
                tgt_id = str((ev.get("target") or {}).get("id", "")).lower()
                info = player_info_by_game.get((active_game_id, pid))
                if tgt_id in TRACKED_HIGH_IMPACT_WEAPONS and info:
                    if etype == "player-pickedUp-item":
                        player_heavy_weapon[pid] = tgt_id
                        pos = ((actor.get("state") or {}).get("game") or {}).get("position")
                        if pos and "x" in pos and "y" in pos:
                            elapsed = (occ_ts - freezetime_ended_ts) if freezetime_ended_ts > 0 else 0.0
                            px, py = float(pos["x"]), float(pos["y"])
                            nx, ny = normalize_to_map(px, py, map_bounds)
                            sx, sy = player_spawn_pos.get(pid, (px, py))
                            result.weapon_obs.append(
                                ParsedWeaponObservation(
                                    series_id=series_meta.series_id,
                                    game_id=active_game_id,
                                    event_name=series_meta.event,
                                    map_name=active_map_name,
                                    round_num=current_round_num,
                                    team_id=info["team_id"],
                                    team_name=info["team_name"],
                                    side=info["side"],
                                    player_id=pid,
                                    player_name=info["name"],
                                    agent=info["agent"],
                                    weapon=tgt_id,
                                    obs_kind="pickup",
                                    time_bucket=_time_bucket(elapsed, False),
                                    round_elapsed_s=round(max(0.0, elapsed), 2),
                                    x=px,
                                    y=py,
                                    nx=nx,
                                    ny=ny,
                                    dist_from_spawn_cm=round(((px - sx) ** 2 + (py - sy) ** 2) ** 0.5, 1),
                                    first_kill=False,
                                    econ_tier=team_econ_by_id.get(info["team_id"], "unknown"),
                                    occurred_at=occ_str,
                                )
                            )
                    elif player_heavy_weapon.get(pid) == tgt_id:
                        player_heavy_weapon[pid] = None
                continue

            if etype == "player-used-ability":
                actor = ev.get("actor") or {}
                pid = str(actor.get("id", ""))
                ab_slug = str((ev.get("target") or {}).get("id") or "unknown").lower()
                info = player_info_by_game.get((active_game_id, pid))
                if not info:
                    ast = actor.get("state") or {}
                    info = {
                        "name": str(ast.get("name", pid)),
                        "team_id": str(ast.get("teamId", "")),
                        "team_name": str(ast.get("teamId", "")),
                        "side": str(ast.get("side", "unknown")),
                        "agent": "unknown",
                    }
                else:
                    ast = actor.get("state") or {}
                    if ast.get("side"):
                        info = {**info, "side": str(ast["side"])}
                sup = sup_by_event_id.get(ev.get("id", ""))
                grid_pos = ((actor.get("state") or {}).get("game") or {}).get("position")
                pose = resolve_cast_pose(sup, grid_pos)
                if not pose:
                    continue
                spec = classify_ability(ab_slug, info["agent"])
                proj = project_ability_landing(pose, spec)
                onx, ony = normalize_to_map(proj.origin_x, proj.origin_y, map_bounds)
                lnx, lny = normalize_to_map(proj.landing_x, proj.landing_y, map_bounds)
                elapsed = -1.0 if in_freezetime else max(0.0, occ_ts - freezetime_ended_ts)
                tb = _time_bucket(elapsed, in_freezetime)

                result.casts.append(
                    ParsedAbilityCast(
                        series_id=series_meta.series_id,
                        game_id=active_game_id,
                        event_id=ev.get("id", ""),
                        event_name=series_meta.event,
                        map_name=active_map_name,
                        round_num=current_round_num,
                        team_id=info["team_id"],
                        team_name=info["team_name"],
                        side=info["side"],
                        player_id=pid,
                        player_name=info["name"],
                        agent=info["agent"],
                        ability=spec.slug,
                        ability_display=spec.display_name,
                        tier=spec.tier,
                        time_bucket=tb,
                        round_elapsed_s=round(elapsed, 2),
                        in_freezetime=in_freezetime,
                        in_grid=True,
                        origin_x=round(proj.origin_x, 1),
                        origin_y=round(proj.origin_y, 1),
                        landing_x=round(proj.landing_x, 1),
                        landing_y=round(proj.landing_y, 1),
                        origin_nx=onx,
                        origin_ny=ony,
                        landing_nx=lnx,
                        landing_ny=lny,
                        view_x=round(pose.view_x, 4),
                        view_y=round(pose.view_y, 4),
                        distance_cm=proj.distance_cm,
                        projection_mode=proj.projection_mode,
                        confidence=proj.confidence,
                        quality=pose.quality,
                        is_low_rate_1hz=pose.is_low_rate_1hz,
                        occurred_at=occ_str,
                    )
                )
                if spec.projection == "ballistic" and not in_freezetime:
                    recent_throw_casts[(active_game_id, pid, spec.slug)] = (occ_ts, proj)

                # Also record position sample if player is currently holding Operator/Odin in live round
                held = player_heavy_weapon.get(pid)
                if not in_freezetime and held in TRACKED_HIGH_IMPACT_WEAPONS:
                    sx, sy = player_spawn_pos.get(pid, (pose.x, pose.y))
                    result.weapon_obs.append(
                        ParsedWeaponObservation(
                            series_id=series_meta.series_id,
                            game_id=active_game_id,
                            event_name=series_meta.event,
                            map_name=active_map_name,
                            round_num=current_round_num,
                            team_id=info["team_id"],
                            team_name=info["team_name"],
                            side=info["side"],
                            player_id=pid,
                            player_name=info["name"],
                            agent=info["agent"],
                            weapon=held,
                            obs_kind="ability_while_holding",
                            time_bucket=tb,
                            round_elapsed_s=round(elapsed, 2),
                            x=round(pose.x, 1),
                            y=round(pose.y, 1),
                            nx=onx,
                            ny=ony,
                            dist_from_spawn_cm=round(((pose.x - sx) ** 2 + (pose.y - sy) ** 2) ** 0.5, 1),
                            first_kill=False,
                            econ_tier=team_econ_by_id.get(info["team_id"], "unknown"),
                            occurred_at=occ_str,
                        )
                    )
                continue

            if etype == "player-completed-plantBomb":
                p_pos = (((ev.get("actor") or {}).get("state") or {}).get("game") or {}).get("position")
                if p_pos and "x" in p_pos and "y" in p_pos and active_map_name != "unknown":
                    pnx, pny = normalize_to_map(float(p_pos["x"]), float(p_pos["y"]), map_bounds)
                    result.bomb_plants.append(ParsedBombPlant(map_name=active_map_name, nx=pnx, ny=pny))
                continue

            if etype == "player-damaged-player" and not in_freezetime:
                actor = ev.get("actor") or {}
                target = ev.get("target") or {}
                pid = str(actor.get("id", ""))
                sources = (((actor.get("stateDelta") or {}).get("game") or {}).get("damageDealtSources")) or []
                t_pos = ((target.get("state") or {}).get("game") or {}).get("position")
                if t_pos and "x" in t_pos and "y" in t_pos:
                    for src in sources:
                        sname = str((src.get("source") or {}).get("name", "")).lower()
                        key = (active_game_id, pid, sname)
                        if key in recent_throw_casts:
                            cast_ts, proj = recent_throw_casts[key]
                            dt = occ_ts - cast_ts
                            if 0.15 <= dt <= 4.0:
                                dx, dy = float(t_pos["x"]), float(t_pos["y"])
                                err = ((proj.landing_x - dx) ** 2 + (proj.landing_y - dy) ** 2) ** 0.5
                                result.calibrations.append(
                                    ParsedCalibrationPair(
                                        ability=sname,
                                        origin_x=round(proj.origin_x, 1),
                                        origin_y=round(proj.origin_y, 1),
                                        predicted_x=round(proj.landing_x, 1),
                                        predicted_y=round(proj.landing_y, 1),
                                        damage_x=round(dx, 1),
                                        damage_y=round(dy, 1),
                                        error_cm=round(err, 1),
                                        map_name=active_map_name,
                                    )
                                )
                                del recent_throw_casts[key]
                continue

            if etype == "player-killed-player" and not in_freezetime:
                actor = ev.get("actor") or {}
                target = ev.get("target") or {}
                elapsed = max(0.0, occ_ts - freezetime_ended_ts) if freezetime_ended_ts > 0 else 0.0
                tb = _time_bucket(elapsed, False)

                # Killer weapon observation
                apid = str(actor.get("id", ""))
                r_delta = ((actor.get("stateDelta") or {}).get("round") or {})
                w_kills = r_delta.get("weaponKills") or {}
                is_fk = bool(r_delta.get("firstKill"))
                a_pos = ((actor.get("state") or {}).get("game") or {}).get("position")
                a_info = player_info_by_game.get((active_game_id, apid))
                if a_pos and "x" in a_pos and "y" in a_pos and a_info:
                    for wk in w_kills:
                        w_slug = str(wk).lower()
                        if w_slug in TRACKED_HIGH_IMPACT_WEAPONS:
                            px, py = float(a_pos["x"]), float(a_pos["y"])
                            nx, ny = normalize_to_map(px, py, map_bounds)
                            sx, sy = player_spawn_pos.get(apid, (px, py))
                            info = a_info
                            result.weapon_obs.append(
                                ParsedWeaponObservation(
                                    series_id=series_meta.series_id,
                                    game_id=active_game_id,
                                    event_name=series_meta.event,
                                    map_name=active_map_name,
                                    round_num=current_round_num,
                                    team_id=info["team_id"],
                                    team_name=info["team_name"],
                                    side=info["side"],
                                    player_id=apid,
                                    player_name=info["name"],
                                    agent=info["agent"],
                                    weapon=w_slug,
                                    obs_kind="kill",
                                    time_bucket=tb,
                                    round_elapsed_s=round(elapsed, 2),
                                    x=px,
                                    y=py,
                                    nx=nx,
                                    ny=ny,
                                    dist_from_spawn_cm=round(((px - sx) ** 2 + (py - sy) ** 2) ** 0.5, 1),
                                    first_kill=is_fk,
                                    econ_tier=team_econ_by_id.get(info["team_id"], "unknown"),
                                    occurred_at=occ_str,
                                )
                            )

                # Victim holding Operator/Odin at time of death
                tpid = str(target.get("id", ""))
                held_v = player_heavy_weapon.get(tpid)
                t_pos = ((target.get("state") or {}).get("game") or {}).get("position")
                t_info = player_info_by_game.get((active_game_id, tpid))
                if held_v in TRACKED_HIGH_IMPACT_WEAPONS and t_pos and "x" in t_pos and "y" in t_pos and t_info:
                    px, py = float(t_pos["x"]), float(t_pos["y"])
                    nx, ny = normalize_to_map(px, py, map_bounds)
                    sx, sy = player_spawn_pos.get(tpid, (px, py))
                    info = t_info
                    result.weapon_obs.append(
                        ParsedWeaponObservation(
                            series_id=series_meta.series_id,
                            game_id=active_game_id,
                            event_name=series_meta.event,
                            map_name=active_map_name,
                            round_num=current_round_num,
                            team_id=info["team_id"],
                            team_name=info["team_name"],
                            side=info["side"],
                            player_id=tpid,
                            player_name=info["name"],
                            agent=info["agent"],
                            weapon=held_v,
                            obs_kind="death",
                            time_bucket=tb,
                            round_elapsed_s=round(elapsed, 2),
                            x=px,
                            y=py,
                            nx=nx,
                            ny=ny,
                            dist_from_spawn_cm=round(((px - sx) ** 2 + (py - sy) ** 2) ** 0.5, 1),
                            first_kill=False,
                            econ_tier=team_econ_by_id.get(info["team_id"], "unknown"),
                            occurred_at=occ_str,
                        )
                    )
                    player_heavy_weapon[tpid] = None

    # Second pass: match `in_grid: false` buy-phase/signature supplement casts into round windows
    if sup_unlinked and round_windows:
        for row in sup_unlinked:
            gid = str(row.get("game_id", ""))
            pid = str(row.get("player_id", ""))
            ts = _parse_iso(row.get("occurred_at"))
            info = player_info_by_game.get((gid, pid))
            if not info:
                continue
            matched = None
            for w_start, w_end, w_gid, w_map, w_rnum, w_bounds in round_windows:
                if w_gid == gid and w_start <= ts <= w_end:
                    matched = (w_map, w_rnum, w_bounds)
                    break
            if not matched:
                continue
            w_map, w_rnum, w_bounds = matched
            side = player_side_by_round.get((gid, w_rnum, pid), info["side"])
            pose = resolve_cast_pose(row)
            if not pose:
                continue
            spec = classify_ability(row.get("ability"), info["agent"])
            proj = project_ability_landing(pose, spec)
            onx, ony = normalize_to_map(proj.origin_x, proj.origin_y, w_bounds)
            lnx, lny = normalize_to_map(proj.landing_x, proj.landing_y, w_bounds)
            result.casts.append(
                ParsedAbilityCast(
                    series_id=series_meta.series_id,
                    game_id=gid,
                    event_id=f"sup-{pid}-{row.get('occurred_at', '')}",
                    event_name=series_meta.event,
                    map_name=w_map,
                    round_num=w_rnum,
                    team_id=info["team_id"],
                    team_name=info["team_name"],
                    side=side,
                    player_id=pid,
                    player_name=info["name"],
                    agent=info["agent"],
                    ability=spec.slug,
                    ability_display=spec.display_name,
                    tier=spec.tier,
                    time_bucket="buy_phase",
                    round_elapsed_s=-1.0,
                    in_freezetime=True,
                    in_grid=False,
                    origin_x=round(proj.origin_x, 1),
                    origin_y=round(proj.origin_y, 1),
                    landing_x=round(proj.landing_x, 1),
                    landing_y=round(proj.landing_y, 1),
                    origin_nx=onx,
                    origin_ny=ony,
                    landing_nx=lnx,
                    landing_ny=lny,
                    view_x=round(pose.view_x, 4),
                    view_y=round(pose.view_y, 4),
                    distance_cm=proj.distance_cm,
                    projection_mode=proj.projection_mode,
                    confidence=proj.confidence,
                    quality=pose.quality,
                    is_low_rate_1hz=pose.is_low_rate_1hz,
                    occurred_at=str(row.get("occurred_at", "")),
                )
            )

    result.valid_games_count = len({c.game_id for c in result.casts} | {l.game_id for l in result.loadouts})
    return result
