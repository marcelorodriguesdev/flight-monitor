const brlFmt = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const brl0Fmt = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  maximumFractionDigits: 0,
});

export const brl = (v: number | null | undefined): string => (v == null ? "—" : brlFmt.format(v));
export const brlShort = (v: number | null | undefined): string =>
  v == null ? "—" : brl0Fmt.format(v);

export const pct = (v: number | null | undefined, digits = 1): string =>
  v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(digits).replace(".", ",")}%`;

export function duration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h ? `${h}h${m ? ` ${String(m).padStart(2, "0")}min` : ""}` : `${m}min`;
}

export const stopsLabel = (n: number): string =>
  n === 0 ? "Direto" : n === 1 ? "1 escala" : `${n} escalas`;

/** Datas "YYYY-MM-DD" sem fuso (evita voltar um dia em UTC-3). */
export function parseDay(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

export const dayShort = (iso: string): string =>
  parseDay(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }).replace(".", "");

export const dayLong = (iso: string): string =>
  parseDay(iso).toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "short", year: "numeric" });

/** Horário local do voo (string sem fuso vinda da API). */
export const flightTime = (iso: string): string => iso.slice(11, 16);

export const dateTime = (iso: string | null | undefined): string =>
  iso
    ? new Date(iso).toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

export function relativeTime(iso: string | null | undefined, now = new Date()): string {
  if (!iso) return "nunca";
  const diff = (now.getTime() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "agora há pouco";
  if (diff < 3600) return `há ${Math.floor(diff / 60)} min`;
  if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`;
  return `há ${Math.floor(diff / 86400)} d`;
}

export const CABIN_LABEL: Record<string, string> = {
  ECONOMY: "Econômica",
  PREMIUM_ECONOMY: "Premium Economy",
  BUSINESS: "Executiva",
  FIRST: "Primeira",
};

export function sourceLabel(source: string): string {
  const map: Record<string, string> = {
    "demo:google_flights": "Google Flights (demo)",
    "demo:kiwi": "Kiwi (demo)",
    "demo:amadeus": "Amadeus (demo)",
    amadeus: "Amadeus",
    serpapi: "Google Flights",
    kiwi: "Kiwi.com",
    duffel: "Duffel",
  };
  return map[source] ?? source.replace(/^scraper:/, "").replace(/^\w/, (c) => c.toUpperCase());
}

export function routeTitle(r: { name: string | null; origin: string; destination: string }): string {
  return r.name || `${r.origin} → ${r.destination}`;
}

export function datesLabel(r: {
  date_mode: string;
  departure_date: string | null;
  return_date: string | null;
  flex_days: number;
  month: string | null;
  trip_type: string;
  trip_length_days: number | null;
}): string {
  if (r.date_mode === "month" && r.month) {
    const [y, m] = r.month.split("-").map(Number);
    const label = new Date(y ?? 2000, (m ?? 1) - 1, 1).toLocaleDateString("pt-BR", {
      month: "long",
      year: "numeric",
    });
    const stay = r.trip_type === "round_trip" ? ` · ${r.trip_length_days ?? 7} noites` : "";
    return `Qualquer dia de ${label}${stay}`;
  }
  if (!r.departure_date) return "—";
  const flex = r.date_mode === "flex" ? ` (±${r.flex_days}d)` : "";
  const ret = r.return_date ? ` → ${dayShort(r.return_date)}` : "";
  return `${dayShort(r.departure_date)}${ret}${flex}`;
}

/** "GRU/CGH/VCP": origem principal + extras. */
export const originsLabel = (r: { origin: string; extra_origins?: string[] }): string =>
  [r.origin, ...(r.extra_origins ?? [])].join("/");
