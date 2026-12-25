import React from 'react';
import { Crosshair, ShieldAlert, TrendingUp } from 'lucide-react';
import { ScoutingReport, WeaponCluster } from '../types';

interface Props {
  report: ScoutingReport;
  onSelectCluster: (cluster: WeaponCluster) => void;
}

export const WeaponProfilerPanel: React.FC<Props> = ({ report, onSelectCluster }) => {
  const wp = report.weapon_profiler;
  const windows = ['0-20s', '20-40s', '40s+'] as const;

  return (
    <div className="space-y-4">
      {/* Buy & Win Impact Matrix */}
      <div className="rounded-xl border border-zinc-800 bg-[#0D0E12] p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[#FF4655] flex items-center gap-1.5">
            <Crosshair className="w-4 h-4" /> High-Impact Weapon Economy Matrix
          </h3>
          <span className="text-[11px] text-zinc-400">{wp.total_rounds} rounds • {wp.full_buy_rounds} full-buys</span>
        </div>
        <div className="grid grid-cols-2 gap-2.5">
          {wp.buy_summary.map((row) => (
            <div
              key={row.weapon}
              className={`rounded-lg border p-3 ${
                row.weapon === wp.selected_weapon
                  ? 'border-[#FF4655]/70 bg-red-950/25'
                  : 'border-zinc-800 bg-black/60'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide text-white">{row.weapon}</span>
                <span className="text-[11px] font-semibold text-red-400 whitespace-nowrap">{row.rounds_bought} rds ({row.round_share_pct}%)</span>
              </div>
              <div className="mt-1.5 flex items-center justify-between text-[11px] text-zinc-400">
                <span>Win Rate: <strong className="text-emerald-400">{row.win_rate_pct}%</strong></span>
                {row.full_buy_share_pct !== null && (
                  <span>Full-Buy: <strong className="text-zinc-200">{row.full_buy_share_pct}%</strong></span>
                )}
              </div>
              {row.top_holders.length > 0 && (
                <div className="mt-2 text-[11px] text-zinc-300 truncate">
                  Primary: {row.top_holders.map((h) => `${h.player} (${h.agent}, ${h.rounds})`).join(', ')}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Time-Window x Posture Breakdown (0-20s vs 20-40s vs 40s+) */}
      <div className="rounded-xl border border-zinc-800 bg-[#0D0E12] p-4">
        <h3 className="text-xs font-bold uppercase tracking-wider text-amber-300 flex items-center gap-1.5 mb-3">
          <TrendingUp className="w-4 h-4" /> {wp.selected_weapon.toUpperCase()} Posture Timing (0–20s / 20–40s / 40s+)
        </h3>
        <div className="space-y-3">
          {windows.map((win) => {
            const st = wp.time_posture[win] || { aggressive_forward: 0, mid_choke: 0, site_anchor: 0, total: 0 };
            const tot = Math.max(st.total, 1);
            const aggPct = Math.round((100 * st.aggressive_forward) / tot);
            const midPct = Math.round((100 * st.mid_choke) / tot);
            const ancPct = Math.max(0, 100 - aggPct - midPct);
            return (
              <div key={win}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-semibold text-zinc-200">{win}</span>
                  <span className="text-zinc-400">
                    {st.total} obs ({aggPct}% Forward • {midPct}% Mid • {st.total ? ancPct : 0}% Anchor)
                  </span>
                </div>
                <div className="h-2.5 w-full rounded-full bg-black overflow-hidden flex border border-zinc-800">
                  {st.total > 0 && (
                    <>
                      <div style={{ width: `${aggPct}%` }} className="bg-[#FF4655]" title={`Aggressive Forward: ${aggPct}%`} />
                      <div style={{ width: `${midPct}%` }} className="bg-amber-400" title={`Mid-Choke: ${midPct}%`} />
                      <div style={{ width: `${ancPct}%` }} className="bg-zinc-500" title={`Site Anchor: ${ancPct}%`} />
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-2.5 flex gap-4 text-[11px] text-zinc-400">
          <span className="flex items-center gap-1"><i className="w-2.5 h-2.5 rounded-sm bg-[#FF4655] inline-block" /> Aggressive Forward</span>
          <span className="flex items-center gap-1"><i className="w-2.5 h-2.5 rounded-sm bg-amber-400 inline-block" /> Mid-Choke</span>
          <span className="flex items-center gap-1"><i className="w-2.5 h-2.5 rounded-sm bg-zinc-500 inline-block" /> Site Anchor</span>
        </div>
      </div>

      {/* Player & Agent Shifts + Hotspots */}
      <div className="rounded-xl border border-zinc-800 bg-[#0D0E12] p-4">
        <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-300 flex items-center gap-1.5 mb-2.5">
          <ShieldAlert className="w-4 h-4 text-[#FF4655]" /> {wp.selected_weapon.toUpperCase()} Hotspots &amp; Possession Shifts
        </h3>
        {wp.clusters.length === 0 ? (
          <p className="text-xs text-zinc-400">No position hotspots captured under the current filters.</p>
        ) : (
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {wp.clusters.map((wc) => (
              <button
                key={wc.cluster_id}
                onClick={() => onSelectCluster(wc)}
                className="w-full text-left rounded-lg border border-zinc-800 bg-black/70 hover:border-[#FF4655]/70 px-3 py-2 transition"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-white">{wc.zone_label}</span>
                  <span className="text-[#FF4655] font-bold">{wc.obs_count} obs • {wc.kills}K ({wc.first_kills} FK)</span>
                </div>
                <div className="text-[11px] text-zinc-400 mt-0.5">
                  {wc.dominant_side.toUpperCase()} • Peak window: {wc.dominant_time_bucket} • {wc.posture.replace('_', ' ')}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
