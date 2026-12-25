# AI-Powered Workflow Story — Building C9 Sightline with JetBrains

> **Bonus Track Submission:** Best AI-Powered Workflow Story (`Cloud9 × JetBrains: Sky's The Limit Hackathon 2026`)  
> **Repository:** https://github.com/BOTPranav-01/c9-sightline

---

## 1. The Engineering Challenge & Data-Safe Setup
Building a pro-tier VALORANT & Game Changers scouting engine over `stl-hackathon-2026-grid-starter` (857 series, ~160 GB uncompressed) introduced three strict engineering requirements:
1. **Zero Data Redistribution:** Keep the proprietary GRID dataset strictly outside the project repository (`STL_DATA_DIR=../stl-hackathon-2026-grid-starter`), stream `.jsonl.zst` feeds on demand, and never commit `.zst`, `.jsonl`, `meta/`, or `.cache/` artifacts.
2. **Real Telemetry Edge Cases:** Handle `val-ability-supplements` quality rules (`gap_exceeded` nearest-frame fallback vs `interpolated`), `1 Hz` VCT Americas 2025 precision flags, `in_grid: false` buy-phase Sentinel casts, `series-!started-game` rollbacks, and multi-session feeds.
3. **Full-Stack Verification:** Keep Python (`FastAPI`, `zstandard`, `pytest`) and React/TypeScript (`Vite`, `Tailwind`) cleanly synchronized inside a single JetBrains workspace.

---

## 2. JetBrains Tooling Stack Used
- **JetBrains PyCharm `2026.3.2`:** Primary backend/fullstack IDE bound to `.venv` (`Python 3.12`), shared `.idea/runConfigurations/` (`C9 Sightline API`, `Backend Pytest`, `Frontend Dev`), and integrated test runner.
- **JetBrains Air (`262.1102.13`):** Agentic workspace used to delegate targeted frontend enhancements (`Sample Depth` selector wired to `max_series`), inspect diffs side-by-side, and verify TypeScript compilation.
- **JetBrains AI (AI Ultimate):** In-IDE coding agent inside PyCharm used to author regression tests across `/api/compare` and `classify_ability` heuristic fallbacks and verify the full `12/12` `pytest` suite.

---

## 3. Chronological Agentic Workflow & Real Task Logs

### Phase A — Schema-Driven Backend & Physics Pipeline
- Inspected `val/series.csv`, `meta/*.csv`, and live `Cloud9 GC` (`2972877`) streams to verify exact event schemas (`round-ended-freezetime`, `player-used-ability`, `player-completed-plantBomb`, `player-damaged-player`, `player-killed-player`).
- Built `backend/app/physics.py` (3D ray-cast + ballistic throw projection) and `backend/app/analytics.py` (per-ability empirical throw fitting against GRID damage events + empirical `PLANT ZONE` clustering from `player-completed-plantBomb`).

### Phase B — Frontend Enhancement via **JetBrains Air**
We delegated a full-stack filter enhancement directly inside **JetBrains Air**:
- **Prompt:** *"In `frontend/src/App.tsx`, add a 'Sample Depth' selector (8, 15, or 25 series) inside the Tactical Filters panel wired to the `max_series` query parameter on `/api/teams/{team_id}/report`, then run `npm run build` in `frontend/` to verify zero TypeScript errors."*
- **Outcome:** Air inspected `Tactical Filters` and the fetch hook, added `sampleDepth` state + UI selector (`+18 / -1` lines in `frontend/src/App.tsx`), and verified `tsc -b && vite build` passed with zero errors.

![JetBrains Air Frontend Task & Diff](docs/images/jetbrains-air-task.png)

### Phase C — Automated Regression Testing via **PyCharm + JetBrains AI**
Next, inside **PyCharm `2026.3.2`**, we used **JetBrains AI** alongside our shared `Backend Pytest` Run Configuration:
- **Prompt:** *"In `backend/tests/test_api.py` and `backend/tests/test_physics.py`, add unit tests verifying (1) `/api/compare` returns the same active `map_name` for both opponent and `cloud9_baseline` when `map_name` is omitted, and (2) `classify_ability` heuristic fallback in `backend/app/ability_catalog.py` maps unknown trap/smoke/molly slugs to the correct priority tiers. Then run `pytest -v` using `.venv/Scripts/python.exe`."*
- **Outcome:** Added `+26` lines in `backend/tests/test_api.py` and `+17` lines in `backend/tests/test_physics.py`; all **12/12 `pytest` tests passed** in `1.25s`.

![PyCharm 2026.3.2 + JetBrains AI + Backend Pytest](docs/images/pycharm-ai-pytest.jpg)

---

## 4. Final Result: C9 Sightline Tactical War Room
![C9 Sightline Live Tactical Radar](docs/images/c9-sightline-radar.png)

### Verification Checklist
- `npm run build` (`tsc -b && vite build`): **0 errors**
- `pytest -v`: **12/12 passed**
- Repository compliance audit: **0** `.zst`, `.jsonl`, `meta/`, or `.cache/` files tracked in git; `MIT` license visible at repo root.
