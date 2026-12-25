"""Unit tests for 3D supplement frame selection, low-rate detection, and landing projection."""

import pytest

from app.ability_catalog import classify_ability
from app.physics import normalize_to_map, project_ability_landing, resolve_cast_pose


@pytest.mark.parametrize(
    ("ability_slug", "expected_tier", "expected_projection"),
    [
        ("unknown-trap-device", "placeable", "ray_ground"),
        ("unknown-smoke-ability", "smoke", "tactical_map"),
        ("unknown-molly-ability", "reactive_stall", "ballistic"),
    ],
)
def test_unknown_ability_heuristic_fallback(ability_slug: str, expected_tier: str, expected_projection: str) -> None:
    ability = classify_ability(ability_slug)

    assert ability.tier == expected_tier
    assert ability.projection == expected_projection


def test_gap_exceeded_uses_nearest_frame_not_interpolated() -> None:
    sup = {
        "quality": "gap_exceeded",
        "frame_before": {
            "offset_ms": -40,
            "position": {"x": 1000.0, "y": 2000.0, "z": 100.0},
            "view": {"x": 1.0, "y": 0.0, "z": -0.2},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
        "frame_after": {
            "offset_ms": 2400,
            "position": {"x": 9999.0, "y": 9999.0, "z": 100.0},
            "view": {"x": 0.0, "y": 1.0, "z": 0.0},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
        "interpolated": {
            "position": {"x": 5500.0, "y": 5500.0, "z": 100.0},
            "view": {"x": 0.7, "y": 0.7, "z": 0.0},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    }
    pose = resolve_cast_pose(sup)
    assert pose is not None
    assert pose.source == "supplement_nearest_frame"
    assert pose.x == 1000.0
    assert pose.y == 2000.0


def test_low_rate_1hz_detection() -> None:
    sup = {
        "quality": "ok",
        "frame_before": {"offset_ms": -450, "position": {"x": 0, "y": 0, "z": 0}},
        "frame_after": {"offset_ms": 550, "position": {"x": 100, "y": 0, "z": 0}},
        "interpolated": {
            "position": {"x": 45.0, "y": 0.0, "z": 0.0},
            "view": {"x": 1.0, "y": 0.0, "z": 0.0},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    }
    pose = resolve_cast_pose(sup)
    assert pose is not None
    assert pose.is_low_rate_1hz is True


def test_ray_ground_and_ballistic_projection() -> None:
    sup = {
        "quality": "ok",
        "frame_before": {"offset_ms": -100, "position": {"x": 0, "y": 0, "z": 0}},
        "frame_after": {"offset_ms": 100, "position": {"x": 0, "y": 0, "z": 0}},
        "interpolated": {
            "position": {"x": 1000.0, "y": 1000.0, "z": 0.0},
            "view": {"x": 0.96, "y": 0.0, "z": -0.28},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    }
    pose = resolve_cast_pose(sup)
    assert pose is not None

    trap = classify_ability("trapwire", "cypher")
    assert trap.tier == "placeable"
    proj_trap = project_ability_landing(pose, trap)
    assert proj_trap.projection_mode == "ray_ground"
    assert proj_trap.landing_x > 1400.0

    # Throw upward for nanoswarm
    up_pose = resolve_cast_pose({
        **sup,
        "interpolated": {
            "position": {"x": 1000.0, "y": 1000.0, "z": 0.0},
            "view": {"x": 0.8, "y": 0.0, "z": 0.6},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    })
    assert up_pose is not None
    swarm = classify_ability("nanoswarm", "killjoy")
    proj_swarm = project_ability_landing(up_pose, swarm)
    assert proj_swarm.projection_mode == "ballistic"
    assert 1000.0 < proj_swarm.landing_x <= 3600.0


def test_normalize_to_map_flips_y() -> None:
    bounds = {"min": {"x": 0.0, "y": -5000.0}, "max": {"x": 10000.0, "y": 5000.0}}
    nx, ny = normalize_to_map(5000.0, 5000.0, bounds)
    assert nx == 0.5
    assert ny == 0.0
