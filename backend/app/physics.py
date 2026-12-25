"""3D supplement frame resolution and physics/ray-cast ability landing projection.

Implements every caveat from `val-ability-supplements/README.md`:
- Uses `interpolated` when `quality` is `ok`, `missing_after`, or `missing_before`.
- When `quality == 'gap_exceeded'`, picks whichever of `frame_before` / `frame_after` has the smaller |offset_ms|.
- Detects 1 Hz low-rate series (`frame_after.offset_ms - frame_before.offset_ms` >= 700 ms) so coaches see precision confidence.
- Projects ability landing locations via ground-plane ray casting or ballistic projectile physics (with caster velocity inheritance).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .ability_catalog import AbilitySpec
from .config import EYE_HEIGHT_CM, GRAVITY_CM_S2


@dataclass(frozen=True)
class CastPose:
    x: float
    y: float
    z: float
    view_x: float
    view_y: float
    view_z: float
    vel_x: float
    vel_y: float
    vel_z: float
    quality: str
    is_low_rate_1hz: bool
    source: str  # "supplement_interpolated" | "supplement_nearest_frame" | "grid_fallback"


@dataclass(frozen=True)
class ProjectedLanding:
    origin_x: float
    origin_y: float
    origin_z: float
    landing_x: float
    landing_y: float
    flight_time_s: float
    distance_cm: float
    projection_mode: str
    confidence: float  # 0.0 - 1.0


def _pick_nearest_frame(sup: dict[str, Any]) -> dict[str, Any] | None:
    fb = sup.get("frame_before")
    fa = sup.get("frame_after")
    if fb and fa:
        return fb if abs(fb.get("offset_ms", 9999)) <= abs(fa.get("offset_ms", 9999)) else fa
    return fb or fa


def resolve_cast_pose(
    sup: dict[str, Any] | None,
    grid_fallback_pos: dict[str, Any] | None = None,
) -> CastPose | None:
    """Resolve the most accurate 3D caster pose + aim vector from a supplement record."""
    if not sup:
        if grid_fallback_pos and "x" in grid_fallback_pos and "y" in grid_fallback_pos:
            return CastPose(
                x=float(grid_fallback_pos["x"]),
                y=float(grid_fallback_pos["y"]),
                z=0.0,
                view_x=1.0,
                view_y=0.0,
                view_z=0.0,
                vel_x=0.0,
                vel_y=0.0,
                vel_z=0.0,
                quality="grid_only",
                is_low_rate_1hz=False,
                source="grid_fallback",
            )
        return None

    quality = str(sup.get("quality") or "missing_both")
    fb = sup.get("frame_before")
    fa = sup.get("frame_after")

    is_low_rate = False
    if fb and fa:
        span = (fa.get("offset_ms", 0) or 0) - (fb.get("offset_ms", 0) or 0)
        if span >= 700:
            is_low_rate = True

    pose_obj: dict[str, Any] | None = None
    source = "supplement_interpolated"

    if quality == "gap_exceeded":
        pose_obj = _pick_nearest_frame(sup)
        source = "supplement_nearest_frame"
    elif quality in ("ok", "missing_after", "missing_before"):
        pose_obj = sup.get("interpolated") or _pick_nearest_frame(sup)
        if pose_obj is not sup.get("interpolated"):
            source = "supplement_nearest_frame"
    else:
        pose_obj = _pick_nearest_frame(sup)
        source = "supplement_nearest_frame"

    if not pose_obj or not pose_obj.get("position"):
        return resolve_cast_pose(None, grid_fallback_pos)

    pos = pose_obj["position"]
    view = pose_obj.get("view") or {"x": 1.0, "y": 0.0, "z": 0.0}
    vel = pose_obj.get("velocity") or {"x": 0.0, "y": 0.0, "z": 0.0}

    vx, vy, vz = float(view.get("x", 1.0)), float(view.get("y", 0.0)), float(view.get("z", 0.0))
    norm = math.sqrt(vx * vx + vy * vy + vz * vz)
    if norm > 1e-6:
        vx, vy, vz = vx / norm, vy / norm, vz / norm
    else:
        vx, vy, vz = 1.0, 0.0, 0.0

    return CastPose(
        x=float(pos["x"]),
        y=float(pos["y"]),
        z=float(pos.get("z", 0.0)),
        view_x=vx,
        view_y=vy,
        view_z=vz,
        vel_x=float(vel.get("x", 0.0)),
        vel_y=float(vel.get("y", 0.0)),
        vel_z=float(vel.get("z", 0.0)),
        quality=quality,
        is_low_rate_1hz=is_low_rate,
        source=source,
    )


def project_ability_landing(
    pose: CastPose,
    spec: AbilitySpec,
    calibrated_throw_speed: float | None = None,
) -> ProjectedLanding:
    """Estimate 2D landing/placement coordinates from 3D caster pose + aim vector.

    Because GRID does not record final ability landing positions, we combine:
    - ray_ground: eye-height ray intersection with floor plane (clamped to ability range)
    - ballistic: 3D projectile trajectory p(t) = p0 + v0*t + 0.5*g*t^2 solving for floor impact z = z_feet
    - beam_wall / tactical_map: horizontal aim projection to expected midpoint/placement depth
    """
    if pose.source == "grid_fallback" or spec.projection == "caster_origin":
        return ProjectedLanding(
            origin_x=pose.x,
            origin_y=pose.y,
            origin_z=pose.z,
            landing_x=pose.x,
            landing_y=pose.y,
            flight_time_s=0.0,
            distance_cm=0.0,
            projection_mode="caster_origin" if spec.projection == "caster_origin" else "grid_fallback",
            confidence=0.95 if spec.projection == "caster_origin" else 0.45,
        )

    horiz_len = math.hypot(pose.view_x, pose.view_y)
    hx = pose.view_x / horiz_len if horiz_len > 1e-6 else 1.0
    hy = pose.view_y / horiz_len if horiz_len > 1e-6 else 0.0

    base_conf = 0.88 if (pose.quality == "ok" and not pose.is_low_rate_1hz) else (0.68 if pose.is_low_rate_1hz else 0.72)

    if spec.projection == "ray_ground":
        # Cast ray from eye height (pose.z + EYE_HEIGHT_CM) onto floor plane (pose.z)
        if pose.view_z < -0.05:
            t_hit = EYE_HEIGHT_CM / (-pose.view_z)
            dist = min(t_hit * horiz_len, spec.max_range_cm)
        else:
            # Aiming level or upward (e.g. wall trip / Spycam / high Arc Rose): project moderate tactical placement distance
            dist = min(spec.max_range_cm * 0.65, 850.0)
        lx = pose.x + hx * dist
        ly = pose.y + hy * dist
        return ProjectedLanding(
            origin_x=pose.x,
            origin_y=pose.y,
            origin_z=pose.z,
            landing_x=lx,
            landing_y=ly,
            flight_time_s=0.1,
            distance_cm=dist,
            projection_mode="ray_ground",
            confidence=round(base_conf * (0.95 if pose.view_z < -0.05 else 0.75), 3),
        )

    if spec.projection == "ballistic":
        speed = calibrated_throw_speed or spec.throw_speed_cm_s or 1900.0
        g = GRAVITY_CM_S2 * max(spec.gravity_scale, 0.25)
        # Inherit fraction of player momentum (Valorant ~0.4x running velocity on throws)
        vx0 = speed * pose.view_x + 0.4 * pose.vel_x
        vy0 = speed * pose.view_y + 0.4 * pose.vel_y
        vz0 = speed * pose.view_z + 0.25 * pose.vel_z

        # Solve z0 + vz0*t - 0.5*g*t^2 = 0 where relative z0 = EYE_HEIGHT_CM above ground
        a = 0.5 * g
        b = -vz0
        c = -EYE_HEIGHT_CM
        disc = max(b * b - 4.0 * a * c, 0.0)
        t_flight = (-b + math.sqrt(disc)) / (2.0 * a)
        t_flight = max(0.08, min(t_flight, 4.5))

        dx = vx0 * t_flight
        dy = vy0 * t_flight
        dist = math.hypot(dx, dy)
        if dist > spec.max_range_cm and dist > 1e-6:
            scale = spec.max_range_cm / dist
            dx *= scale
            dy *= scale
            dist = spec.max_range_cm

        return ProjectedLanding(
            origin_x=pose.x,
            origin_y=pose.y,
            origin_z=pose.z,
            landing_x=pose.x + dx,
            landing_y=pose.y + dy,
            flight_time_s=round(t_flight, 3),
            distance_cm=round(dist, 1),
            projection_mode="ballistic",
            confidence=round(base_conf * (0.90 if calibrated_throw_speed else 0.78), 3),
        )

    # beam_wall or tactical_map: project along horizontal view vector
    if spec.projection == "beam_wall":
        dist = spec.max_range_cm * 0.55
        conf = base_conf * 0.74
    else:
        # tactical_map (Omen/Astra/Brim/Clove smokes): pitch down -> closer, level -> mid-long range
        pitch_factor = max(0.35, min(1.0, 0.72 - pose.view_z * 0.35))
        dist = spec.max_range_cm * pitch_factor
        conf = base_conf * 0.65

    return ProjectedLanding(
        origin_x=pose.x,
        origin_y=pose.y,
        origin_z=pose.z,
        landing_x=pose.x + hx * dist,
        landing_y=pose.y + hy * dist,
        flight_time_s=0.0,
        distance_cm=round(dist, 1),
        projection_mode=spec.projection,
        confidence=round(conf, 3),
    )


def normalize_to_map(
    x: float,
    y: float,
    bounds: dict[str, dict[str, float]] | None,
) -> tuple[float, float]:
    """Normalize game world (x, y) into [0.0, 1.0] radar coordinates using GRID map.bounds."""
    if not bounds or "min" not in bounds or "max" not in bounds:
        return (0.5, 0.5)
    min_x = float(bounds["min"].get("x", 0.0))
    max_x = float(bounds["max"].get("x", 1.0))
    min_y = float(bounds["min"].get("y", 0.0))
    max_y = float(bounds["max"].get("y", 1.0))
    dx = max(max_x - min_x, 1.0)
    dy = max(max_y - min_y, 1.0)
    nx = max(0.0, min(1.0, (x - min_x) / dx))
    # Flip Y for 2D canvas top-down coordinates (larger Y = higher on map)
    ny = max(0.0, min(1.0, 1.0 - (y - min_y) / dy))
    return (round(nx, 5), round(ny, 5))
