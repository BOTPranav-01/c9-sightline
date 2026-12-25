import React from 'react';
import { RadarCast, SiteZone, UtilityCluster, WeaponCluster, WeaponObsPoint } from '../types';

interface Props {
  mapName: string;
  spawnAxis: { defender: [number, number]; attacker: [number, number] };
  siteZones?: SiteZone[];
  utilityClusters: UtilityCluster[];
  radarCasts: RadarCast[];
  weaponClusters: WeaponCluster[];
  weaponObs: WeaponObsPoint[];
  showUtility: boolean;
  showRays: boolean;
  showWeapons: boolean;
  showHeatmap: boolean;
  selectedClusterId: string | null;
  onSelectUtilityCluster: (c: UtilityCluster) => void;
  onSelectWeaponCluster: (w: WeaponCluster) => void;
}

const TIER_COLORS: Record<string, string> = {
  placeable: '#10b981',      // emerald
  recon: '#38bdf8',          // sky
  smoke: '#a855f7',          // purple
  reactive_stall: '#f59e0b', // amber
  flash: '#f43f5e',          // rose
  mobility_other: '#94a3b8', // slate
};

const TIME_COLORS: Record<string, string> = {
  '0-20s': '#ef4444',
  '20-40s': '#f59e0b',
  '40s+': '#38bdf8',
  buy_phase: '#10b981',
};

