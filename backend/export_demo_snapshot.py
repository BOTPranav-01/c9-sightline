"""Export strictly aggregate, license-compliant summary snapshots for public static hosting.

Per `stl-hackathon-2026-grid-starter/README.md` & `LICENSE.md`:
- Never exports raw GRID event streams, timestamps, or reconstructible per-event data.
- Exports only team-level aggregate statistics, cluster centroids, and mean aim vectors.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT
from app.store import SightlineStore

OUT_DIR = PROJECT_ROOT / "frontend" / "public" / "demo-snapshot"


def _strip_raw_events(report: dict[str, Any]) -> dict[str, Any]:
    """Strip per-event arrays and raw identifiers, keeping only aggregate statistics & clusters."""
    cleaned_u = []
    for uc in report.get("utility_clusters", []):
        c = dict(uc)
        c["evidence"] = []
        cleaned_u.append(c)

    wp = dict(report.get("weapon_profiler", {}))
    cleaned_wc = []
    for wc in wp.get("clusters", []):
        w = dict(wc)
        w["evidence"] = []
        cleaned_wc.append(w)
    wp["clusters"] = cleaned_wc
    wp["observations"] = []

    out = dict(report)
    out["utility_clusters"] = cleaned_u
    out["radar_casts"] = []
    out["weapon_profiler"] = wp
    return out


def main() -> None:
    store = SightlineStore()
    if not store.is_live():
        raise SystemExit(f"GRID starter data not found at {store.data_dir}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "reports").mkdir(exist_ok=True)
    (OUT_DIR / "comparisons").mkdir(exist_ok=True)

    teams = store.list_teams()
    featured = [t for t in teams if t["is_cloud9"]][:2] + [t for t in teams if not t["is_cloud9"]][:6]

    (OUT_DIR / "teams.json").write_text(json.dumps({"teams": featured}, indent=2), encoding="utf-8")

    for tm in featured:
        tid = tm["team_id"]
        default_rep = store.get_team_report(tid, max_series=8)
        (OUT_DIR / "reports" / f"{tid}.json").write_text(
            json.dumps(_strip_raw_events(default_rep)), encoding="utf-8"
        )
        # Also export top 4 maps + operator/odin variants for smooth public preview
        for m in default_rep.get("facets", {}).get("maps", [])[:4]:
            m_rep = store.get_team_report(tid, filters={"map_name": m}, max_series=8)
            (OUT_DIR / "reports" / f"{tid}_{m}.json").write_text(
                json.dumps(_strip_raw_events(m_rep)), encoding="utf-8"
            )
        # Export comparison vs Cloud9 (79) and Cloud9 GC (3429)
        for base_id in ("79", "3429"):
            cmp_data = store.get_team_comparison(opponent_id=tid, baseline_id=base_id)
            cmp_clean = {
                "map_name": cmp_data["map_name"],
                "opponent": {
                    **cmp_data["opponent"],
                    "top_clusters": [{**c, "evidence": []} for c in cmp_data["opponent"]["top_clusters"]],
                    "weapon_profiler": _strip_raw_events({"weapon_profiler": cmp_data["opponent"]["weapon_profiler"]})["weapon_profiler"],
                },
                "cloud9_baseline": {
                    **cmp_data["cloud9_baseline"],
                    "top_clusters": [{**c, "evidence": []} for c in cmp_data["cloud9_baseline"]["top_clusters"]],
                    "weapon_profiler": _strip_raw_events({"weapon_profiler": cmp_data["cloud9_baseline"]["weapon_profiler"]})["weapon_profiler"],
                },
            }
            (OUT_DIR / "comparisons" / f"{tid}_vs_{base_id}.json").write_text(
                json.dumps(cmp_clean), encoding="utf-8"
            )
        print(f"Exported aggregate demo snapshot for {tm['name']} ({tid})")

    print("Snapshot export complete ->", OUT_DIR)


if __name__ == "__main__":
    main()
