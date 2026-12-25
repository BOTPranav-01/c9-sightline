"""Tests for spatial clustering, Operator posture classification, and Anti-Strat insights."""

from app.analytics import build_team_scouting_report, classify_tactical_zone
from app.parser import ParsedAbilityCast, ParsedRoundLoadout, ParsedSeriesResult, ParsedWeaponObservation


def test_build_team_scouting_report_insights_and_antistrats() -> None:
    casts = []
    loadouts = []
    wobs = []
    for r in range(1, 6):
        loadouts.append(
            ParsedRoundLoadout(
                series_id="s1", game_id="g1", event_name="VCT Test", map_name="ascent",
                round_num=r, team_id="t1", team_name="OppTeam", side="defender",
                player_id="p1", player_name="SentinelPro", agent="cypher",
                econ_tier="full_buy", team_loadout_value=22000, player_loadout_value=4500,
                money=500, primary_heavy=None, spawn_x=1000, spawn_y=1000, spawn_nx=0.5, spawn_ny=0.1,
                round_won=(r % 2 == 0),
            )
        )
        loadouts.append(
            ParsedRoundLoadout(
                series_id="s1", game_id="g1", event_name="VCT Test", map_name="ascent",
                round_num=r, team_id="t1", team_name="OppTeam", side="defender",
                player_id="p2", player_name="SniperPro", agent="jett",
                econ_tier="full_buy", team_loadout_value=22000, player_loadout_value=5700,
                money=200, primary_heavy="operator", spawn_x=1200, spawn_y=1000, spawn_nx=0.52, spawn_ny=0.12,
                round_won=(r % 2 == 0),
            )
        )
        loadouts.append(
            ParsedRoundLoadout(
                series_id="s1", game_id="g1", event_name="VCT Test", map_name="ascent",
                round_num=r, team_id="t2", team_name="Cloud9", side="attacker",
                player_id="p3", player_name="C9", agent="sova",
                econ_tier="full_buy", team_loadout_value=21000, player_loadout_value=4200,
                money=400, primary_heavy=None, spawn_x=1000, spawn_y=9000, spawn_nx=0.5, spawn_ny=0.9,
            )
        )
        casts.append(
            ParsedAbilityCast(
                series_id="s1", game_id="g1", event_id=f"ev-{r}", event_name="VCT Test",
                map_name="ascent", round_num=r, team_id="t1", team_name="OppTeam",
                side="defender", player_id="p1", player_name="SentinelPro", agent="cypher",
                ability="trapwire", ability_display="Trapwire", tier="placeable",
                time_bucket="buy_phase", round_elapsed_s=-1.0, in_freezetime=True, in_grid=True,
                origin_x=2000, origin_y=2000, landing_x=2200, landing_y=2200,
                origin_nx=0.2, origin_ny=0.35, landing_nx=0.22, landing_ny=0.36,
                view_x=0.7, view_y=0.7, distance_cm=300.0, projection_mode="ray_ground",
                confidence=0.9, quality="ok", is_low_rate_1hz=False, occurred_at=f"2026-07-01T10:0{r}:00Z",
            )
        )
        wobs.append(
            ParsedWeaponObservation(
                series_id="s1", game_id="g1", event_name="VCT Test", map_name="ascent",
                round_num=r, team_id="t1", team_name="OppTeam", side="defender",
                player_id="p2", player_name="SniperPro", agent="jett", weapon="operator",
                obs_kind="kill", time_bucket="0-20s", round_elapsed_s=8.0,
                x=5000, y=5500, nx=0.5, ny=0.55, dist_from_spawn_cm=4500,
                first_kill=True, econ_tier="full_buy", occurred_at=f"2026-07-01T10:0{r}:10Z",
            )
        )

    sr = ParsedSeriesResult(series_id="s1", event_name="VCT Test", casts=casts, loadouts=loadouts, weapon_obs=wobs)
    report = build_team_scouting_report("t1", "OppTeam", [sr])

    assert report["sample_summary"]["rounds_count"] == 5
    assert len(report["utility_clusters"]) >= 1
    assert report["utility_clusters"][0]["round_rate_pct"] == 100.0
    assert report["weapon_profiler"]["time_posture"]["0-20s"]["aggressive_forward"] == 5
    assert len(report["insights"]) >= 2
    assert any(a["priority"] == "HIGH" for a in report["anti_strats"])


def test_classify_tactical_zone_postures() -> None:
    def_s, atk_s = (0.5, 0.1), (0.5, 0.9)
    posture_fwd, _ = classify_tactical_zone(0.5, 0.55, def_s, atk_s, "defender")
    posture_anchor, _ = classify_tactical_zone(0.5, 0.2, def_s, atk_s, "defender")
    assert posture_fwd == "aggressive_forward"
    assert posture_anchor == "site_anchor"


def test_empirical_site_zones_and_fitted_ballistic_error() -> None:
    from app.parser import ParsedBombPlant, ParsedCalibrationPair

    plants = [
        ParsedBombPlant(map_name="ascent", nx=0.25, ny=0.35),
        ParsedBombPlant(map_name="ascent", nx=0.26, ny=0.36),
        ParsedBombPlant(map_name="ascent", nx=0.75, ny=0.38),
        ParsedBombPlant(map_name="ascent", nx=0.74, ny=0.39),
    ]
    calibs = [
        ParsedCalibrationPair(
            ability="snake-bite", origin_x=0.0, origin_y=0.0,
            predicted_x=2000.0, predicted_y=0.0, damage_x=1200.0, damage_y=0.0,
            error_cm=800.0, map_name="ascent",
        ),
        ParsedCalibrationPair(
            ability="snake-bite", origin_x=0.0, origin_y=0.0,
            predicted_x=2000.0, predicted_y=0.0, damage_x=1250.0, damage_y=0.0,
            error_cm=750.0, map_name="ascent",
        ),
    ]
    sr = ParsedSeriesResult(series_id="s1", event_name="VCT Test", bomb_plants=plants, calibrations=calibs)
    rep = build_team_scouting_report("t1", "Opp", [sr], filters={"map_name": "ascent"})
    assert len(rep["site_zones"]) == 2
    assert rep["site_zones"][0]["label"] == "PLANT ZONE 1"
    cal = rep["sample_summary"]["calibration"]
    assert cal["fitted_abilities"] == 1
    assert cal["fitted_median_error_m"] < cal["median_error_m"]
