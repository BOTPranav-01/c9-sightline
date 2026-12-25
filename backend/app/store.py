"""Local DuckDB / file-backed cache and team-level orchestration over the GRID starter repo."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import pickle
import threading
from pathlib import Path
from typing import Any

from .analytics import build_team_scouting_report
from .config import get_cache_dir, get_data_dir, has_local_grid_data
from .parser import ParsedSeriesResult, load_val_index, parse_val_series


class SightlineStore:
    """Thread-safe caching store that streams GRID .zst series on demand."""

    def __init__(self, data_dir: Path | None = None, cache_dir: Path | None = None) -> None:
        self.data_dir = data_dir or get_data_dir()
        self.cache_dir = cache_dir or get_cache_dir()
        self._lock = threading.Lock()
        self._index: dict[str, Any] | None = None
        self._series_cache: dict[str, ParsedSeriesResult] = {}

    def is_live(self) -> bool:
        return (self.data_dir / "meta" / "games.csv").is_file() and (self.data_dir / "val" / "series.csv").is_file()

    def _get_index(self) -> dict[str, Any]:
        with self._lock:
            if self._index is None:
                self._index = load_val_index(self.data_dir)
            return self._index

    def list_teams(self) -> list[dict[str, Any]]:
        if not self.is_live():
            return []
        idx = self._get_index()
        teams = idx["teams"]
        team_series = idx["team_series_map"]
        out = []
        for tid, tm in teams.items():
            sids = team_series.get(tid, set())
            if not sids:
                continue
            out.append({
                "team_id": tid,
                "name": tm.name,
                "other_names": tm.other_names,
                "series_count": len(sids),
                "events": tm.events,
                "is_cloud9": tm.is_cloud9,
            })
        # Put Cloud9 and Cloud9 GC first, then sort by series_count desc
        out.sort(key=lambda t: (not t["is_cloud9"], -t["series_count"], t["name"].lower()))
        return out

    def get_parsed_series(self, series_id: str) -> ParsedSeriesResult:
        with self._lock:
            if series_id in self._series_cache:
                return self._series_cache[series_id]

        cache_file = self.cache_dir / f"series_{series_id}.pkl"
        if cache_file.is_file():
            try:
                with cache_file.open("rb") as f:
                    parsed = pickle.load(f)
                with self._lock:
                    self._series_cache[series_id] = parsed
                return parsed
            except Exception:
                pass

        idx = self._get_index()
        s_meta = idx["series"].get(series_id)
        if not s_meta:
            return ParsedSeriesResult(series_id=series_id, event_name="unknown")
        valid_games = {
            g["game_id"]
            for g in idx["games_by_series"].get(series_id, [])
            if g.get("game_id")
        }
        parsed = parse_val_series(s_meta, valid_game_ids=valid_games or None, data_dir=self.data_dir)
        try:
            with cache_file.open("wb") as f:
                pickle.dump(parsed, f, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception:
            pass
        with self._lock:
            self._series_cache[series_id] = parsed
        return parsed

    def get_team_report(
        self,
        team_id: str,
        filters: dict[str, str | None] | None = None,
        max_series: int = 8,
    ) -> dict[str, Any]:
        idx = self._get_index()
        tm = idx["teams"].get(team_id)
        team_name = tm.name if tm else f"Team {team_id}"
        sids = sorted(idx["team_series_map"].get(team_id, set()), reverse=True)[:max_series]
        if len(sids) > 1:
            with ThreadPoolExecutor(max_workers=4) as pool:
                parsed_list = list(pool.map(self.get_parsed_series, sids))
        else:
            parsed_list = [self.get_parsed_series(sid) for sid in sids]
        return build_team_scouting_report(team_id, team_name, parsed_list, filters=filters)

    def get_team_comparison(
        self,
        opponent_id: str,
        baseline_id: str = "79",
        map_name: str | None = None,
        side: str | None = None,
        weapon: str = "operator",
    ) -> dict[str, Any]:
        flt = {"map_name": map_name, "side": side, "weapon": weapon}
        opp = self.get_team_report(opponent_id, filters=flt)
        target_map = map_name or opp["active_map"]
        if not map_name:
            opp = self.get_team_report(opponent_id, filters={"map_name": target_map, "side": side, "weapon": weapon})
        base = self.get_team_report(baseline_id, filters={"map_name": target_map, "side": side, "weapon": weapon})
        return {
            "map_name": target_map,
            "opponent": {
                "team": opp["team"],
                "sample_summary": opp["sample_summary"],
                "tier_breakdown": opp["tier_breakdown"],
                "top_clusters": opp["utility_clusters"][:5],
                "weapon_profiler": opp["weapon_profiler"],
            },
            "cloud9_baseline": {
                "team": base["team"],
                "sample_summary": base["sample_summary"],
                "tier_breakdown": base["tier_breakdown"],
                "top_clusters": base["utility_clusters"][:5],
                "weapon_profiler": base["weapon_profiler"],
            },
        }


_STORE: SightlineStore | None = None


def get_store() -> SightlineStore:
    global _STORE
    if _STORE is None:
        _STORE = SightlineStore()
    return _STORE
