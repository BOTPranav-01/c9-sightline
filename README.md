# C9 SIGHTLINE — VALORANT & Game Changers Tactical Scouting Engine

> **Cloud9 × JetBrains: Sky's The Limit Hackathon 2026** | Category 1 (VALORANT & Game Changers) + Bonus Track (Best AI-Powered Workflow Story)  
> **Live Public Judge Demo:** https://botpranav-01.github.io/c9-sightline/

**C9 Sightline** is a visual-first tactical intelligence war room built for Cloud9 and Cloud9 GC coaching staff. It transforms raw GRID `.jsonl.zst` series telemetry and 3D `val-ability-supplements` aim vectors into actionable utility heatmaps, ballistic/ray-cast landing projections, Operator & Odin angle-timing profiles, and match-day anti-strat playbooks.

---

## Key Innovations

1. **3D Aim-Ray & Ballistic Landing Projection (`backend/app/physics.py`)**
   - GRID logs ability casts at the caster's 2D position without final landing coordinates.
   - C9 Sightline joins `val-ability-supplements` on `grid_event_id`, respects every documented quality rule (`gap_exceeded` nearest-frame fallback, `missing_after` extrapolation, 1 Hz VCT Americas 2025 precision flagging), and projects landing zones via ground-plane ray casting (`ray_ground`) and 3D projectile physics (`ballistic` with velocity inheritance), calibrated against GRID `player-damaged-player` target coordinates.
   - Captures `in_grid: false` buy-phase Sentinel setups by matching supplement timestamps into round windows.

2. **Priority-Tiered Utility Scouting (`backend/app/ability_catalog.py`)**
   - Enforces the coaching priority order across all 29 VALORANT agents (including newer agents like Tejo, Waylay, Vyse, and Veto):
     1. **Placeables** (Cypher, Killjoy, Vyse, Chamber, Deadlock, Sage)
     2. **Recon & Info**
     3. **Smokes & Walls**
     4. **Reactive Stall / Mollies**
     5. **Flashes & Blinds**

3. **Operator & Odin Tendency Profiler (`backend/app/analytics.py`)**
   - Tracks weapon buy frequency by economy tier (`full_buy`, `force_half`, `eco`, `pistol`) and mid-round pickups/handoffs.
   - Classifies posture relative to each map's empirical spawn axis (**Aggressive Forward** vs. **Mid-Choke** vs. **Site Anchor**) across `0–20s`, `20–40s`, and `40s+` round windows—working uniformly on all 13 maps including `corrode` and `summit`.

4. **Evidence-Backed Insights, Self-Scouting & Anti-Strat Playbook (`frontend/src/App.tsx`)**
   - Zero chatbot prompt boxes—visual insight derivation with hard fractions (e.g., `68% — 34/50 rounds`) and a clickable **Round Evidence Drawer** (`series_id`, `round_num`, `player_name`, `quality`).
   - **1-Click Cloud9 Self-Scout** (`Cloud9` VCT Americas & `Cloud9 GC` Game Changers NA) + **Vs. Cloud9 Comparison** + **Exportable 1-Page Coach Brief**.

---

## Data License & Compliance Notice

This repository contains **zero GRID match data**. Clone the official hackathon starter dataset **outside** this repository as a sibling directory:

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
```

Set `STL_DATA_DIR` if your clone is located elsewhere (defaults to `../stl-hackathon-2026-grid-starter`). Derived caches are stored in `.cache/` and excluded via `.gitignore`.

---

## Quick Start

### 1. Backend (FastAPI + Python 3.12)
```bash
cd backend
python -m venv ../.venv
# Windows: ..\.venv\Scripts\activate   |   macOS/Linux: source ../.venv/bin/activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + TypeScript + Vite + Tailwind)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## JetBrains Tooling
- Built and maintained with **JetBrains PyCharm `2026.3.2`** (Python FastAPI backend, shared `.idea/runConfigurations/`, `pytest` runner), **JetBrains Air** (agentic frontend feature workflows), and **JetBrains AI** (automated regression test generation). See [AI_SHOWCASE.md](AI_SHOWCASE.md) for full workflow logs and screenshots.

![C9 Sightline Live Tactical Radar](docs/images/c9-sightline-radar.png)
