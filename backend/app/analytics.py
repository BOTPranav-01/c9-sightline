"""Spatial clustering, Operator/Odin profiling, evidence-backed insight generation, and Cloud9 Anti-Strat engine."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import asdict
from typing import Any

from .ability_catalog import TIER_LABELS, TIER_PRIORITY
from .parser import (
    ParsedAbilityCast,
    ParsedCalibrationPair,
    ParsedRoundLoadout,
    ParsedSeriesResult,
    ParsedWeaponObservation,
)


def _compute_spawn_axis(
    loadouts: list[ParsedRoundLoadout],
    map_name: str,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Compute defender and attacker spawn centroids in normalized [0,1] map space."""
    def_pts = [(l.spawn_nx, l.spawn_ny) for l in loadouts if l.map_name == map_name and l.side == "defender"]
    atk_pts = [(l.spawn_nx, l.spawn_ny) for l in loadouts if l.map_name == map_name and l.side == "attacker"]
    if not def_pts:
        def_pts = [(0.5, 0.15)]
    if not atk_pts:
        atk_pts = [(0.5, 0.85)]
    def_c = (sum(p[0] for p in def_pts) / len(def_pts), sum(p[1] for p in def_pts) / len(def_pts))
    atk_c = (sum(p[0] for p in atk_pts) / len(atk_pts), sum(p[1] for p in atk_pts) / len(atk_pts))
    return def_c, atk_c


def classify_tactical_zone(
    nx: float,
    ny: float,
    def_spawn: tuple[float, float],
    atk_spawn: tuple[float, float],
    side: str = "defender",
) -> tuple[str, str]:
    """Classify a normalized point into (posture, readable_zone_label) relative to spawn axis.

    Works uniformly across all 13 VALORANT maps including newer 2025-2026 maps (Corrode, Summit).
    """
    vx = atk_spawn[0] - def_spawn[0]
    vy = atk_spawn[1] - def_spawn[1]
    axis_len2 = vx * vx + vy * vy
    if axis_len2 < 1e-6:
        return ("anchor", "Center Sector")

    # Projection t along Defender -> Attacker axis (0 = Def spawn, 1 = Atk spawn)
    px = nx - def_spawn[0]
    py = ny - def_spawn[1]
    t = (px * vx + py * vy) / axis_len2
    # Signed lateral offset perpendicular to axis (cross product)
    axis_len = math.sqrt(axis_len2)
    lat = (px * (-vy) + py * vx) / axis_len2

    depth = t if side == "defender" else (1.0 - t)
    if depth >= 0.42:
        posture = "aggressive_forward"
        depth_lbl = "Forward"
    elif depth >= 0.22:
        posture = "mid_choke"
        depth_lbl = "Mid-Choke"
    else:
        posture = "site_anchor"
        depth_lbl = "Site/Anchor"

    if lat < -0.14:
        lane_lbl = "Left Lane"
    elif lat > 0.14:
        lane_lbl = "Right Lane"
    else:
        lane_lbl = "Center/Mid"

    # Also include compass sector for clarity
    return (posture, f"{depth_lbl} {lane_lbl} ({int(round(nx * 100))}, {int(round(ny * 100))})")


def cluster_points(
    points: list[dict[str, Any]],
    x_key: str,
    y_key: str,
    eps: float = 0.065,
) -> list[dict[str, Any]]:
    """Greedy density-ordered spatial clustering on normalized [0, 1] map coordinates."""
    if not points:
        return []

    n = len(points)
    neighbors_count = []
    for i in range(n):
        xi, yi = points[i][x_key], points[i][y_key]
        cnt = sum(1 for j in range(n) if math.hypot(xi - points[j][x_key], yi - points[j][y_key]) <= eps)
        neighbors_count.append(cnt)

    order = sorted(range(n), key=lambda i: neighbors_count[i], reverse=True)
    assigned = [False] * n
    clusters: list[dict[str, Any]] = []

    for seed_idx in order:
        if assigned[seed_idx]:
            continue
        sx, sy = points[seed_idx][x_key], points[seed_idx][y_key]
        members = []
        for j in range(n):
            if not assigned[j] and math.hypot(sx - points[j][x_key], sy - points[j][y_key]) <= eps:
                assigned[j] = True
                members.append(points[j])
        if not members:
            continue
        cx = sum(m[x_key] for m in members) / len(members)
        cy = sum(m[y_key] for m in members) / len(members)
        clusters.append({
            "cx": round(cx, 4),
            "cy": round(cy, 4),
            "count": len(members),
            "members": members,
        })

    clusters.sort(key=lambda c: c["count"], reverse=True)
    return clusters


