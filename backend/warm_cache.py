"""Optional CLI utility to pre-warm local `.cache/` for Cloud9 and top VCT/GC opponents."""

from __future__ import annotations

import time
from app.store import SightlineStore


def main() -> None:
    store = SightlineStore()
    if not store.is_live():
        print("GRID data dir not found:", store.data_dir)
        return
    teams = store.list_teams()
    targets = [t for t in teams if t["is_cloud9"]][:2] + [t for t in teams if not t["is_cloud9"]][:6]
    t0 = time.time()
    for tm in targets:
        ts = time.time()
        rep = store.get_team_report(tm["team_id"], max_series=8)
        print(f"Warmed {tm['name']} ({tm['team_id']}): {rep['sample_summary']['rounds_count']} rounds in {time.time() - ts:.2f}s")
    print(f"All warmed in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
