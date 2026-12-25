export interface TeamOption {
  team_id: string;
  name: string;
  other_names: string;
  series_count: number;
  events: string[];
  is_cloud9: boolean;
}

export interface EvidenceItem {
  series_id: string;
  event_name: string;
  round_num: number;
  player_name: string;
  side: string;
  time_bucket: string;
  round_elapsed_s: number;
  quality?: string;
  obs_kind?: string;
  first_kill?: boolean;
  occurred_at: string;
}

export interface UtilityCluster {
  cluster_id: string;
  tier: string;
  tier_label: string;
  ability: string;
  ability_display: string;
  agent: string;
  dominant_player: string;
  dominant_side: string;
  dominant_time_bucket: string;
  cx: number;
  cy: number;
  avg_origin_nx?: number;
  avg_origin_ny?: number;
  zone_label: string;
  cast_count: number;
  rounds_count: number;
  eligible_rounds: number;
  round_rate_pct: number;
  avg_confidence: number;
  evidence: EvidenceItem[];
}

export interface RadarCast {
  event_id: string;
  series_id: string;
  round_num: number;
  side: string;
  player_name: string;
  agent: string;
  ability: string;
  ability_display: string;
  tier: string;
  time_bucket: string;
  round_elapsed_s: number;
  origin_nx: number;
  origin_ny: number;
  landing_nx: number;
  landing_ny: number;
  confidence: number;
  quality: string;
  is_low_rate_1hz: boolean;
}

export interface WeaponBuyRow {
  weapon: string;
  rounds_bought: number;
  round_share_pct: number;
  full_buy_share_pct: number | null;
  win_rate_pct: number;
  top_holders: { player: string; agent: string; rounds: number }[];
}

export interface WeaponCluster {
  cluster_id: string;
  cx: number;
  cy: number;
  avg_origin_nx?: number;
  avg_origin_ny?: number;
  zone_label: string;
  posture: string;
  dominant_side: string;
  dominant_time_bucket: string;
  obs_count: number;
  kills: number;
  first_kills: number;
  rounds_count: number;
  evidence: EvidenceItem[];
}

export interface WeaponObsPoint {
  series_id: string;
  round_num: number;
  player_name: string;
  agent: string;
  side: string;
  weapon: string;
  obs_kind: string;
  time_bucket: string;
  round_elapsed_s: number;
  nx: number;
  ny: number;
  posture: string;
  zone_label: string;
  first_kill: boolean;
}

export interface TacticalInsight {
  id: string;
  category: string;
  tier: string;
  cluster_id: string | null;
  headline: string;
  evidence_stat: string;
  confidence: number;
}

export interface AntiStratRule {
  target: string;
  trigger: string;
  counter_play: string;
  priority: string;
}

export interface SiteZone {
  label: string;
  cx: number;
  cy: number;
  plants: number;
}

export interface ScoutingReport {
  team: { team_id: string; team_name: string; is_cloud9: boolean };
  active_map: string;
  spawn_axis: { defender: [number, number]; attacker: [number, number] };
  site_zones?: SiteZone[];
  sample_summary: {
    series_count: number;
    games_count: number;
    rounds_count: number;
    casts_count: number;
    radar_casts_count: number;
    low_rate_1hz_casts: number;
    calibration: {
      damage_calibration_samples: number;
      median_error_m: number | null;
      fitted_median_error_m?: number | null;
      fitted_abilities?: number;
      mean_error_m: number | null;
    };
  };
  facets: {
    maps: string[];
    events: string[];
    players: [string, string][];
    agents: string[];
  };
  tier_breakdown: { tier: string; label: string; count: number }[];
  top_abilities: { ability: string; display: string; tier: string; agent: string; count: number }[];
  utility_clusters: UtilityCluster[];
  radar_casts: RadarCast[];
  weapon_profiler: {
    selected_weapon: string;
    rounds_with_weapon: number;
    total_rounds: number;
    full_buy_rounds: number;
    buy_summary: WeaponBuyRow[];
    econ_breakdown: Record<string, number>;
    holder_breakdown: { player: string; agent: string; side: string; rounds: number }[];
    time_posture: Record<string, { aggressive_forward: number; mid_choke: number; site_anchor: number; total: number }>;
    clusters: WeaponCluster[];
    observations: WeaponObsPoint[];
  };
  insights: TacticalInsight[];
  anti_strats: AntiStratRule[];
}

export interface TeamComparison {
  map_name: string;
  opponent: {
    team: { team_id: string; team_name: string };
    sample_summary: ScoutingReport['sample_summary'];
    tier_breakdown: ScoutingReport['tier_breakdown'];
    top_clusters: UtilityCluster[];
    weapon_profiler: ScoutingReport['weapon_profiler'];
  };
  cloud9_baseline: {
    team: { team_id: string; team_name: string };
    sample_summary: ScoutingReport['sample_summary'];
    tier_breakdown: ScoutingReport['tier_breakdown'];
    top_clusters: UtilityCluster[];
    weapon_profiler: ScoutingReport['weapon_profiler'];
  };
}