def build_team_scouting_report(
    team_id: str,
    team_name: str,
    parsed_series: list[ParsedSeriesResult],
    filters: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    """Build complete Category 1 tactical scouting & Operator profile report for a team."""
    flt = filters or {}
    f_map = (flt.get("map_name") or "").lower() or None
    f_side = (flt.get("side") or "").lower() or None
    f_player = flt.get("player_id") or None
    f_agent = (flt.get("agent") or "").lower() or None
    f_tier = (flt.get("tier") or "").lower() or None
    f_ability = (flt.get("ability") or "").lower() or None
    f_time = flt.get("time_bucket") or None
    f_event = flt.get("event_name") or None
    f_weapon = (flt.get("weapon") or "operator").lower()
    include_buy = (flt.get("include_buy_phase", "true") or "true").lower() == "true"

    all_casts: list[ParsedAbilityCast] = []
    all_loadouts: list[ParsedRoundLoadout] = []
    all_wobs: list[ParsedWeaponObservation] = []
    all_calibs: list[ParsedCalibrationPair] = []
    all_plants = []
    bounds_map: dict[str, dict[str, Any]] = {}

    for sr in parsed_series:
        bounds_map.update(sr.map_bounds_by_name)
        all_casts.extend(sr.casts)
        all_loadouts.extend(sr.loadouts)
        all_wobs.extend(sr.weapon_obs)
        all_calibs.extend(sr.calibrations)
        all_plants.extend(getattr(sr, "bomb_plants", []))

    # Filter loadouts to target team + structural filters
    team_loadouts = [
        l for l in all_loadouts
        if l.team_id == team_id
        and (not f_map or l.map_name == f_map)
        and (not f_side or l.side == f_side)
        and (not f_event or l.event_name == f_event)
    ]

    # Unique rounds played by target team under current map/side/event filter
    eligible_round_keys = {(l.series_id, l.game_id, l.round_num, l.map_name) for l in team_loadouts}
    total_rounds = len(eligible_round_keys)
    total_games = len({(l.series_id, l.game_id) for l in team_loadouts})
    total_series = len({l.series_id for l in team_loadouts})

    # Available filter facets from unfiltered team data
    team_all_loadouts = [l for l in all_loadouts if l.team_id == team_id]
    facets = {
        "maps": sorted({l.map_name for l in team_all_loadouts if l.map_name != "unknown"}),
        "events": sorted({l.event_name for l in team_all_loadouts}),
        "players": sorted(
            {
                (l.player_id, l.player_name)
                for l in team_all_loadouts
                if not f_map or l.map_name == f_map
            },
            key=lambda x: x[1].lower(),
        ),
        "agents": sorted({l.agent for l in team_all_loadouts if l.agent != "unknown"}),
    }

    # Pick active map for 2D radar visualization (explicit filter or most-played map)
    map_round_counts = Counter(k[3] for k in eligible_round_keys)
    active_map = f_map or (map_round_counts.most_common(1)[0][0] if map_round_counts else "ascent")

    # Compute spawn axis per map (using all loadouts on that map for accurate team spawns)
    def_spawn, atk_spawn = _compute_spawn_axis(all_loadouts, active_map)

    # Filter ability casts
    filtered_casts = [
        c for c in all_casts
        if c.team_id == team_id
        and (not f_map or c.map_name == f_map)
        and (not f_side or c.side == f_side)
        and (not f_player or c.player_id == f_player)
        and (not f_agent or c.agent == f_agent)
        and (not f_tier or c.tier == f_tier)
        and (not f_ability or c.ability == f_ability)
        and (not f_time or c.time_bucket == f_time)
        and (not f_event or c.event_name == f_event)
        and (include_buy or not c.in_freezetime)
    ]

    # Sort casts by tier priority (Placeable first!) then timestamp
    filtered_casts.sort(key=lambda c: (TIER_PRIORITY.get(c.tier, 9), c.occurred_at))

    # Tier breakdown counts
    tier_counts = Counter(c.tier for c in filtered_casts)
    ability_counts = Counter((c.ability, c.ability_display, c.tier, c.agent) for c in filtered_casts)

    # Cluster casts on active_map by tier+ability so Sentinel traps cluster cleanly
    radar_casts = [c for c in filtered_casts if c.map_name == active_map]
    radar_rounds = len({(c.series_id, c.game_id, c.round_num) for c in team_loadouts if c.map_name == active_map}) or 1

    cast_dicts = [
        {
            "event_id": c.event_id,
            "series_id": c.series_id,
            "game_id": c.game_id,
            "event_name": c.event_name,
            "map_name": c.map_name,
            "round_num": c.round_num,
            "side": c.side,
            "player_id": c.player_id,
            "player_name": c.player_name,
            "agent": c.agent,
            "ability": c.ability,
            "ability_display": c.ability_display,
            "tier": c.tier,
            "time_bucket": c.time_bucket,
            "round_elapsed_s": c.round_elapsed_s,
            "in_freezetime": c.in_freezetime,
            "in_grid": c.in_grid,
            "origin_nx": c.origin_nx,
            "origin_ny": c.origin_ny,
            "landing_nx": c.landing_nx,
            "landing_ny": c.landing_ny,
            "confidence": c.confidence,
            "quality": c.quality,
            "is_low_rate_1hz": c.is_low_rate_1hz,
            "projection_mode": c.projection_mode,
            "occurred_at": c.occurred_at,
        }
        for c in radar_casts
    ]

    # Cluster utility by tier (placeables get tighter clustering eps=0.055)
    utility_clusters: list[dict[str, Any]] = []
    by_tier_ability: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for cd in cast_dicts:
        by_tier_ability[(cd["tier"], cd["ability"])].append(cd)

    cluster_seq = 0
    for (tier, ab_slug), pts in by_tier_ability.items():
        eps = 0.055 if tier == "placeable" else 0.072
        for cl in cluster_points(pts, "landing_nx", "landing_ny", eps=eps):
            if cl["count"] < 2 and len(pts) >= 4:
                continue
            cluster_seq += 1
            members = cl["members"]
            unique_rounds = {(m["series_id"], m["game_id"], m["round_num"]) for m in members}
            dominant_side = Counter(m["side"] for m in members).most_common(1)[0][0]
            dominant_time = Counter(m["time_bucket"] for m in members).most_common(1)[0][0]
            dominant_player = Counter(m["player_name"] for m in members).most_common(1)[0][0]

            # Denominator: rounds on this map + dominant_side where this agent was played (fall back to all side rounds)
            agent_name = members[0]["agent"]
            agent_side_rounds = len({
                (l.series_id, l.game_id, l.round_num)
                for l in team_loadouts
                if l.map_name == active_map
                and l.side == dominant_side
                and (l.agent == agent_name or agent_name == "unknown")
            })
            if agent_side_rounds == 0:
                agent_side_rounds = len({
                    (l.series_id, l.game_id, l.round_num)
                    for l in team_loadouts
                    if l.map_name == active_map and l.side == dominant_side
                }) or radar_rounds
            agent_rounds = agent_side_rounds
            _, zone_lbl = classify_tactical_zone(cl["cx"], cl["cy"], def_spawn, atk_spawn, dominant_side)

            avg_ox = round(sum(m["origin_nx"] for m in members) / len(members), 4)
            avg_oy = round(sum(m["origin_ny"] for m in members) / len(members), 4)

            utility_clusters.append({
                "cluster_id": f"u-{cluster_seq}",
                "tier": tier,
                "tier_label": TIER_LABELS.get(tier, tier),
                "ability": ab_slug,
                "ability_display": members[0]["ability_display"],
                "agent": agent_name,
                "dominant_player": dominant_player,
                "dominant_side": dominant_side,
                "dominant_time_bucket": dominant_time,
                "cx": cl["cx"],
                "cy": cl["cy"],
                "avg_origin_nx": avg_ox,
                "avg_origin_ny": avg_oy,
                "zone_label": zone_lbl,
                "cast_count": cl["count"],
                "rounds_count": len(unique_rounds),
                "eligible_rounds": agent_rounds,
                "round_rate_pct": round(100.0 * len(unique_rounds) / max(agent_rounds, 1), 1),
                "avg_confidence": round(sum(m["confidence"] for m in members) / len(members), 2),
                "evidence": [
                    {
                        "series_id": m["series_id"],
                        "event_name": m["event_name"],
                        "round_num": m["round_num"],
                        "player_name": m["player_name"],
                        "side": m["side"],
                        "time_bucket": m["time_bucket"],
                        "round_elapsed_s": m["round_elapsed_s"],
                        "quality": m["quality"],
                        "occurred_at": m["occurred_at"],
                    }
                    for m in members[:20]
                ],
            })

    utility_clusters.sort(
        key=lambda x: (TIER_PRIORITY.get(x["tier"], 9), -x["rounds_count"], -x["cast_count"])
    )

    # --- OPERATOR & HIGH-IMPACT WEAPON PROFILER ---
    weapon_loadouts = [
        l for l in team_loadouts
        if l.primary_heavy == f_weapon
        and (not f_player or l.player_id == f_player)
        and (not f_agent or l.agent == f_agent)
    ]
    weapon_rounds_set = {(l.series_id, l.game_id, l.round_num) for l in weapon_loadouts}
    full_buy_rounds = len({(l.series_id, l.game_id, l.round_num) for l in team_loadouts if l.econ_tier == "full_buy"})

    # All tracked weapons summary (Operator, Odin, Outlaw, Marshal) for team overview
    weapon_buy_summary = []
    for w_slug in ("operator", "odin", "outlaw", "marshal"):
        w_ls = [l for l in team_loadouts if l.primary_heavy == w_slug]
        w_rds = len({(l.series_id, l.game_id, l.round_num) for l in w_ls})
        w_wins = len({(l.series_id, l.game_id, l.round_num) for l in w_ls if l.round_won is True})
        top_holders = Counter((l.player_name, l.agent) for l in w_ls).most_common(3)
        weapon_buy_summary.append({
            "weapon": w_slug,
            "rounds_bought": w_rds,
            "round_share_pct": round(100.0 * w_rds / max(total_rounds, 1), 1),
            "full_buy_share_pct": round(100.0 * w_rds / max(full_buy_rounds, 1), 1) if w_slug in ("operator", "odin") else None,
            "win_rate_pct": round(100.0 * w_wins / max(w_rds, 1), 1) if w_rds else 0.0,
            "top_holders": [{"player": p, "agent": a, "rounds": c} for (p, a), c in top_holders],
        })

    # Economy tier breakdown for selected weapon
    econ_breakdown = Counter(l.econ_tier for l in weapon_loadouts)
    # Player / Agent possession shifts (who uses the weapon across maps/series)
    holder_breakdown = Counter((l.player_name, l.agent, l.side) for l in weapon_loadouts)

    # Spatial + Timing observations for selected weapon on active_map (exclude barrier_drop spawn points from live angle clusters)
    team_wobs = [
        w for w in all_wobs
        if w.team_id == team_id
        and w.weapon == f_weapon
        and w.obs_kind != "barrier_drop"
        and (not f_map or w.map_name == f_map)
        and (not f_side or w.side == f_side)
        and (not f_player or w.player_id == f_player)
        and (not f_agent or w.agent == f_agent)
        and (not f_event or w.event_name == f_event)
    ]
    radar_wobs = [w for w in team_wobs if w.map_name == active_map]

    # Time-window x posture breakdown (0-20s, 20-40s, 40s+)
    time_posture_stats: dict[str, dict[str, int]] = {
        "0-20s": {"aggressive_forward": 0, "mid_choke": 0, "site_anchor": 0, "total": 0},
        "20-40s": {"aggressive_forward": 0, "mid_choke": 0, "site_anchor": 0, "total": 0},
        "40s+": {"aggressive_forward": 0, "mid_choke": 0, "site_anchor": 0, "total": 0},
    }
    wob_points = []
    for w in team_wobs:
        d_spawn, a_spawn = _compute_spawn_axis(all_loadouts, w.map_name)
        posture, z_lbl = classify_tactical_zone(w.nx, w.ny, d_spawn, a_spawn, w.side)
        if w.time_bucket in time_posture_stats:
            time_posture_stats[w.time_bucket][posture] += 1
            time_posture_stats[w.time_bucket]["total"] += 1
        if w.map_name == active_map:
            wob_points.append({
                "series_id": w.series_id,
                "game_id": w.game_id,
                "event_name": w.event_name,
                "round_num": w.round_num,
                "player_name": w.player_name,
                "agent": w.agent,
                "side": w.side,
                "weapon": w.weapon,
                "obs_kind": w.obs_kind,
                "time_bucket": w.time_bucket,
                "round_elapsed_s": w.round_elapsed_s,
                "nx": w.nx,
                "ny": w.ny,
                "posture": posture,
                "zone_label": z_lbl,
                "first_kill": w.first_kill,
                "econ_tier": w.econ_tier,
                "occurred_at": w.occurred_at,
            })

    weapon_clusters = []
    for idx, cl in enumerate(cluster_points(wob_points, "nx", "ny", eps=0.07), start=1):
        members = cl["members"]
        dom_side = Counter(m["side"] for m in members).most_common(1)[0][0]
        dom_posture = Counter(m["posture"] for m in members).most_common(1)[0][0]
        dom_tb = Counter(m["time_bucket"] for m in members).most_common(1)[0][0]
        _, z_lbl = classify_tactical_zone(cl["cx"], cl["cy"], def_spawn, atk_spawn, dom_side)
        kills_n = sum(1 for m in members if m["obs_kind"] == "kill")
        fk_n = sum(1 for m in members if m["first_kill"])
        weapon_clusters.append({
            "cluster_id": f"w-{idx}",
            "cx": cl["cx"],
            "cy": cl["cy"],
            "zone_label": z_lbl,
            "posture": dom_posture,
            "dominant_side": dom_side,
            "dominant_time_bucket": dom_tb,
            "obs_count": cl["count"],
            "kills": kills_n,
            "first_kills": fk_n,
            "rounds_count": len({(m["series_id"], m["game_id"], m["round_num"]) for m in members}),
            "evidence": members[:15],
        })

    # Empirical Bomb Site Zones from real player-completed-plantBomb telemetry
    map_plant_pts = [{"nx": p.nx, "ny": p.ny} for p in all_plants if p.map_name == active_map]
    site_clusters_raw = cluster_points(map_plant_pts, "nx", "ny", eps=0.095)
    site_zones = []
    # Sort clusters left-to-right (x) then assign Site 1..3 so labels stay stable across filter changes
    stable_sites = sorted([sc for sc in site_clusters_raw if sc["count"] >= 2][:3], key=lambda s: s["cx"])
    for idx, sc in enumerate(stable_sites, start=1):
        site_zones.append({
            "label": f"PLANT ZONE {idx}",
            "cx": sc["cx"],
            "cy": sc["cy"],
            "plants": sc["count"],
        })

    # Calibration & data fidelity stats (uncalibrated vs per-ability fitted throw scaling)
    low_rate_casts = sum(1 for c in filtered_casts if c.is_low_rate_1hz)
    calib_errs = [c.error_cm / 100.0 for c in all_calibs]
    by_ab_ratios: dict[str, list[float]] = defaultdict(list)
    for c in all_calibs:
        pred_r = math.hypot(c.predicted_x - c.origin_x, c.predicted_y - c.origin_y)
        act_r = math.hypot(c.damage_x - c.origin_x, c.damage_y - c.origin_y)
        if pred_r > 150.0:
            by_ab_ratios[c.ability].append(max(0.45, min(1.35, act_r / pred_r)))
    fitted_scales = {
        ab: round(sorted(ratios)[len(ratios) // 2], 3)
        for ab, ratios in by_ab_ratios.items()
        if len(ratios) >= 2
    }
    fitted_errs: list[float] = []
    for c in all_calibs:
        scale = fitted_scales.get(c.ability, 1.0)
        fx = c.origin_x + (c.predicted_x - c.origin_x) * scale
        fy = c.origin_y + (c.predicted_y - c.origin_y) * scale
        fitted_errs.append(math.hypot(fx - c.damage_x, fy - c.damage_y) / 100.0)

    calib_stats = {
        "damage_calibration_samples": len(calib_errs),
        "median_error_m": round(float(sorted(calib_errs)[len(calib_errs) // 2]), 2) if calib_errs else None,
        "fitted_median_error_m": round(float(sorted(fitted_errs)[len(fitted_errs) // 2]), 2) if fitted_errs else None,
        "fitted_abilities": len(fitted_scales),
        "mean_error_m": round(sum(calib_errs) / len(calib_errs), 2) if calib_errs else None,
    }

    # --- EVIDENCE-BACKED TACTICAL INSIGHTS & CLOUD9 ANTI-STRAT ENGINE ---
    insights: list[dict[str, Any]] = []
    anti_strats: list[dict[str, Any]] = []

    # 1) Top Sentinel / Placeable Utility Insight
    for uc in utility_clusters[:5]:
        if uc["round_rate_pct"] >= 25.0 and uc["rounds_count"] >= 2:
            insights.append({
                "id": f"ins-{uc['cluster_id']}",
                "category": "utility",
                "tier": uc["tier"],
                "cluster_id": uc["cluster_id"],
                "headline": (
                    f"{uc['dominant_player']} ({uc['agent'].title()}) deploys {uc['ability_display']} "
                    f"at {uc['zone_label']} in {uc['round_rate_pct']}% of {uc['dominant_side'].title()} rounds"
                ),
                "evidence_stat": f"{uc['rounds_count']}/{uc['eligible_rounds']} rounds • {uc['dominant_time_bucket']} • {active_map.title()}",
                "confidence": uc["avg_confidence"],
            })
            if uc["tier"] == "placeable" and uc["round_rate_pct"] >= 45.0:
                anti_strats.append({
                    "target": f"{uc['agent'].title()} {uc['ability_display']} Anchor",
                    "trigger": f"{uc['round_rate_pct']}% setup rate ({uc['rounds_count']}/{uc['eligible_rounds']} rds) at {uc['zone_label']}",
                    "counter_play": (
                        f"Pre-clear {uc['zone_label']} with Sova Shock/Raze Paint Shells or fake pressure early "
                        f"before pivoting away from {uc['dominant_player']}'s anchor zone."
                    ),
                    "priority": "HIGH" if uc["round_rate_pct"] >= 60.0 else "MEDIUM",
                })

    # 2) Operator / Heavy Weapon Timing & Posture Insight
    t0 = time_posture_stats["0-20s"]
    t1 = time_posture_stats["20-40s"]
    if t0["total"] >= 3:
        agg_0_20_pct = round(100.0 * t0["aggressive_forward"] / t0["total"], 1)
        agg_20_40_pct = round(100.0 * t1["aggressive_forward"] / max(t1["total"], 1), 1) if t1["total"] else 0.0
        top_op = holder_breakdown.most_common(1)[0] if holder_breakdown else (("Primary Sniper", "jett", "defender"), 0)
        insights.append({
            "id": "ins-op-timing",
            "category": "weapon",
            "tier": "weapon",
            "cluster_id": weapon_clusters[0]["cluster_id"] if weapon_clusters else None,
            "headline": (
                f"{team_name}'s {top_op[0][0]} ({top_op[0][1].title()}) holds Aggressive Forward angles with "
                f"{f_weapon.title()} in {agg_0_20_pct}% of 0-20s windows vs {agg_20_40_pct}% in 20-40s"
            ),
            "evidence_stat": f"{t0['aggressive_forward']}/{t0['total']} early-round samples • {len(weapon_rounds_set)} {f_weapon.title()} rounds",
            "confidence": 0.9,
        })
        if agg_0_20_pct >= 40.0:
            anti_strats.append({
                "target": f"Early {f_weapon.title()} Peek (0-20s)",
                "trigger": f"{agg_0_20_pct}% aggressive forward rate in opening 20s ({t0['aggressive_forward']}/{t0['total']} obs)",
                "counter_play": (
                    f"Respect the 0-18s {f_weapon.title()} duel: invest 1 flash/recon drone to force reposition, "
                    f"then re-hit after 25s when forward presence drops to {agg_20_40_pct}%."
                ),
                "priority": "HIGH",
            })

    # 3) Weapon Economy Shift / Handoff Insight
    op_pickups = [w for w in team_wobs if w.obs_kind == "pickup"]
    if op_pickups:
        insights.append({
            "id": "ins-op-handoff",
            "category": "economy",
            "tier": "weapon",
            "cluster_id": None,
            "headline": f"{len(op_pickups)} mid-round {f_weapon.title()} pickups/transfers detected across {total_games} maps",
            "evidence_stat": f"Top recipient: {Counter(w.player_name for w in op_pickups).most_common(1)[0][0]}",
            "confidence": 0.92,
        })

    if not anti_strats:
        anti_strats.append({
            "target": "Balanced Default Distribution",
            "trigger": f"No single utility zone exceeded 45% threshold across {total_rounds} analyzed rounds",
            "counter_play": "Use mid-round info probes (drone/prowler) at 0:25-0:40 to force utility commits before executing.",
            "priority": "MEDIUM",
        })

    return {
        "team": {"team_id": team_id, "team_name": team_name, "is_cloud9": "cloud9" in team_name.lower()},
        "active_map": active_map,
        "map_bounds": bounds_map.get(active_map),
        "spawn_axis": {"defender": def_spawn, "attacker": atk_spawn},
        "site_zones": site_zones,
        "sample_summary": {
            "series_count": total_series,
            "games_count": total_games,
            "rounds_count": total_rounds,
            "casts_count": len(filtered_casts),
            "radar_casts_count": len(cast_dicts),
            "low_rate_1hz_casts": low_rate_casts,
            "calibration": calib_stats,
        },
        "facets": facets,
        "tier_breakdown": [
            {"tier": t, "label": TIER_LABELS[t], "count": tier_counts.get(t, 0)}
            for t in sorted(TIER_PRIORITY, key=lambda k: TIER_PRIORITY[k])
        ],
        "top_abilities": [
            {"ability": ab, "display": disp, "tier": t, "agent": ag, "count": cnt}
            for (ab, disp, t, ag), cnt in ability_counts.most_common(14)
        ],
        "utility_clusters": utility_clusters[:24],
        "radar_casts": cast_dicts[:450],
        "weapon_profiler": {
            "selected_weapon": f_weapon,
            "rounds_with_weapon": len(weapon_rounds_set),
            "total_rounds": total_rounds,
            "full_buy_rounds": full_buy_rounds,
            "buy_summary": weapon_buy_summary,
            "econ_breakdown": dict(econ_breakdown),
            "holder_breakdown": [
                {"player": p, "agent": a, "side": s, "rounds": c}
                for (p, a, s), c in holder_breakdown.most_common(10)
            ],
            "time_posture": time_posture_stats,
            "clusters": weapon_clusters[:16],
            "observations": wob_points[:300],
        },
        "insights": insights,
        "anti_strats": anti_strats,
    }
