import type { Offer } from "../api/types";

export type SortKey = "price" | "duration" | "stops" | "airline" | "departure";
export type TimeWindow = "all" | "dawn" | "morning" | "afternoon" | "night";

export interface Filters {
  airline: string;
  maxStops: number | null;
  timeWindow: TimeWindow;
  maxPrice: number | null;
  date: string;
}

export const DEFAULT_FILTERS: Filters = {
  airline: "",
  maxStops: null,
  timeWindow: "all",
  maxPrice: null,
  date: "",
};

export const WINDOWS: Record<Exclude<TimeWindow, "all">, [number, number, string]> = {
  dawn: [0, 6, "Madrugada (0h–6h)"],
  morning: [6, 12, "Manhã (6h–12h)"],
  afternoon: [12, 18, "Tarde (12h–18h)"],
  night: [18, 24, "Noite (18h–24h)"],
};

const hourOf = (o: Offer) => Number(o.departure_at.slice(11, 13));

export function filterOffers(offers: Offer[], f: Filters): Offer[] {
  return offers.filter((o) => {
    if (f.airline && o.airline !== f.airline) return false;
    if (f.maxStops != null && o.stops > f.maxStops) return false;
    if (f.maxPrice != null && o.price_total_brl > f.maxPrice) return false;
    if (f.date && o.departure_date !== f.date) return false;
    if (f.timeWindow !== "all") {
      const [from, to] = WINDOWS[f.timeWindow];
      const h = hourOf(o);
      if (h < from || h >= to) return false;
    }
    return true;
  });
}

export function sortOffers(offers: Offer[], key: SortKey, asc: boolean): Offer[] {
  const get = (o: Offer): number | string => {
    switch (key) {
      case "price":
        return o.price_total_brl;
      case "duration":
        return o.duration_minutes;
      case "stops":
        return o.stops;
      case "airline":
        return o.airline.toLowerCase();
      case "departure":
        return o.departure_at;
    }
  };
  const dir = asc ? 1 : -1;
  return [...offers].sort((a, b) => {
    const va = get(a);
    const vb = get(b);
    if (va < vb) return -dir;
    if (va > vb) return dir;
    return a.price_total_brl - b.price_total_brl;
  });
}

/** IDs da oferta mais barata e da mais rápida (empate em duração: a mais barata). */
export function pickBadges(offers: Offer[]): { cheapest?: number; fastest?: number } {
  const first = offers[0];
  if (!first) return {};
  let cheapest = first;
  let fastest = first;
  for (const o of offers) {
    if (o.price_total_brl < cheapest.price_total_brl) cheapest = o;
    if (
      o.duration_minutes < fastest.duration_minutes ||
      (o.duration_minutes === fastest.duration_minutes && o.price_total_brl < fastest.price_total_brl)
    )
      fastest = o;
  }
  return { cheapest: cheapest.id, fastest: fastest.id };
}

