export type TripType = "one_way" | "round_trip";
export type DateMode = "fixed" | "flex" | "month";
export type Cabin = "ECONOMY" | "PREMIUM_ECONOMY" | "BUSINESS" | "FIRST";
export type Channel = "email" | "telegram";

export interface RouteInput {
  name: string | null;
  origin: string;
  extra_origins: string[];
  destination: string;
  trip_type: TripType;
  date_mode: DateMode;
  departure_date: string | null;
  return_date: string | null;
  flex_days: number;
  month: string | null;
  trip_length_days: number | null;
  adults: number;
  cabin: Cabin;
  max_stops: number | null;
  target_price: number | null;
  alert_drop_percent: number | null;
  alert_channels: Channel[];
  frequency_per_day: 1 | 2 | 4;
  active: boolean;
}

export interface SparkPoint {
  t: string;
  price: number;
}

export interface RouteSummary {
  best_price: number | null;
  previous_price: number | null;
  change_abs: number | null;
  change_pct: number | null;
  last_collected_at: string | null;
  sparkline: SparkPoint[];
  good_moment: boolean;
}

export interface Route extends RouteInput {
  id: number;
  created_at: string;
  updated_at: string;
  last_run_at: string | null;
  summary: RouteSummary | null;
}

export interface Offer {
  id: number;
  search_id: number;
  source: string;
  origin: string | null;
  price_total_brl: number;
  price_per_pax_brl: number;
  original_price: number;
  original_currency: string;
  fx_rate: number;
  airline: string;
  flight_number: string | null;
  departure_at: string;
  arrival_at: string;
  duration_minutes: number;
  stops: number;
  connections: string[];
  cabin: string;
  baggage_included: boolean | null;
  fare_conditions: string | null;
  deeplink: string | null;
  departure_date: string;
  return_date: string | null;
  collected_at: string;
}

export type ProviderRunStatus = "ok" | "slow" | "blocked" | "error" | "not_configured";

export interface ProviderRun {
  status: ProviderRunStatus;
  elapsed_ms: number;
  offers: number;
  error: string | null;
  attempts: number;
}

export interface Search {
  id: number;
  route_id: number;
  trigger: string;
  status: "running" | "ok" | "partial" | "failed";
  started_at: string;
  finished_at: string | null;
  provider_status: Record<string, ProviderRun>;
  offers_count: number;
  best_price: number | null;
}

export interface WindowStats {
  days: number;
  avg: number | null;
  min: number | null;
  samples: number;
  diff_vs_avg_pct: number | null;
  diff_vs_min_pct: number | null;
}

export interface Comparison {
  current: number | null;
  previous: number | null;
  change_abs: number | null;
  change_pct: number | null;
  window_30: WindowStats;
  window_90: WindowStats;
  all_time_min: number | null;
  all_time_min_at: string | null;
  diff_vs_all_time_min_pct: number | null;
  percentile: number | null;
  samples: number;
  good_moment: boolean;
  good_moment_threshold: number;
  explanation: string;
}

export interface HistoryPoint {
  collected_at: string;
  source: string;
  price: number;
}

export interface CalendarDay {
  departure_date: string;
  price: number;
  source: string;
}

export interface Alert {
  id: number;
  route_id: number;
  kind: "target" | "drop";
  price_brl: number;
  previous_price_brl: number | null;
  message: string;
  channels: string[];
  delivery: Record<string, string>;
  created_at: string;
}

export interface ProviderInfo {
  name: string;
  label: string;
  kind: "api" | "scraper" | "demo";
  enabled: boolean;
  configured: boolean;
  last_status: ProviderRunStatus | null;
  last_elapsed_ms: number | null;
  last_error: string | null;
  last_checked_at: string | null;
}

export interface Airport {
  iata: string;
  name: string;
  city: string;
  country: string;
}
