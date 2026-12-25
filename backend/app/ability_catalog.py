"""Complete VALORANT ability taxonomy, priority tiers, and 3D projection physics profiles.

Priority tiers mirror the Cloud9 x JetBrains Category 1 coaching specification:
1. placeable       (highest priority: Sentinel traps, cages, turrets, walls, TP anchors)
2. recon           (info gathering darts, eyes, prowlers, haunts, drones)
3. smoke           (vision-blocking domes, walls, orbs)
4. reactive_stall  (mollies, slows, gravnets, concusses, decay/vulnerable)
5. flash           (blinds & nearsights)
6. mobility_other  (dashes, self-buffs, ultimates/other)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AbilityTier = Literal[
    "placeable",
    "recon",
    "smoke",
    "reactive_stall",
    "flash",
    "mobility_other",
]

ProjectionMode = Literal[
    "ray_ground",     # Placed on floor/wall via short-to-mid aim ray (Cypher trip, KJ bot, Vyse shear, Chamber trip)
    "ballistic",      # Thrown projectile affected by gravity (mollies, cages, nanoswarm, flashes, darts)
    "beam_wall",      # Directional long line/wall along horizontal aim yaw (Toxic Screen, Blaze, Cascade, High Tide)
    "tactical_map",   # Map-placed smoke/star/dome projected ahead along aim ray or cast zone (Omen/Astra/Brim/Clove)
    "caster_origin",  # Self-cast / instant dash / point-blank pulse where caster origin IS the key location
]


@dataclass(frozen=True)
class AbilitySpec:
    slug: str
    display_name: str
    agent: str
    tier: AbilityTier
    projection: ProjectionMode
    throw_speed_cm_s: float = 0.0
    max_range_cm: float = 2000.0
    gravity_scale: float = 1.0
    radius_cm: float = 350.0


# Canonical priority order for UI sorting & insight scoring
TIER_PRIORITY: dict[AbilityTier, int] = {
    "placeable": 1,
    "recon": 2,
    "smoke": 3,
    "reactive_stall": 4,
    "flash": 5,
    "mobility_other": 6,
}

TIER_LABELS: dict[AbilityTier, str] = {
    "placeable": "Placeable Setup",
    "recon": "Recon & Info",
    "smoke": "Smoke & Wall",
    "reactive_stall": "Reactive Stall / Molly",
    "flash": "Flash & Blind",
    "mobility_other": "Mobility / Other",
}


def _build_catalog() -> dict[str, AbilitySpec]:
    specs = [
        # --- SENTINELS / PLACEABLES (Tier 1) ---
        AbilitySpec("trapwire", "Trapwire", "cypher", "placeable", "ray_ground", max_range_cm=1100.0, radius_cm=220.0),
        AbilitySpec("cyber-cage", "Cyber Cage", "cypher", "placeable", "ballistic", throw_speed_cm_s=1600.0, max_range_cm=2400.0, radius_cm=360.0),
        AbilitySpec("spycam", "Spycam", "cypher", "placeable", "ray_ground", max_range_cm=1500.0, radius_cm=180.0),
        AbilitySpec("alarmbot", "Alarmbot", "killjoy", "placeable", "ray_ground", max_range_cm=950.0, radius_cm=350.0),
        AbilitySpec("nanoswarm", "Nanoswarm", "killjoy", "placeable", "ballistic", throw_speed_cm_s=1750.0, max_range_cm=2600.0, radius_cm=450.0),
        AbilitySpec("turret", "Turret", "killjoy", "placeable", "ray_ground", max_range_cm=1000.0, radius_cm=200.0),
        AbilitySpec("shear", "Shear", "vyse", "placeable", "ray_ground", max_range_cm=1200.0, radius_cm=300.0),
        AbilitySpec("razorvine", "Razorvine", "vyse", "placeable", "ballistic", throw_speed_cm_s=1850.0, max_range_cm=2600.0, radius_cm=420.0),
        AbilitySpec("arc-rose", "Arc Rose", "vyse", "flash", "ray_ground", max_range_cm=1500.0, radius_cm=250.0),
        AbilitySpec("steel-garden", "Steel Garden", "vyse", "reactive_stall", "caster_origin", max_range_cm=1200.0, radius_cm=900.0),
        AbilitySpec("trademark", "Trademark", "chamber", "placeable", "ray_ground", max_range_cm=950.0, radius_cm=350.0),
        AbilitySpec("rendezvous", "Rendezvous", "chamber", "placeable", "ray_ground", max_range_cm=950.0, radius_cm=220.0),
        AbilitySpec("barrier-mesh", "Barrier Mesh", "deadlock", "placeable", "ballistic", throw_speed_cm_s=1700.0, max_range_cm=2400.0, radius_cm=450.0),
        AbilitySpec("sonic-sensor", "Sonic Sensor", "deadlock", "placeable", "ray_ground", max_range_cm=1200.0, radius_cm=320.0),
        AbilitySpec("gravnet", "GravNet", "deadlock", "reactive_stall", "ballistic", throw_speed_cm_s=1950.0, max_range_cm=2800.0, radius_cm=480.0),
        AbilitySpec("barrier-orb", "Barrier Orb", "sage", "placeable", "ray_ground", max_range_cm=1100.0, radius_cm=350.0),
        AbilitySpec("slow-orb", "Slow Orb", "sage", "reactive_stall", "ballistic", throw_speed_cm_s=1900.0, max_range_cm=3200.0, radius_cm=550.0),

        # --- RECON & INFO (Tier 2) ---
        AbilitySpec("recon-bolt", "Recon Bolt", "sova", "recon", "ballistic", throw_speed_cm_s=3100.0, max_range_cm=5500.0, gravity_scale=0.65, radius_cm=600.0),
        AbilitySpec("owl-drone", "Owl Drone", "sova", "recon", "beam_wall", max_range_cm=2200.0, radius_cm=300.0),
        AbilitySpec("haunt", "Haunt", "fade", "recon", "ballistic", throw_speed_cm_s=2100.0, max_range_cm=3400.0, radius_cm=550.0),
        AbilitySpec("prowler", "Prowler", "fade", "recon", "beam_wall", max_range_cm=1800.0, radius_cm=260.0),
        AbilitySpec("seize", "Seize", "fade", "reactive_stall", "ballistic", throw_speed_cm_s=2000.0, max_range_cm=3000.0, radius_cm=480.0),
        AbilitySpec("zero-point", "ZERO/point", "kay/o", "recon", "ballistic", throw_speed_cm_s=2500.0, max_range_cm=3800.0, gravity_scale=0.8, radius_cm=650.0),
        AbilitySpec("guiding-light", "Guiding Light", "skye", "flash", "beam_wall", max_range_cm=2200.0, radius_cm=350.0),
        AbilitySpec("trailblazer", "Trailblazer", "skye", "recon", "beam_wall", max_range_cm=1800.0, radius_cm=280.0),
        AbilitySpec("seekers", "Seekers", "skye", "recon", "caster_origin", max_range_cm=1000.0, radius_cm=400.0),
        AbilitySpec("dizzy", "Dizzy", "gekko", "flash", "ballistic", throw_speed_cm_s=2100.0, max_range_cm=2800.0, radius_cm=420.0),
        AbilitySpec("wingman", "Wingman", "gekko", "recon", "beam_wall", max_range_cm=1800.0, radius_cm=260.0),
        AbilitySpec("stealth-drone", "Stealth Drone", "tejo", "recon", "beam_wall", max_range_cm=2000.0, radius_cm=300.0),

        # --- SMOKES & WALLS (Tier 3) ---
        AbilitySpec("dark-cover", "Dark Cover", "omen", "smoke", "tactical_map", max_range_cm=3200.0, radius_cm=450.0),
        AbilitySpec("nebula-dissipate", "Nebula / Dissipate", "astra", "smoke", "tactical_map", max_range_cm=3400.0, radius_cm=450.0),
        AbilitySpec("stars", "Astral Star", "astra", "placeable", "tactical_map", max_range_cm=3400.0, radius_cm=320.0),
        AbilitySpec("sky-smoke", "Sky Smoke", "brimstone", "smoke", "tactical_map", max_range_cm=2800.0, radius_cm=450.0),
        AbilitySpec("ruse", "Ruse", "clove", "smoke", "tactical_map", max_range_cm=2800.0, radius_cm=420.0),
        AbilitySpec("toxic-screen", "Toxic Screen", "viper", "smoke", "beam_wall", max_range_cm=3600.0, radius_cm=300.0),
        AbilitySpec("poison-cloud", "Poison Cloud", "viper", "smoke", "ballistic", throw_speed_cm_s=1750.0, max_range_cm=2500.0, radius_cm=420.0),
        AbilitySpec("high-tide", "High Tide", "harbor", "smoke", "beam_wall", max_range_cm=3400.0, radius_cm=300.0),
        AbilitySpec("cascade", "Cascade", "harbor", "smoke", "beam_wall", max_range_cm=2400.0, radius_cm=300.0),
        AbilitySpec("cove", "Cove", "harbor", "smoke", "ballistic", throw_speed_cm_s=1850.0, max_range_cm=2600.0, radius_cm=400.0),
        AbilitySpec("cloudburst", "Cloudburst", "jett", "smoke", "ballistic", throw_speed_cm_s=2400.0, max_range_cm=2600.0, gravity_scale=0.5, radius_cm=360.0),
        AbilitySpec("fast-lane", "Fast Lane", "neon", "smoke", "beam_wall", max_range_cm=2600.0, radius_cm=260.0),
        AbilitySpec("blaze", "Blaze", "phoenix", "smoke", "beam_wall", max_range_cm=2100.0, radius_cm=260.0),

        # --- REACTIVE STALL / MOLLIES / CONCUSS (Tier 4) ---
        AbilitySpec("snake-bite", "Snake Bite", "viper", "reactive_stall", "ballistic", throw_speed_cm_s=2050.0, max_range_cm=3300.0, radius_cm=420.0),
        AbilitySpec("incendiary", "Incendiary", "brimstone", "reactive_stall", "ballistic", throw_speed_cm_s=2250.0, max_range_cm=3800.0, radius_cm=450.0),
        AbilitySpec("frag-ment", "FRAG/ment", "kay/o", "reactive_stall", "ballistic", throw_speed_cm_s=1950.0, max_range_cm=2900.0, radius_cm=450.0),
        AbilitySpec("paint-shells", "Paint Shells", "raze", "reactive_stall", "ballistic", throw_speed_cm_s=2050.0, max_range_cm=3000.0, radius_cm=460.0),
        AbilitySpec("boom-bot", "Boom Bot", "raze", "recon", "beam_wall", max_range_cm=1800.0, radius_cm=280.0),
        AbilitySpec("hot-hands", "Hot Hands", "phoenix", "reactive_stall", "ballistic", throw_speed_cm_s=1900.0, max_range_cm=2800.0, radius_cm=400.0),
        AbilitySpec("mosh-pit", "Mosh Pit", "gekko", "reactive_stall", "ballistic", throw_speed_cm_s=1950.0, max_range_cm=2900.0, radius_cm=480.0),
        AbilitySpec("guided-salvo", "Guided Salvo", "tejo", "reactive_stall", "tactical_map", max_range_cm=3000.0, radius_cm=480.0),
        AbilitySpec("special-delivery", "Special Delivery", "tejo", "reactive_stall", "ballistic", throw_speed_cm_s=2000.0, max_range_cm=2800.0, radius_cm=400.0),
        AbilitySpec("fault-line", "Fault Line", "breach", "reactive_stall", "beam_wall", max_range_cm=3400.0, radius_cm=380.0),
        AbilitySpec("aftershock", "Aftershock", "breach", "reactive_stall", "ray_ground", max_range_cm=1800.0, radius_cm=360.0),
        AbilitySpec("relay-bolt", "Relay Bolt", "neon", "reactive_stall", "ballistic", throw_speed_cm_s=2400.0, max_range_cm=3000.0, gravity_scale=0.6, radius_cm=420.0),
        AbilitySpec("nova-pulse", "Nova Pulse", "astra", "reactive_stall", "tactical_map", max_range_cm=3400.0, radius_cm=450.0),
        AbilitySpec("gravity-well", "Gravity Well", "astra", "reactive_stall", "tactical_map", max_range_cm=3400.0, radius_cm=450.0),
        AbilitySpec("shock-bolt", "Shock Bolt", "sova", "reactive_stall", "ballistic", throw_speed_cm_s=2900.0, max_range_cm=4800.0, gravity_scale=0.65, radius_cm=400.0),
        AbilitySpec("saturate", "Saturate", "waylay", "reactive_stall", "ballistic", throw_speed_cm_s=2000.0, max_range_cm=2800.0, radius_cm=420.0),

        # --- FLASHES & BLINDS (Tier 5) ---
        AbilitySpec("paranoia", "Paranoia", "omen", "flash", "beam_wall", max_range_cm=2600.0, radius_cm=360.0),
        AbilitySpec("flashpoint", "Flashpoint", "breach", "flash", "ray_ground", max_range_cm=1900.0, radius_cm=360.0),
        AbilitySpec("flash-drive", "FLASH/drive", "kay/o", "flash", "ballistic", throw_speed_cm_s=2100.0, max_range_cm=2900.0, radius_cm=380.0),
        AbilitySpec("blindside", "Blindside", "yoru", "flash", "ballistic", throw_speed_cm_s=2200.0, max_range_cm=3000.0, radius_cm=380.0),
        AbilitySpec("curveball", "Curveball", "phoenix", "flash", "ray_ground", max_range_cm=1300.0, radius_cm=300.0),
        AbilitySpec("leer", "Leer", "reyna", "flash", "ray_ground", max_range_cm=1600.0, radius_cm=300.0),

        # --- MOBILITY / OTHER (Tier 6) ---
        AbilitySpec("shrouded-step", "Shrouded Step", "omen", "mobility_other", "ray_ground", max_range_cm=1400.0, radius_cm=180.0),
        AbilitySpec("gatecrash", "Gatecrash", "yoru", "placeable", "beam_wall", max_range_cm=2600.0, radius_cm=220.0),
        AbilitySpec("fakeout", "Fakeout", "yoru", "mobility_other", "beam_wall", max_range_cm=1600.0, radius_cm=220.0),
        AbilitySpec("high-gear", "High Gear", "neon", "mobility_other", "caster_origin", max_range_cm=400.0, radius_cm=180.0),
        AbilitySpec("tailwind", "Tailwind", "jett", "mobility_other", "caster_origin", max_range_cm=600.0, radius_cm=180.0),
        AbilitySpec("updraft", "Updraft", "jett", "mobility_other", "caster_origin", max_range_cm=300.0, radius_cm=180.0),
        AbilitySpec("blast-pack", "Blast Pack", "raze", "mobility_other", "ballistic", throw_speed_cm_s=1400.0, max_range_cm=1500.0, radius_cm=260.0),
        AbilitySpec("refract", "Refract", "waylay", "mobility_other", "caster_origin", max_range_cm=500.0, radius_cm=200.0),
        AbilitySpec("lightspeed", "Lightspeed", "waylay", "mobility_other", "caster_origin", max_range_cm=700.0, radius_cm=200.0),
    ]
    return {s.slug: s for s in specs}


ABILITY_CATALOG: dict[str, AbilitySpec] = _build_catalog()


def classify_ability(ability_slug: str | None, agent: str | None = None) -> AbilitySpec:
    """Resolve an ability slug to its AbilitySpec, with smart pattern fallback."""
    slug = (ability_slug or "unknown-ability").strip().lower()
    if slug in ABILITY_CATALOG:
        return ABILITY_CATALOG[slug]

    # Heuristic fallback for unlisted/new abilities (e.g. ultimates or new agents)
    if any(k in slug for k in ("trap", "wire", "cage", "turret", "alarm", "mesh", "sensor", "trip", "wall", "barrier", "shear", "star")):
        tier: AbilityTier = "placeable"
        proj: ProjectionMode = "ray_ground"
    elif any(k in slug for k in ("recon", "drone", "haunt", "prowler", "eye", "bolt", "seeker", "bot")):
        tier, proj = "recon", "beam_wall"
    elif any(k in slug for k in ("smoke", "screen", "cloud", "nebula", "cover", "tide", "cascade", "ruse")):
        tier, proj = "smoke", "tactical_map"
    elif any(k in slug for k in ("molly", "bite", "swarm", "burn", "incend", "pit", "salvo", "slow", "well", "seize", "net", "shock", "vine")):
        tier, proj = "reactive_stall", "ballistic"
    elif any(k in slug for k in ("flash", "blind", "leer", "curve", "paranoia", "dizzy", "rose")):
        tier, proj = "flash", "ray_ground"
    else:
        tier, proj = "mobility_other", "caster_origin"

    pretty = slug.replace("-", " ").title()
    return AbilitySpec(
        slug=slug,
        display_name=pretty,
        agent=(agent or "unknown").lower(),
        tier=tier,
        projection=proj,
    )
