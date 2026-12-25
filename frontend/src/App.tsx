import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Crosshair,
  Eye,
  Filter,
  GitCompare,
  Layers,
  Printer,
  Radar,
  Search,
  Shield,
  Sparkles,
  Target,
  X,
} from 'lucide-react';
import { TacticalRadar } from './components/TacticalRadar';
import { WeaponProfilerPanel } from './components/WeaponProfilerPanel';
import {
  EvidenceItem,
  ScoutingReport,
  TeamComparison,
  TeamOption,
  UtilityCluster,
  WeaponCluster,
} from './types';

type RightTab = 'insights' | 'weapons' | 'compare';

const TIER_OPTIONS = [
  { value: '', label: 'All Tiers (Priority Order)' },
  { value: 'placeable', label: '1. Placeable Setups (Cypher/KJ/Vyse/Chamber)' },
  { value: 'recon', label: '2. Recon & Info' },
  { value: 'smoke', label: '3. Smokes & Walls' },
  { value: 'reactive_stall', label: '4. Reactive Stall & Mollies' },
  { value: 'flash', label: '5. Flashes & Blinds' },
];

export function App() {
  const [teams, setTeams] = useState<TeamOption[]>([]);
  const [teamSearch, setTeamSearch] = useState('');
  const [selectedTeamId, setSelectedTeamId] = useState<string>('');
  const [baselineId, setBaselineId] = useState<string>('79');

  // Dynamic tactical filters
  const [maxSeries, setMaxSeries] = useState<number>(8);
  const [mapName, setMapName] = useState<string>('');
  const [side, setSide] = useState<string>('');
  const [playerId, setPlayerId] = useState<string>('');
  const [agent, setAgent] = useState<string>('');
  const [tier, setTier] = useState<string>('');
  const [timeBucket, setTimeBucket] = useState<string>('');
  const [eventName, setEventName] = useState<string>('');
  const [weapon, setWeapon] = useState<string>('operator');
  const [includeBuyPhase, setIncludeBuyPhase] = useState<boolean>(true);

  // Layer toggles on 2D radar
  const [showUtility, setShowUtility] = useState(true);
  const [showRays, setShowRays] = useState(true);
  const [showWeapons, setShowWeapons] = useState(true);
  const [showHeatmap, setShowHeatmap] = useState(true);

  const [rightTab, setRightTab] = useState<RightTab>('insights');
  const [report, setReport] = useState<ScoutingReport | null>(null);
  const [comparison, setComparison] = useState<TeamComparison | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedClusterId, setSelectedClusterId] = useState<string | null>(null);
  const [evidenceTitle, setEvidenceTitle] = useState<string>('');
  const [evidenceRows, setEvidenceRows] = useState<EvidenceItem[]>([]);
  const [demoMode, setDemoMode] = useState<'live' | 'snapshot'>('live');
  const [snapshotEmptyNote, setSnapshotEmptyNote] = useState<string | null>(null);

  useEffect(() => {
    const pickInitialTeam = (list: TeamOption[]) => {
      const preferred = list.find((t) => t.team_id === '79') || list.find((t) => !t.is_cloud9 && t.series_count >= 6) || list[0];
      if (preferred) setSelectedTeamId(preferred.team_id);
    };

    fetch('/api/teams')
      .then(async (r) => {
        const ct = r.headers.get('content-type') || '';
        if (!r.ok || !ct.includes('application/json')) throw new Error('API unavailable');
        return r.json();
      })
      .then((data) => {
        setDemoMode('live');
        pickInitialTeam(data.teams || []);
        setTeams(data.teams || []);
      })
      .catch(() => {
        fetch('./demo-snapshot/teams.json')
          .then((r) => {
            if (!r.ok) throw new Error('Snapshot unavailable');
            return r.json();
          })
          .then((data) => {
            const list: TeamOption[] = data.teams || [];
            setDemoMode('snapshot');
            setTeams(list);
            pickInitialTeam(list);
          })
          .catch((err) => setError(err.message));
      });
  }, []);

  useEffect(() => {
    if (!selectedTeamId) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    if (demoMode === 'snapshot') {
      const url = mapName
        ? `./demo-snapshot/reports/${selectedTeamId}_${mapName}.json`
        : `./demo-snapshot/reports/${selectedTeamId}.json`;
      fetch(url, { signal: controller.signal })
        .then((r) => (r.ok ? r.json() : fetch(`./demo-snapshot/reports/${selectedTeamId}.json`, { signal: controller.signal }).then((fb) => fb.json())))
        .then((raw: ScoutingReport) => {
          const filteredClusters = raw.utility_clusters.filter((uc) => {
            if (side && uc.dominant_side !== side) return false;
            if (tier && uc.tier !== tier) return false;
            if (timeBucket && uc.dominant_time_bucket !== timeBucket) return false;
            if (agent && uc.agent !== agent) return false;
            return true;
          });
          const filteredWClusters = raw.weapon_profiler.clusters.filter((wc) => {
            if (side && wc.dominant_side !== side) return false;
            if (timeBucket && wc.dominant_time_bucket !== timeBucket) return false;
            return true;
          });
          setReport({
            ...raw,
            utility_clusters: filteredClusters,
            weapon_profiler: { ...raw.weapon_profiler, clusters: filteredWClusters },
          });
          setSelectedClusterId(null);
          setEvidenceRows([]);
          setSnapshotEmptyNote(null);
        })
        .catch((err) => {
          if (err.name !== 'AbortError') setError(err.message);
        })
        .finally(() => setLoading(false));
      return () => controller.abort();
    }

    const params = new URLSearchParams();
    params.set('max_series', String(maxSeries));
    if (mapName) params.set('map_name', mapName);
    if (side) params.set('side', side);
    if (playerId) params.set('player_id', playerId);
    if (agent) params.set('agent', agent);
    if (tier) params.set('tier', tier);
    if (timeBucket) params.set('time_bucket', timeBucket);
    if (eventName) params.set('event_name', eventName);
    params.set('weapon', weapon);
    params.set('include_buy_phase', String(includeBuyPhase));

    fetch(`/api/teams/${selectedTeamId}/report?${params.toString()}`, { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail || 'Failed to build scouting report');
        return r.json();
      })
      .then((data: ScoutingReport) => {
        setReport(data);
        setSelectedClusterId(null);
        setEvidenceRows([]);
        setSnapshotEmptyNote(null);
      })
      .catch((err) => {
        if (err.name !== 'AbortError') setError(err.message);
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [demoMode, selectedTeamId, mapName, side, playerId, agent, tier, timeBucket, eventName, weapon, includeBuyPhase, maxSeries]);

  useEffect(() => {
    if (rightTab !== 'compare' || !selectedTeamId) return;
    if (demoMode === 'snapshot') {
      fetch(`./demo-snapshot/comparisons/${selectedTeamId}_vs_${baselineId}.json`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => { if (d) setComparison(d); })
        .catch(() => {});
      return;
    }
    const params = new URLSearchParams({
      opponent_id: selectedTeamId,
      baseline_id: baselineId,
      weapon,
    });
    if (mapName) params.set('map_name', mapName);
    if (side) params.set('side', side);
    fetch(`/api/compare?${params.toString()}`)
      .then((r) => r.json())
      .then((d) => setComparison(d))
      .catch(() => {});
  }, [demoMode, rightTab, selectedTeamId, baselineId, mapName, side, weapon]);

  const filteredTeams = useMemo(() => {
    const q = teamSearch.trim().toLowerCase();
    if (!q) return teams;
    return teams.filter((t) => t.name.toLowerCase().includes(q) || t.other_names.toLowerCase().includes(q));
  }, [teams, teamSearch]);

  const resetSubFilters = (nextTeamId: string) => {
    setSelectedTeamId(nextTeamId);
    setMapName('');
    setPlayerId('');
    setAgent('');
    setEventName('');
  };

  const openUtilityCluster = (c: UtilityCluster) => {
    setSelectedClusterId(c.cluster_id);
    setEvidenceTitle(`${c.ability_display} (${c.agent.toUpperCase()}) • ${c.round_rate_pct}% at ${c.zone_label}`);
    setEvidenceRows(c.evidence);
    setSnapshotEmptyNote(
      c.evidence.length === 0
        ? `${c.rounds_count}/${c.eligible_rounds} rounds (${c.round_rate_pct}%) • ${c.dominant_player} (${c.dominant_side}, ${c.dominant_time_bucket}). Raw series/timestamp records are omitted from public previews per GRID license; run locally with STL_DATA_DIR for round-by-round drill-down.`
        : null,
    );
  };

  const openWeaponCluster = (w: WeaponCluster) => {
    setSelectedClusterId(w.cluster_id);
    setEvidenceTitle(`${weapon.toUpperCase()} Hotspot • ${w.zone_label} (${w.obs_count} obs)`);
    setEvidenceRows(w.evidence);
    setSnapshotEmptyNote(
      w.evidence.length === 0
        ? `${w.obs_count} observations across ${w.rounds_count} rounds (${w.kills} kills, ${w.first_kills} first kills). Run locally with STL_DATA_DIR for round-by-round drill-down.`
        : null,
    );
  };

  const c9Teams = teams.filter((t) => t.is_cloud9);

  return (
    <div className="min-h-screen bg-[#07070A] text-zinc-100 flex flex-col">
      {/* Top Tactical Command Bar */}
      <header className="no-print border-b border-red-950/60 bg-[#0B0C10]/95 backdrop-blur sticky top-0 z-30">
        <div className="max-w-[1680px] mx-auto px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#FF4655] to-red-700 flex items-center justify-center shadow-lg shadow-red-600/30">
              <Radar className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-extrabold tracking-tight text-white">C9 SIGHTLINE</h1>
                <span className="text-[10px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full bg-[#FF4655]/15 text-[#FF4655] border border-[#FF4655]/40">
                  VAL &amp; GC Scouting
                </span>
                {demoMode === 'snapshot' && (
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Public Aggregate Preview
                  </span>
                )}
              </div>
              <p className="text-[11px] text-zinc-400">
                3D Aim-Ray Utility Projection &amp; Operator Tendency Intelligence • GRID + Supplement Engine
              </p>
            </div>
          </div>

          {/* 1-Click Cloud9 Self-Scout & Print Brief */}
          <div className="flex flex-wrap items-center gap-2">
            {c9Teams.map((c9) => (
              <button
                key={c9.team_id}
                onClick={() => resetSubFilters(c9.team_id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition flex items-center gap-1.5 ${
                  selectedTeamId === c9.team_id
                    ? 'bg-[#FF4655] text-white border-red-400 shadow-md shadow-red-600/30'
                    : 'bg-[#121318] text-red-300 border-zinc-800 hover:border-[#FF4655]/60'
                }`}
              >
                <Shield className="w-3.5 h-3.5" />
                Self-Scout: {c9.name}
              </button>
            ))}

            <button
              onClick={() => window.print()}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#121318] hover:bg-zinc-900 border border-zinc-800 text-zinc-200 flex items-center gap-1.5 transition"
            >
              <Printer className="w-3.5 h-3.5 text-[#FF4655]" />
              Export Coach Brief
            </button>
          </div>
        </div>
      </header>

      {/* Error Banner */}
      {error && (
        <div className="no-print max-w-[1680px] w-full mx-auto px-4 pt-3">
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-2.5 text-xs text-rose-200 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        </div>
      )}

      {/* Main 3-Column Coach War Room */}
      <main className="no-print flex-1 max-w-[1680px] w-full mx-auto px-4 py-4 grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* LEFT RAIL: Target Team & Dynamic Coach Filters */}
        <aside className="lg:col-span-3 space-y-3.5">
          {/* Team Picker */}
          <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-3.5 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-[#FF4655] flex items-center gap-1.5">
                <Target className="w-3.5 h-3.5" /> Target Team ({teams.length})
              </span>
              {report?.team.is_cloud9 && (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-[#FF4655]/20 text-red-300 border border-[#FF4655]/30">SELF-SCOUT</span>
              )}
            </div>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-zinc-400 absolute left-2.5 top-2.5" />
              <input
                type="text"
                value={teamSearch}
                onChange={(e) => setTeamSearch(e.target.value)}
                placeholder="Search VCT / Game Changers team..."
                className="w-full rounded-lg bg-black border border-zinc-800 pl-8 pr-3 py-1.5 text-xs text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-[#FF4655]"
              />
            </div>
            <select
              value={selectedTeamId}
              onChange={(e) => resetSubFilters(e.target.value)}
              className="w-full rounded-lg bg-black border border-zinc-800 px-2.5 py-2 text-xs font-medium text-white focus:outline-none focus:border-[#FF4655]"
            >
              {filteredTeams.map((t) => (
                <option key={t.team_id} value={t.team_id}>
                  {t.name} ({t.series_count} series)
                </option>
              ))}
            </select>
          </div>

          {/* Dynamic Tactical Filters */}
          <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-3.5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-zinc-300 flex items-center gap-1.5">
                <Filter className="w-3.5 h-3.5 text-[#FF4655]" /> Tactical Filters
              </span>
              <button
                onClick={() => {
                  setMaxSeries(8);
                  setMapName('');
                  setSide('');
                  setPlayerId('');
                  setAgent('');
                  setTier('');
                  setTimeBucket('');
                  setEventName('');
                }}
                className="text-[11px] text-[#FF4655] hover:text-red-300"
              >
                Reset
              </button>
            </div>

            <div>
              <label htmlFor="sample-depth" className="text-[11px] font-semibold text-zinc-400 block mb-1">Sample Depth</label>
              <select
                id="sample-depth"
                value={maxSeries}
                onChange={(e) => setMaxSeries(Number(e.target.value))}
                className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
              >
                <option value={8}>8 series</option>
                <option value={15}>15 series</option>
                <option value={25}>25 series</option>
              </select>
            </div>

            {/* Map Chips */}
            <div>
              <label className="text-[11px] font-semibold text-zinc-400 block mb-1.5">Map</label>
              <div className="flex flex-wrap gap-1.5">
                {(report?.facets.maps || []).map((m) => {
                  const isActive = (mapName || report?.active_map) === m;
                  return (
                    <button
                      key={m}
                      onClick={() => setMapName(mapName === m ? '' : m)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-semibold capitalize border transition ${
                        isActive
                          ? 'bg-[#FF4655]/20 border-[#FF4655] text-red-200'
                          : 'bg-black border-zinc-800 text-zinc-400 hover:text-zinc-200'
                      }`}
                    >
                      {m}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Side + Time Window */}
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Side</label>
                <select
                  value={side}
                  onChange={(e) => setSide(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
                >
                  <option value="">Both Sides</option>
                  <option value="defender">Defender</option>
                  <option value="attacker">Attacker</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Round Window</label>
                <select
                  value={timeBucket}
                  onChange={(e) => setTimeBucket(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
                >
                  <option value="">All Timings</option>
                  <option value="buy_phase">Buy Phase (Setup)</option>
                  <option value="0-20s">0–20s (Early)</option>
                  <option value="20-40s">20–40s (Mid)</option>
                  <option value="40s+">40s+ (Late/Retake)</option>
                </select>
              </div>
            </div>

            {/* Utility Tier Priority */}
            <div>
              <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Utility Priority Tier</label>
              <select
                value={tier}
                onChange={(e) => setTier(e.target.value)}
                className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
              >
                {TIER_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </div>

            {/* Player + Agent */}
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Player</label>
                <select
                  value={playerId}
                  onChange={(e) => setPlayerId(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
                >
                  <option value="">All Players</option>
                  {(report?.facets.players || []).map(([pid, pname]) => (
                    <option key={pid} value={pid}>{pname}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Agent</label>
                <select
                  value={agent}
                  onChange={(e) => setAgent(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100 capitalize"
                >
                  <option value="">All Agents</option>
                  {(report?.facets.agents || []).map((ag) => (
                    <option key={ag} value={ag}>{ag}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Event + High-Impact Weapon */}
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Tournament</label>
                <select
                  value={eventName}
                  onChange={(e) => setEventName(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100"
                >
                  <option value="">All Events</option>
                  {(report?.facets.events || []).map((ev) => (
                    <option key={ev} value={ev}>{ev}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-semibold text-zinc-400 block mb-1">Focus Weapon</label>
                <select
                  value={weapon}
                  onChange={(e) => setWeapon(e.target.value)}
                  className="w-full rounded-lg bg-black border border-zinc-800 px-2 py-1.5 text-xs text-zinc-100 uppercase font-semibold"
                >
                  <option value="operator">Operator</option>
                  <option value="odin">Odin</option>
                  <option value="outlaw">Outlaw</option>
                  <option value="marshal">Marshal</option>
                </select>
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={includeBuyPhase}
                onChange={(e) => setIncludeBuyPhase(e.target.checked)}
                className="rounded border-zinc-700 bg-black accent-[#FF4655]"
              />
              Include Buy-Phase Sentinel Setups
            </label>
          </div>

          {/* Data Fidelity & Ballistic Calibration Telemetry */}
          {report && (
            <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-3.5 text-[11px] space-y-1.5">
              <div className="font-bold uppercase tracking-wider text-zinc-300 flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-emerald-400" /> Data Fidelity &amp; Evidence
              </div>
              <div className="flex justify-between text-zinc-400">
                <span>Sample Size</span>
                <span className="text-zinc-100 font-semibold">
                  {report.sample_summary.series_count} series • {report.sample_summary.games_count} maps • {report.sample_summary.rounds_count} rds
                </span>
              </div>
              <div className="flex justify-between text-zinc-400">
                <span>Utility Casts Analyzed</span>
                <span className="text-[#FF4655] font-semibold">{report.sample_summary.casts_count}</span>
              </div>
              {report.sample_summary.calibration.damage_calibration_samples > 0 && (
                <div className="flex justify-between text-zinc-400">
                  <span>Throw Model Error (Fitted)</span>
                  <span className="text-emerald-300 font-semibold">
                    {report.sample_summary.calibration.fitted_median_error_m ?? report.sample_summary.calibration.median_error_m}m median ({report.sample_summary.calibration.damage_calibration_samples} pts)
                  </span>
                </div>
              )}
              {report.sample_summary.low_rate_1hz_casts > 0 && (
                <div className="text-amber-300/90 pt-1">
                  Note: {report.sample_summary.low_rate_1hz_casts} casts from 1 Hz VCT Americas 2025 feeds (confidence weighted accordingly).
                </div>
              )}
            </div>
          )}
        </aside>

        {/* CENTER: 2D Tactical Radar & Evidence Drawer */}
        <section className="lg:col-span-5 space-y-3">
          {/* Layer Control Bar */}
          <div className="rounded-xl border border-zinc-800 bg-[#0D0E12] px-3 py-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-zinc-300 flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-[#FF4655]" /> Radar Layers
            </span>
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {[
                { label: 'Utility Clusters', val: showUtility, set: setShowUtility },
                { label: '3D Aim Rays', val: showRays, set: setShowRays },
                { label: `${weapon.toUpperCase()} Angles`, val: showWeapons, set: setShowWeapons },
                { label: 'Heatmap Glow', val: showHeatmap, set: setShowHeatmap },
              ].map((l) => (
                <button
                  key={l.label}
                  onClick={() => l.set(!l.val)}
                  className={`px-2.5 py-1 rounded-md font-semibold border transition ${
                    l.val
                      ? 'bg-[#FF4655]/20 border-[#FF4655]/60 text-red-200'
                      : 'bg-black border-zinc-800 text-zinc-500'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>
          </div>

          {/* Radar Canvas */}
          <div className={`relative ${!report ? 'min-h-[520px]' : ''}`}>
            {loading && (
              <div className="absolute inset-0 z-20 rounded-2xl bg-black/80 backdrop-blur-sm flex flex-col items-center justify-center gap-2 border border-zinc-800">
                <div className="h-8 w-8 rounded-full border-2 border-[#FF4655] border-t-transparent animate-spin" />
                <span className="text-xs font-semibold text-red-200">Streaming Zstandard GRID feeds &amp; 3D ability supplements...</span>
              </div>
            )}
            {report && (
              <TacticalRadar
                mapName={report.active_map}
                spawnAxis={report.spawn_axis}
                siteZones={report.site_zones}
                utilityClusters={report.utility_clusters}
                radarCasts={report.radar_casts}
                weaponClusters={report.weapon_profiler.clusters}
                weaponObs={report.weapon_profiler.observations}
                showUtility={showUtility}
                showRays={showRays}
                showWeapons={showWeapons}
                showHeatmap={showHeatmap}
                selectedClusterId={selectedClusterId}
                onSelectUtilityCluster={openUtilityCluster}
                onSelectWeaponCluster={openWeaponCluster}
              />
            )}
          </div>

          {/* Interactive Round Evidence Drawer */}
          {(evidenceRows.length > 0 || snapshotEmptyNote) && (
            <div className="rounded-2xl border border-[#FF4655]/50 bg-[#0D0E12] p-3.5 shadow-xl">
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-bold text-[#FF4655] flex items-center gap-1.5">
                  <Eye className="w-4 h-4" /> Evidence Drill-Down: {evidenceTitle}
                </h4>
                <button
                  onClick={() => {
                    setEvidenceRows([]);
                    setSnapshotEmptyNote(null);
                  }}
                  className="text-zinc-400 hover:text-white"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              {snapshotEmptyNote ? (
                <p className="text-xs text-zinc-300 leading-relaxed">{snapshotEmptyNote}</p>
              ) : (
                <div className="max-h-44 overflow-y-auto divide-y divide-zinc-800/80 text-[11px]">
                  {evidenceRows.map((ev, i) => (
                    <div key={i} className="py-1.5 flex items-center justify-between gap-2">
                      <span className="text-zinc-200 font-medium">
                        Series <code className="text-[#FF4655]">{ev.series_id}</code> • Rd {ev.round_num} • {ev.player_name} ({ev.side})
                      </span>
                      <span className="text-zinc-400 shrink-0">
                        {ev.time_bucket} • {ev.event_name.split(' - ')[0]}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>

        {/* RIGHT PANEL: Tabbed Coaching Intelligence */}
        <section className="lg:col-span-4 space-y-3">
          {/* Tabs */}
          <div className="grid grid-cols-3 rounded-xl border border-zinc-800 bg-[#0D0E12] p-1 gap-1">
            {[
              { id: 'insights' as RightTab, label: 'Insights', icon: Sparkles },
              { id: 'weapons' as RightTab, label: `${weapon.toUpperCase()}`, icon: Crosshair },
              { id: 'compare' as RightTab, label: 'Vs. Cloud9', icon: GitCompare },
            ].map((tb) => {
              const Icon = tb.icon;
              const active = rightTab === tb.id;
              return (
                <button
                  key={tb.id}
                  onClick={() => setRightTab(tb.id)}
                  className={`py-2 px-2 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                    active ? 'bg-[#FF4655] text-white shadow' : 'text-zinc-400 hover:text-white'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span className="truncate">{tb.label}</span>
                </button>
              );
            })}
          </div>

          {report && rightTab === 'insights' && (
            <div className="space-y-3.5">
              {/* Auto-Generated Tactical Insights */}
              <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-4 space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#FF4655]">
                  Data-Backed Tendency Callouts
                </h3>
                {report.insights.length === 0 ? (
                  <p className="text-xs text-zinc-400">Select a map or widen filters to surface high-confidence patterns.</p>
                ) : (
                  <div className="space-y-2">
                    {report.insights.map((ins) => (
                      <div
                        key={ins.id}
                        onClick={() => {
                          const uc = report.utility_clusters.find((c) => c.cluster_id === ins.cluster_id);
                          if (uc) openUtilityCluster(uc);
                          const wc = report.weapon_profiler.clusters.find((c) => c.cluster_id === ins.cluster_id);
                          if (wc) openWeaponCluster(wc);
                        }}
                        className="rounded-xl border border-zinc-800 bg-black/75 hover:border-[#FF4655]/70 p-3 cursor-pointer transition"
                      >
                        <p className="text-xs font-semibold text-white leading-relaxed">{ins.headline}</p>
                        <div className="mt-1.5 flex items-center justify-between text-[11px] text-zinc-400">
                          <span className="text-emerald-400 font-medium">{ins.evidence_stat}</span>
                          <span>Conf: {Math.round(ins.confidence * 100)}%</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Anti-Strat Counter-Play Rules */}
              <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-4 space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-400">
                  Cloud9 Anti-Strat Counter-Plays
                </h3>
                <div className="space-y-2">
                  {report.anti_strats.map((asItem, idx) => (
                    <div key={idx} className="rounded-xl border border-zinc-800 bg-black/75 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-white">{asItem.target}</span>
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                            asItem.priority === 'HIGH'
                              ? 'bg-[#FF4655]/20 text-red-300 border border-[#FF4655]/40'
                              : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                          }`}
                        >
                          {asItem.priority}
                        </span>
                      </div>
                      <p className="text-[11px] text-zinc-400 mt-1">{asItem.trigger}</p>
                      <p className="text-xs text-red-200 mt-1.5 font-medium">{asItem.counter_play}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Top Utility Setups List */}
              <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-4 space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-300">
                  Priority Utility Hotspots ({report.active_map.toUpperCase()})
                </h3>
                <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                  {report.utility_clusters.slice(0, 12).map((uc) => (
                    <button
                      key={uc.cluster_id}
                      onClick={() => openUtilityCluster(uc)}
                      className={`w-full text-left rounded-lg border px-3 py-2 transition ${
                        selectedClusterId === uc.cluster_id
                          ? 'border-[#FF4655] bg-red-950/30'
                          : 'border-zinc-800 bg-black/60 hover:border-zinc-700'
                      }`}
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-white">
                          {uc.ability_display} <span className="text-zinc-400 font-normal">({uc.agent})</span>
                        </span>
                        <span className="font-bold text-emerald-400">{uc.round_rate_pct}% ({uc.rounds_count}/{uc.eligible_rounds})</span>
                      </div>
                      <div className="text-[11px] text-zinc-400 mt-0.5">
                        {uc.tier_label} • {uc.dominant_player} • {uc.zone_label} • {uc.dominant_time_bucket}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {report && rightTab === 'weapons' && (
            <WeaponProfilerPanel report={report} onSelectCluster={openWeaponCluster} />
          )}

          {rightTab === 'compare' && (
            <div className="rounded-2xl border border-zinc-800 bg-[#0D0E12] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#FF4655]">
                  Head-to-Head vs. Cloud9
                </h3>
                <select
                  value={baselineId}
                  onChange={(e) => setBaselineId(e.target.value)}
                  className="rounded-lg bg-black border border-zinc-800 px-2 py-1 text-xs text-white"
                >
                  {c9Teams.map((c9) => (
                    <option key={c9.team_id} value={c9.team_id}>{c9.name}</option>
                  ))}
                </select>
              </div>
              {comparison ? (
                <div className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-2.5">
                    {[comparison.opponent, comparison.cloud9_baseline].map((sideData, idx) => {
                      const opRow = sideData.weapon_profiler.buy_summary.find((b) => b.weapon === weapon);
                      const placeables = sideData.tier_breakdown.find((t) => t.tier === 'placeable')?.count || 0;
                      return (
                        <div key={idx} className="rounded-xl border border-zinc-800 bg-black/75 p-3 space-y-1.5">
                          <div className="font-bold text-white truncate">{sideData.team.team_name}</div>
                          <div className="text-[11px] text-zinc-400">
                            {sideData.sample_summary.rounds_count} rds on {comparison.map_name.toUpperCase()}
                          </div>
                          <div className="pt-1 text-emerald-400 font-semibold">Placeables: {placeables} casts</div>
                          <div className="text-[#FF4655] font-semibold">
                            {weapon.toUpperCase()} Rate: {opRow ? `${opRow.round_share_pct}%` : '0%'}
                          </div>
                          <div className="text-zinc-300 text-[11px]">
                            Win w/ {weapon}: {opRow ? `${opRow.win_rate_pct}%` : '0%'}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <div className="text-[11px] text-zinc-400">
                    Top Opponent Setup: {comparison.opponent.top_clusters[0]?.ability_display || 'N/A'} (
                    {comparison.opponent.top_clusters[0]?.round_rate_pct || 0}%) vs Cloud9:{' '}
                    {comparison.cloud9_baseline.top_clusters[0]?.ability_display || 'N/A'} (
                    {comparison.cloud9_baseline.top_clusters[0]?.round_rate_pct || 0}%)
                  </div>
                </div>
              ) : (
                <p className="text-xs text-zinc-400">Loading comparison...</p>
              )}
            </div>
          )}
        </section>
      </main>

      {/* Printable 1-Page Match-Day Coach Brief */}
      {report && (
        <section className="hidden print-only p-8 max-w-4xl mx-auto text-slate-900">
          <h1 className="text-2xl font-bold border-b pb-2 mb-4">
            C9 SIGHTLINE — Match-Day Scouting Brief: {report.team.team_name} ({report.active_map.toUpperCase()})
          </h1>
          <p className="text-sm mb-4">
            Sample: {report.sample_summary.series_count} series, {report.sample_summary.games_count} maps,{' '}
            {report.sample_summary.rounds_count} rounds, {report.sample_summary.casts_count} utility casts.
          </p>
          <h2 className="text-lg font-bold mt-4 mb-2">Key Tactical Tendencies</h2>
          <ul className="list-disc pl-5 space-y-1 text-sm">
            {report.insights.map((ins) => (
              <li key={ins.id}><strong>{ins.headline}</strong> ({ins.evidence_stat})</li>
            ))}
          </ul>
          <h2 className="text-lg font-bold mt-4 mb-2">Recommended Cloud9 Anti-Strats</h2>
          <ul className="list-disc pl-5 space-y-1 text-sm">
            {report.anti_strats.map((a, i) => (
              <li key={i}><strong>[{a.priority}] {a.target}:</strong> {a.counter_play} ({a.trigger})</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

export default App;
