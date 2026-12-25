# AI-Powered Workflow Story — Building C9 Sightline with JetBrains

> **Bonus Track Submission:** Best AI-Powered Workflow Story

## Overview
This document tracks how **C9 Sightline** was engineered from scratch for the *Cloud9 × JetBrains: Sky's The Limit Hackathon 2026* using JetBrains IDEs and AI coding agents while strictly respecting the proprietary GRID data license (`AGENTS.md` / `LICENSE.md`).

## Architecture & Workflow Highlights
- **Data-Safe Workspace Isolation:** Kept `stl-hackathon-2026-grid-starter` as a sibling directory (`STL_DATA_DIR=../stl-hackathon-2026-grid-starter`), enforced `.gitignore` guards against `.zst`, `.jsonl`, `.duckdb`, and `meta/` leaks, and audited staged files before every commit.
- **Schema-Driven Engineering:** Streamed real `Cloud9 GC` (`2972877`) and `Cloud9` GRID feeds alongside `val-ability-supplements/README.md` to uncover edge cases before writing parsers:
  - `gap_exceeded` nearest-frame fallback vs `interpolated`
  - `in_grid: false` buy-phase Sentinel utility matching
  - 1 Hz VCT Americas 2025 low-rate confidence weighting
  - `series-!started-game` rollback filtering and multi-session handling
- **Verification Loop:** Automated `pytest` coverage across physics projection, streaming `.jsonl.zst` parsing, spatial clustering, and FastAPI endpoints, paired with strict TypeScript compilation (`tsc -b && vite build`) and live browser UI verification.

*(JetBrains IDE `.idea/`, Junie `.junie/`, and Air `.air/` session logs and screenshots will be appended here after final IDE inspection runs.)*
