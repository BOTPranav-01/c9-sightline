# AI-Powered Workflow Story — Building C9 Sightline with JetBrains Air & PyCharm

> **Bonus Track Submission:** Best AI-Powered Workflow Story (*Cloud9 × JetBrains: Sky's The Limit Hackathon 2026*)  
> **Repository:** https://github.com/BOTPranav-01/c9-sightline  
> **Live Public Judge Demo:** https://botpranav-01.github.io/c9-sightline/  
> **Devpost Submission:** https://devpost.com/software/c9-sightline-i31yuh

---

## 1. What I Wouldn't Have Attempted Without JetBrains Air & PyCharm AI
Competing solo, turning `stl-hackathon-2026-grid-starter` (**857 VALORANT series**, ~160 GB uncompressed) into a full-stack coaching product—streaming `.jsonl.zst` feeds, fitting 3D ballistic throw arcs against damage events, clustering spike plants across 13 maps, profiling `0–20s / 20–40s / 40s+` Operator angles, and shipping an aggregate-only public demo—would normally require a 3–4 person team.

Using **JetBrains PyCharm `2026.3.2`**, **JetBrains Air (`262.1102.13`)**, and **JetBrains AI (AI Ultimate)** turned a solo build into a parallelized, reviewable workflow: I kept the Python physics/analytics pipeline moving inside PyCharm while delegating scoped frontend upgrades in JetBrains Air and generating automated `pytest` regression suites directly inside the IDE.

---

## 2. Real Moment #1 — The Prompts That Worked

### Prompt A (JetBrains Air — Scoped Frontend Upgrade + Build Gate)
Instead of vague *"improve the filters"* prompts, giving **JetBrains Air** exact file targets, parameter names, and a verification command produced a clean, zero-error diff on the first pass:

> *"In `frontend/src/App.tsx`, add a 'Sample Depth' selector (8, 15, or 25 series) inside the Tactical Filters panel wired to the `max_series` query parameter on `/api/teams/{team_id}/report`, then run `npm run build` in `frontend/` to verify zero TypeScript errors."*

- **Result:** Air inspected `Tactical Filters` and the fetch hook, added `sampleDepth` (`+18 / -1` lines in `frontend/src/App.tsx`), wired `max_series`, and verified `tsc -b && vite build` passed with zero errors.

![JetBrains Air Frontend Task & Diff](docs/images/jetbrains-air-task.png)

### Prompt B (PyCharm + JetBrains AI — Targeted Regression Coverage)
After fixing map-comparison parity and expanding our ability catalog across all 29 VALORANT agents, we used **JetBrains AI** inside **PyCharm `2026.3.2`** alongside our shared `Backend Pytest` Run Configuration:

> *"In `backend/tests/test_api.py` and `backend/tests/test_physics.py`, add unit tests verifying (1) `/api/compare` returns the same active `map_name` for both opponent and `cloud9_baseline` when `map_name` is omitted, and (2) `classify_ability` heuristic fallback in `backend/app/ability_catalog.py` maps unknown trap/smoke/molly slugs to the correct priority tiers. Then run `pytest -v` using `.venv/Scripts/python.exe`."*

- **Result:** Added `+26` lines to `test_api.py` and `+17` lines to `test_physics.py`; all **`12/12` `pytest` checks passed** in `1.25s`.

![PyCharm 2026.3.2 + JetBrains AI + Backend Pytest](docs/images/pycharm-ai-pytest.jpg)

---

## 3. Real Moment #2 — Bugs Caught & Squashed During Verification

1. **Barrier-Drop Spawn Bias in `0–20s` Operator Stats:**  
   Early runs against real Cloud9 matches showed `34` out of `38` (`89%`) `0–20s` Operator observations classified as `Site/Anchor`. Inspection revealed `round-ended-freezetime` inventory snapshots (`obs_kind = "barrier_drop"`, `t = 0.0s` at spawn) were tagged `0-20s`, drowning out true early-round peeks. Re-tagging `barrier_drop` as `buy_phase` and filtering it out of live angle clusters immediately surfaced real opening-duel postures (`31% Forward` on Cloud9; `40% Forward/Mid-Choke` on Made In Brazil).
2. **Side-Diluted Sentinel Round Rates (`37.5%` → `78.9%`):**  
   Initially, Defender Vyse setups were divided by total map rounds (Attack + Defense), cutting true Defender frequencies in half and hiding `HIGH` priority anti-strats. Updating the denominator in `backend/app/analytics.py` to match `(map_name, dominant_side, agent)` surfaced true tactical rates (`78.9%` on Cloud9 `Razorvine`, `67.7%` on MIBR `Razorvine`).
3. **Asymmetric `Vs. Cloud9` Map Comparison Caught in Live Browser Testing:**  
   When opening the `Vs. Cloud9` tab for `Cloud9 GC` vs `Cloud9`, browser verification caught that the opponent card showed `442 rds` (all maps) next to `Cloud9`'s `150 rds` (filtered to `Lotus`). Updating `get_team_comparison` in `backend/app/store.py` to normalize both sides onto `target_map` fixed the apples-to-oranges mismatch (`126 rds on LOTUS` vs `150 rds on LOTUS`).
4. **`.idea/.gitignore` Relative Path Trap:**  
   Putting `.idea/*` inside `.idea/.gitignore` failed to match files relative to `.idea/`, exposing PyCharm's local `workspace.xml`. Changing it to `*` with explicit `!runConfigurations/`, `!misc.xml`, `!modules.xml`, `!vcs.xml`, and `!*.iml` kept shared IDE run configs tracked while keeping local window state out of git.

---

## 4. Real Moment #3 — Changes We Rejected (and Why)

1. **Rejected an LLM Chatbot / Q&A Wrapper UI:**  
   The fastest "AI demo" would have been a natural-language chat box over match JSONs. We rejected it because Cloud9 coaches mid-prep need visual spatial heatmaps, deterministic fractions (`56/71 rounds`), and instant round drill-downs—not waiting on text prompts.
2. **Rejected Hardcoded Map Pixel Coordinates:**  
   Hardcoding A/B/C site bounding boxes breaks on newer 2025–2026 competitive maps like **Corrode** and **Summit**. Instead, we built empirical site discovery in `parser.py` and `analytics.py` that clusters real `player-completed-plantBomb` coordinates into `PLANT ZONE 1–3` on any map automatically.
3. **Rejected Bundling Derived SQLite/DuckDB Caches or Raw Events in the Public Web Demo:**  
   Under `stl-hackathon-2026-grid-starter/LICENSE.md`, raw event feeds and reconstructible extracts cannot be redistributed. Rather than uploading raw match feeds to power the hosted judge link, we wrote `export_demo_snapshot.py` to strip every `series_id`, `grid_event_id`, and `occurred_at` row—publishing strictly aggregate cluster summaries and mean aim vectors on GitHub Pages while keeping full round-by-round drill-down local via `STL_DATA_DIR`.

---

## 5. Final Result & Verification
![C9 Sightline Live Tactical Radar](docs/images/c9-sightline-radar.png)

- **IDE & Agent Stack:** JetBrains PyCharm `2026.3.2`, JetBrains Air (`262.1102.13`), JetBrains AI (AI Ultimate)
- **Tests:** `12/12` `pytest` passing (`test_physics.py`, `test_parser.py`, `test_analytics.py`, `test_api.py`)
- **Frontend Build:** `tsc -b && vite build` passing with `0` errors
- **Data License Audit:** `0` `.zst`, `.jsonl`, `meta/`, or `.cache/` files in git; `MIT` license detected at repo root
