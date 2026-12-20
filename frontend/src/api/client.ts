import type {
  Airport,
  Alert,
  CalendarDay,
  Comparison,
  HistoryPoint,
  Offer,
  ProviderInfo,
  Route,
  RouteInput,
  Search,
} from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

interface ValidationDetail {
  msg: string;
  loc?: (string | number)[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("Não foi possível conectar à API. Ela está rodando?", 0);
  }
  if (!res.ok) {
    let message = `Erro ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string | ValidationDetail[] };
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message = body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(" · ");
    } catch {
      /* corpo não-JSON */
    }
    throw new ApiError(message, res.status);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  listRoutes: () => request<Route[]>("/api/routes"),
  getRoute: (id: number) => request<Route>(`/api/routes/${id}`),
  createRoute: (data: RouteInput) =>
    request<Route>("/api/routes", { method: "POST", body: JSON.stringify(data) }),
  updateRoute: (id: number, data: RouteInput) =>
    request<Route>(`/api/routes/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteRoute: (id: number) => request<undefined>(`/api/routes/${id}`, { method: "DELETE" }),
  searchNow: (id: number) => request<Search>(`/api/routes/${id}/search`, { method: "POST" }),
  searches: (id: number, limit = 1) => request<Search[]>(`/api/routes/${id}/searches?limit=${limit}`),
  offers: (id: number) => request<Offer[]>(`/api/routes/${id}/offers`),
  comparison: (id: number) => request<Comparison>(`/api/routes/${id}/comparison`),
  history: (id: number, days = 90) =>
    request<HistoryPoint[]>(`/api/routes/${id}/history?days=${days}`),
  calendar: (id: number) => request<CalendarDay[]>(`/api/routes/${id}/calendar`),
  routeAlerts: (id: number) => request<Alert[]>(`/api/routes/${id}/alerts`),
  exportUrl: (id: number) => `${BASE}/api/routes/${id}/export.csv`,
  providers: () => request<ProviderInfo[]>("/api/providers"),
  airports: (q: string) => request<Airport[]>(`/api/airports?q=${encodeURIComponent(q)}`),
  channels: () => request<Record<string, boolean>>("/api/notifications/channels"),
};