export const TacticalRadar: React.FC<Props> = ({
  mapName,
  spawnAxis,
  siteZones = [],
  utilityClusters,
  radarCasts,
  weaponClusters,
  weaponObs,
  showUtility,
  showRays,
  showWeapons,
  showHeatmap,
  selectedClusterId,
  onSelectUtilityCluster,
  onSelectWeaponCluster,
}) => {
  const size = 640;
  const pad = 28;
  const inner = size - pad * 2;

  const px = (nx: number) => pad + nx * inner;
  const py = (ny: number) => pad + ny * inner;

  const defPos = { x: px(spawnAxis.defender[0]), y: py(spawnAxis.defender[1]) };
  const atkPos = { x: px(spawnAxis.attacker[0]), y: py(spawnAxis.attacker[1]) };

  return (
    <div className="relative w-full aspect-square max-w-[660px] mx-auto rounded-2xl border border-zinc-800/90 bg-[#050507] overflow-hidden shadow-2xl shadow-black/80">
      {/* Map Header Overlay */}
      <div className="absolute top-3 left-3 z-10 flex items-center gap-2 rounded-lg bg-black/85 border border-red-500/30 px-3 py-1.5 backdrop-blur-sm">
        <span className="h-2 w-2 rounded-full bg-[#FF4655] animate-pulse" />
        <span className="text-xs font-bold uppercase tracking-widest text-[#FF4655]">{mapName}</span>
        <span className="text-[11px] text-zinc-400">Normalized GRID Radar</span>
      </div>

      {/* Legend Overlay */}
      <div className="absolute bottom-3 left-3 right-3 z-10 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-black/85 border border-zinc-800 px-3 py-1.5 text-[11px] backdrop-blur-sm">
        <div className="flex flex-wrap items-center gap-3">
          <span className="flex items-center gap-1 text-emerald-400"><i className="h-2 w-2 rounded-full bg-emerald-400 inline-block" /> Placeable</span>
          <span className="flex items-center gap-1 text-sky-400"><i className="h-2 w-2 rounded-full bg-sky-400 inline-block" /> Recon</span>
          <span className="flex items-center gap-1 text-purple-400"><i className="h-2 w-2 rounded-full bg-purple-400 inline-block" /> Smoke</span>
          <span className="flex items-center gap-1 text-amber-400"><i className="h-2 w-2 rounded-full bg-amber-400 inline-block" /> Stall</span>
          <span className="flex items-center gap-1 text-rose-400"><i className="h-2 w-2 rounded-full bg-rose-400 inline-block" /> Flash</span>
        </div>
        <div className="flex items-center gap-2 text-zinc-300">
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rotate-45 bg-[#FF4655]" /> Op 0–20s</span>
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rotate-45 bg-amber-400" /> 20–40s</span>
        </div>
      </div>

      <svg viewBox={`0 0 ${size} ${size}`} className="w-full h-full select-none">
        <defs>
          <radialGradient id="heatGradUtility" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#10b981" stopOpacity="0.42" />
            <stop offset="60%" stopColor="#FF4655" stopOpacity="0.14" />
            <stop offset="100%" stopColor="#050507" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="heatGradWeapon" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FF4655" stopOpacity="0.52" />
            <stop offset="60%" stopColor="#f59e0b" stopOpacity="0.16" />
            <stop offset="100%" stopColor="#050507" stopOpacity="0" />
          </radialGradient>
          <marker id="arrowHead" markerWidth="6" markerHeight="6" refX="4" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#FF4655" fillOpacity="0.75" />
          </marker>
        </defs>

        {/* Tactical Grid */}
        {Array.from({ length: 11 }).map((_, i) => {
          const pos = pad + (i / 10) * inner;
          return (
            <g key={i}>
              <line x1={pos} y1={pad} x2={pos} y2={size - pad} stroke={i === 5 ? '#3f151b' : '#18181b'} strokeWidth={i === 5 ? 1.4 : 0.8} strokeDasharray={i === 5 ? '4 4' : undefined} />
              <line x1={pad} y1={pos} x2={size - pad} y2={pos} stroke={i === 5 ? '#3f151b' : '#18181b'} strokeWidth={i === 5 ? 1.4 : 0.8} strokeDasharray={i === 5 ? '4 4' : undefined} />
            </g>
          );
        })}

        {/* Outer Playable Arena Frame */}
        <rect x={pad} y={pad} width={inner} height={inner} rx={12} fill="none" stroke="#27272a" strokeWidth={1.5} />

        {/* Spawn Axis Line & Tactical Depth Bands */}
        <line
          x1={defPos.x}
          y1={defPos.y}
          x2={atkPos.x}
          y2={atkPos.y}
          stroke="#27272a"
          strokeWidth={1.5}
          strokeDasharray="6 6"
        />
        {(() => {
          const midX = (defPos.x + atkPos.x) / 2;
          const midY = (defPos.y + atkPos.y) / 2;
          const dist = Math.hypot(atkPos.x - defPos.x, atkPos.y - defPos.y);
          return (
            <g opacity={0.4}>
              <circle cx={defPos.x} cy={defPos.y} r={dist * 0.22} fill="none" stroke="#FF4655" strokeWidth={1} strokeDasharray="3 5" />
              <circle cx={defPos.x} cy={defPos.y} r={dist * 0.42} fill="none" stroke="#f59e0b" strokeWidth={1} strokeDasharray="3 5" />
              <text x={midX} y={midY - 6} textAnchor="middle" fill="#71717a" fontSize="8.5" fontWeight="700">
                MID-MAP CONTEST ZONE
              </text>
            </g>
          );
        })()}
        <g>
          <circle cx={defPos.x} cy={defPos.y} r={14} fill="#FF465522" stroke="#FF4655" strokeWidth={1.5} />
          <text x={defPos.x} y={defPos.y + 3} textAnchor="middle" fill="#fda4af" fontSize="9" fontWeight="700">DEF</text>
          <circle cx={atkPos.x} cy={atkPos.y} r={14} fill="#e4e4e718" stroke="#a1a1aa" strokeWidth={1.5} />
          <text x={atkPos.x} y={atkPos.y + 3} textAnchor="middle" fill="#e4e4e7" fontSize="9" fontWeight="700">ATK</text>
        </g>

        {/* Empirical Bomb Site Zones (derived from plantBomb events) */}
        {siteZones.map((sz) => {
          const sx = px(sz.cx);
          const sy = py(sz.cy);
          return (
            <g key={sz.label} opacity={0.55}>
              <circle cx={sx} cy={sy} r={34} fill="#FF46550c" stroke="#FF4655" strokeWidth={1} strokeDasharray="4 4" />
              <text x={sx} y={sy + 44} textAnchor="middle" fill="#a1a1aa" fontSize="8.5" fontWeight="700">
                {sz.label}
              </text>
            </g>
          );
        })}

        {/* Heatmap Glow Layer */}
        {showHeatmap && showUtility && utilityClusters.map((uc) => (
          <circle
            key={`hm-u-${uc.cluster_id}`}
            cx={px(uc.cx)}
            cy={py(uc.cy)}
            r={Math.min(70, 24 + uc.round_rate_pct * 0.45)}
            fill="url(#heatGradUtility)"
          />
        ))}
        {showHeatmap && showWeapons && weaponClusters.map((wc) => (
          <circle
            key={`hm-w-${wc.cluster_id}`}
            cx={px(wc.cx)}
            cy={py(wc.cy)}
            r={Math.min(68, 22 + wc.obs_count * 4)}
            fill="url(#heatGradWeapon)"
          />
        ))}

        {/* 3D Aim Rays (Caster Origin -> Projected Landing, or Cluster Mean Vectors in Aggregate Preview) */}
        {showUtility && showRays && (radarCasts.length > 0
          ? radarCasts.slice(0, 180).map((c) => {
              const color = TIER_COLORS[c.tier] || '#94a3b8';
              const ox = px(c.origin_nx);
              const oy = py(c.origin_ny);
              const lx = px(c.landing_nx);
              const ly = py(c.landing_ny);
              const moved = Math.hypot(lx - ox, ly - oy) > 3;
              return (
                <g key={c.event_id} opacity={0.48}>
                  {moved && (
                    <line
                      x1={ox}
                      y1={oy}
                      x2={lx}
                      y2={ly}
                      stroke={color}
                      strokeWidth={1.2}
                      strokeDasharray="3 2"
                    />
                  )}
                  <circle cx={ox} cy={oy} r={2} fill="#cbd5e1" opacity={0.7} />
                  <circle cx={lx} cy={ly} r={3.2} fill={color} />
                </g>
              );
            })
          : utilityClusters.map((uc) => {
              if (uc.avg_origin_nx === undefined || uc.avg_origin_ny === undefined) return null;
              const color = TIER_COLORS[uc.tier] || '#94a3b8';
              const ox = px(uc.avg_origin_nx);
              const oy = py(uc.avg_origin_ny);
              const lx = px(uc.cx);
              const ly = py(uc.cy);
              if (Math.hypot(lx - ox, ly - oy) <= 4) return null;
              return (
                <g key={`mean-ray-${uc.cluster_id}`} opacity={0.72}>
                  <line
                    x1={ox}
                    y1={oy}
                    x2={lx}
                    y2={ly}
                    stroke={color}
                    strokeWidth={1.8}
                    strokeDasharray="4 3"
                    markerEnd="url(#arrowHead)"
                  />
                  <circle cx={ox} cy={oy} r={3} fill="#e4e4e7" />
                </g>
              );
            }))}

        {/* Raw Weapon Position Points */}
        {showWeapons && weaponObs.slice(0, 180).map((w, idx) => {
          const color = TIME_COLORS[w.time_bucket] || '#94a3b8';
          const wx = px(w.nx);
          const wy = py(w.ny);
          return (
            <rect
              key={`wo-${idx}`}
              x={wx - 3.2}
              y={wy - 3.2}
              width={6.4}
              height={6.4}
              transform={`rotate(45 ${wx} ${wy})`}
              fill={color}
              fillOpacity={0.65}
              stroke="#020617"
              strokeWidth={0.8}
            />
          );
        })}

        {/* Utility Hotspot Clusters (Clickable) */}
        {showUtility && utilityClusters.map((uc, idx) => {
          const color = TIER_COLORS[uc.tier] || '#94a3b8';
          const x = px(uc.cx);
          const y = py(uc.cy);
          const r = Math.max(11, Math.min(24, 9 + Math.sqrt(uc.rounds_count) * 3.2));
          const isSel = selectedClusterId === uc.cluster_id;
          return (
            <g
              key={uc.cluster_id}
              onClick={() => onSelectUtilityCluster(uc)}
              className="cursor-pointer transition-transform hover:scale-110"
            >
              {isSel && (
                <circle cx={x} cy={y} r={r + 6} fill="none" stroke="#ffffff" strokeWidth={2} strokeDasharray="3 2" />
              )}
              <circle cx={x} cy={y} r={r} fill={color} fillOpacity={0.28} stroke={color} strokeWidth={2} />
              <text x={x} y={y + 3.5} textAnchor="middle" fill="#f8fafc" fontSize="9.5" fontWeight="800">
                {Math.round(uc.round_rate_pct)}%
              </text>
              {(idx < 4 || isSel) && (
                <g transform={`translate(${x}, ${y - r - 7})`}>
                  <rect x={-44} y={-10} width={88} height={14} rx={4} fill="#020617e6" stroke={color} strokeWidth={0.8} />
                  <text x={0} y={0} textAnchor="middle" fill="#e2e8f0" fontSize="8" fontWeight="700">
                    {uc.ability_display.slice(0, 12)}
                  </text>
                </g>
              )}
              <title>{`${uc.ability_display} (${uc.agent}) — ${uc.round_rate_pct}% (${uc.rounds_count}/${uc.eligible_rounds} rds) at ${uc.zone_label}`}</title>
            </g>
          );
        })}

        {/* Weapon Hotspot Clusters (Clickable Diamonds) */}
        {showWeapons && weaponClusters.map((wc) => {
          const x = px(wc.cx);
          const y = py(wc.cy);
          const s = Math.max(12, Math.min(20, 10 + wc.obs_count));
          const isSel = selectedClusterId === wc.cluster_id;
          const color = TIME_COLORS[wc.dominant_time_bucket] || '#ef4444';
          return (
            <g
              key={wc.cluster_id}
              onClick={() => onSelectWeaponCluster(wc)}
              className="cursor-pointer"
            >
              {isSel && (
                <circle cx={x} cy={y} r={s + 7} fill="none" stroke="#ffffff" strokeWidth={2} />
              )}
              <polygon
                points={`${x},${y - s} ${x + s},${y} ${x},${y + s} ${x - s},${y}`}
                fill={color}
                fillOpacity={0.35}
                stroke={color}
                strokeWidth={2}
              />
              <text x={x} y={y + 3.5} textAnchor="middle" fill="#ffffff" fontSize="9" fontWeight="800">
                {wc.obs_count}
              </text>
              <title>{`${wc.zone_label} — ${wc.obs_count} obs (${wc.kills} kills, ${wc.first_kills} FK)`}</title>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
