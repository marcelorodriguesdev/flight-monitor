import { Link } from "react-router-dom";
import type { Route } from "../api/types";
import { CABIN_LABEL, brl, datesLabel, originsLabel, relativeTime, routeTitle } from "../lib/format";
import ChangeIndicator from "./ChangeIndicator";
import Sparkline from "./Sparkline";

export default function RouteCard({
  route,
  onDelete,
  deleting = false,
}: {
  route: Route;
  onDelete?: (route: Route) => void;
  deleting?: boolean;
}) {
  const s = route.summary;
  const change = s?.change_pct ?? null;
  const trend = change == null || Math.abs(change) < 0.05 ? "flat" : change < 0 ? "down" : "up";
  const belowTarget =
    route.target_price != null && s?.best_price != null && s.best_price <= route.target_price;

  return (
    <div className="group/card relative">
    <Link
      to={`/rotas/${route.id}`}
      className="card group flex flex-col gap-3 p-5 transition hover:-translate-y-0.5 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-lg font-semibold tracking-tight">
            <span title={originsLabel(route)}>{originsLabel(route)}</span>
            <span aria-hidden className="text-slate-400">
              {route.trip_type === "round_trip" ? "⇄" : "→"}
            </span>
            <span>{route.destination}</span>
          </div>
          <p className="truncate text-sm text-slate-500 dark:text-slate-400">{routeTitle(route)}</p>
        </div>
        {!route.active && (
          <span className="chip mr-9 bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">pausada</span>
        )}
      </div>

      <div className="flex items-end justify-between gap-3">
        <div>
          <div className="text-xs text-slate-500 dark:text-slate-400">Melhor preço atual</div>
          <div className="text-2xl font-bold tabular-nums">{brl(s?.best_price)}</div>
        </div>
        <ChangeIndicator changePct={change} compact />
      </div>

      <Sparkline points={s?.sparkline ?? []} trend={trend} />

      <div className="flex flex-wrap gap-1.5">
        {s?.good_moment && (
          <span className="chip bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300">
            ✓ Bom momento
          </span>
        )}
        {belowTarget && (
          <span className="chip bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200">
            🎯 Abaixo do alvo
          </span>
        )}
      </div>

      <dl className="mt-auto grid grid-cols-2 gap-x-3 gap-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
        <dt className="sr-only">Datas</dt>
        <dd className="col-span-2 truncate">📅 {datesLabel(route)}</dd>
        <dt className="sr-only">Passageiros e classe</dt>
        <dd>
          👤 {route.adults} · {CABIN_LABEL[route.cabin]}
        </dd>
        <dt className="sr-only">Última coleta</dt>
        <dd className="text-right">🕑 {relativeTime(s?.last_collected_at)}</dd>
      </dl>
    </Link>
    {onDelete && (
      <button
        type="button"
        onClick={() => onDelete(route)}
        disabled={deleting}
        aria-label={`Excluir rota ${routeTitle(route)}`}
        title="Excluir rota"
        className="absolute right-3 top-3 grid h-8 w-8 place-items-center rounded-lg text-slate-400 transition hover:bg-red-50 hover:text-red-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-500 disabled:opacity-50 dark:hover:bg-red-950/50 dark:hover:text-red-400"
      >
        <span aria-hidden>{deleting ? "…" : "🗑"}</span>
      </button>
    )}
    </div>
  );
}
