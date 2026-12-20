import type { Comparison, Offer, Route } from "../api/types";

let nextId = 1;
export function makeOffer(over: Partial<Offer> = {}): Offer {
  return {
    id: nextId++,
    search_id: 1,
    source: "demo:kiwi",
    origin: "GRU",
    price_total_brl: 1000,
    price_per_pax_brl: 1000,
    original_price: 1000,
    original_currency: "BRL",
    fx_rate: 1,
    airline: "LATAM",
    flight_number: "LA3000",
    departure_at: "2027-03-10T08:00:00",
    arrival_at: "2027-03-10T11:00:00",
    duration_minutes: 180,
    stops: 0,
    connections: [],
    cabin: "ECONOMY",
    baggage_included: false,
    fare_conditions: null,
    deeplink: "https://example.com/oferta",
    departure_date: "2027-03-10",
    return_date: null,
    collected_at: "2026-12-20T12:00:00Z",
    ...over,
  };
}

export const OFFERS: Offer[] = [
  makeOffer({ airline: "GOL", price_total_brl: 900, duration_minutes: 300, stops: 1, connections: ["BSB"], departure_at: "2027-03-10T19:30:00" }),
  makeOffer({ airline: "LATAM", price_total_brl: 1200, duration_minutes: 150, stops: 0, departure_at: "2027-03-10T07:00:00" }),
  makeOffer({ airline: "Azul", price_total_brl: 1100, duration_minutes: 150, stops: 0, departure_at: "2027-03-10T13:15:00", departure_date: "2027-03-11" }),
  makeOffer({ airline: "GOL", price_total_brl: 1500, duration_minutes: 420, stops: 2, connections: ["BSB", "CNF"], departure_at: "2027-03-10T02:00:00", deeplink: null }),
];

export function makeComparison(over: Partial<Comparison> = {}): Comparison {
  const w = { avg: 1000, min: 800, samples: 10, diff_vs_avg_pct: -10, diff_vs_min_pct: 12.5 };
  return {
    current: 900,
    previous: 1000,
    change_abs: -100,
    change_pct: -10,
    window_30: { days: 30, ...w },
    window_90: { days: 90, ...w },
    all_time_min: 800,
    all_time_min_at: "2026-11-01T12:00:00Z",
    diff_vs_all_time_min_pct: 12.5,
    percentile: 15,
    samples: 40,
    good_moment: true,
    good_moment_threshold: 20,
    explanation: "Explicação de teste",
    ...over,
  };
}

export function makeRoute(over: Partial<Route> = {}): Route {
  return {
    id: 1,
    name: "Férias",
    origin: "GRU",
    extra_origins: [],
    destination: "REC",
    trip_type: "round_trip",
    date_mode: "fixed",
    departure_date: "2027-03-10",
    return_date: "2027-03-17",
    flex_days: 3,
    month: null,
    trip_length_days: null,
    adults: 2,
    cabin: "ECONOMY",
    max_stops: null,
    target_price: 1000,
    alert_drop_percent: 10,
    alert_channels: [],
    frequency_per_day: 2,
    active: true,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    last_run_at: null,
    summary: {
      best_price: 950,
      previous_price: 1000,
      change_abs: -50,
      change_pct: -5,
      last_collected_at: new Date().toISOString(),
      sparkline: [],
      good_moment: true,
    },
    ...over,
  };
}
