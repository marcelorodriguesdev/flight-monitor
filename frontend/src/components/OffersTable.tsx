import { useMemo, useState } from "react";
import type { Offer } from "../api/types";
import { brl, dayShort, duration, flightTime, sourceLabel, stopsLabel } from "../lib/format";
import { Empty } from "./States";
import {
  DEFAULT_FILTERS,
  WINDOWS,
  filterOffers,
  pickBadges,
  sortOffers,
  type Filters,
  type SortKey,
  type TimeWindow,
} from "../lib/offers";

const PAGE = 25;

export default function OffersTable({ offers }: { offers: Offer[] }) {
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [sortKey, setSortKey] = useState<SortKey>("price");
  const [asc, setAsc] = useState(true);
  const [limit, setLimit] = useState(PAGE);

  const airlines = useMemo(() => [...new Set(offers.map((o) => o.airline))].sort(), [offers]);
  const dates = useMemo(() => [...new Set(offers.map((o) => o.departure_date))].sort(), [offers]);
  const badges = useMemo(() => pickBadges(offers), [offers]);
  const visible = useMemo(
    () => sortOffers(filterOffers(offers, filters), sortKey, asc),
    [offers, filters, sortKey, asc],
  );

  const update = (patch: Partial<Filters>) => {
    setFilters((f) => ({ ...f, ...patch }));
    setLimit(PAGE);
  };

  const sortBy = (key: SortKey) => {
    if (key === sortKey) setAsc(!asc);
    else {
      setSortKey(key);
      setAsc(true);
    }
  };

  const th = (k: SortKey, children: string) => (
    <th
      scope="col"
      key={k}
      className="px-3 py-2 font-medium"
      aria-sort={sortKey === k ? (asc ? "ascending" : "descending") : "none"}
    >
      <button type="button" onClick={() => sortBy(k)} className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white">
        {children}
        <span aria-hidden className="text-[10px]">
          {sortKey === k ? (asc ? "▲" : "▼") : "↕"}
        </span>
      </button>
    </th>
  );

  const filtersActive = JSON.stringify(filters) !== JSON.stringify(DEFAULT_FILTERS);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        <label>
          <span className="label">Companhia</span>
          <select className="input" value={filters.airline} onChange={(e) => update({ airline: e.target.value })}>
            <option value="">Todas</option>
            {airlines.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        </label>
        <label>
          <span className="label">Escalas</span>
          <select
            className="input"
            value={filters.maxStops ?? ""}
            onChange={(e) => update({ maxStops: e.target.value === "" ? null : Number(e.target.value) })}
          >
            <option value="">Qualquer</option>
            <option value="0">Só diretos</option>
            <option value="1">Até 1</option>
            <option value="2">Até 2</option>
          </select>
        </label>
        <label>
          <span className="label">Horário de partida</span>
          <select
            className="input"
            value={filters.timeWindow}
            onChange={(e) => update({ timeWindow: e.target.value as TimeWindow })}
          >
            <option value="all">Qualquer</option>
            {Object.entries(WINDOWS).map(([k, [, , label]]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="label">Preço máximo (R$)</span>
          <input
            className="input"
            type="number"
            min={0}
            inputMode="numeric"
            placeholder="sem limite"
            value={filters.maxPrice ?? ""}
            onChange={(e) => update({ maxPrice: e.target.value ? Number(e.target.value) : null })}
          />
        </label>
        {dates.length > 1 && (
          <label>
            <span className="label">Data de ida</span>
            <select className="input" value={filters.date} onChange={(e) => update({ date: e.target.value })}>
              <option value="">Todas</option>
              {dates.map((d) => (
                <option key={d} value={d}>
                  {dayShort(d)}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="flex items-end">
          <button
            type="button"
            className="btn-secondary w-full"
            disabled={!filtersActive}
            onClick={() => update(DEFAULT_FILTERS)}
          >
            Limpar filtros
          </button>
        </div>
      </div>

      <p className="text-xs text-slate-500 dark:text-slate-400" aria-live="polite">
        {visible.length} de {offers.length} ofertas
      </p>

      {visible.length === 0 ? (
        <Empty icon="🔎" title="Nenhuma oferta com esses filtros" description="Tente afrouxar os filtros acima." />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <tr>
                {th("price", "Preço")}
                {th("airline", "Companhia")}
                {th("departure", "Partida")}
                {th("duration", "Duração")}
                {th("stops", "Escalas")}
                <th scope="col" className="px-3 py-2 font-medium">
                  Detalhes
                </th>
                <th scope="col" className="px-3 py-2">
                  <span className="sr-only">Ação</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.slice(0, limit).map((o) => (
                <tr
                  key={o.id}
                  data-testid="offer-row"
                  className="border-b border-slate-100 last:border-0 hover:bg-slate-50 dark:border-slate-800/60 dark:hover:bg-slate-800/40"
                >
                  <td className="px-3 py-3 align-top">
                    <div className="font-semibold tabular-nums">{brl(o.price_total_brl)}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {brl(o.price_per_pax_brl)}/pessoa
                      {o.original_currency !== "BRL" && (
                        <span title={`Câmbio ${o.fx_rate.toFixed(4)}`}>
                          {" "}
                          · {o.original_currency} {o.original_price.toFixed(2)}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {badges.cheapest === o.id && (
                        <span className="chip bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300">
                          💰 Melhor preço
                        </span>
                      )}
                      {badges.fastest === o.id && (
                        <span className="chip bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300">
                          ⚡ Mais rápido
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-3 py-3 align-top">
                    <div className="font-medium">{o.airline}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">{o.flight_number ?? "—"}</div>
                  </td>
                  <td className="px-3 py-3 align-top tabular-nums">
                    <div>
                      {flightTime(o.departure_at)} → {flightTime(o.arrival_at)}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {o.origin && <span className="font-medium">{o.origin} · </span>}
                      {dayShort(o.departure_date)}
                      {o.return_date && ` · volta ${dayShort(o.return_date)}`}
                    </div>
                  </td>
                  <td className="px-3 py-3 align-top tabular-nums">{duration(o.duration_minutes)}</td>
                  <td className="px-3 py-3 align-top">
                    <div>{stopsLabel(o.stops)}</div>
                    {o.connections.length > 0 && (
                      <div className="text-xs text-slate-500 dark:text-slate-400">via {o.connections.join(", ")}</div>
                    )}
                  </td>
                  <td className="max-w-[220px] px-3 py-3 align-top text-xs text-slate-600 dark:text-slate-300">
                    <div>
                      {o.baggage_included == null ? "Bagagem: ?" : o.baggage_included ? "🧳 Bagagem inclusa" : "Sem bagagem despachada"}
                    </div>
                    {o.fare_conditions && <div className="text-slate-500 dark:text-slate-400">{o.fare_conditions}</div>}
                    <div className="mt-0.5 text-slate-400">Fonte: {sourceLabel(o.source)}</div>
                  </td>
                  <td className="px-3 py-3 text-right align-top">
                    {o.deeplink ? (
                      <a
                        href={o.deeplink}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-primary whitespace-nowrap px-3 py-1.5 text-xs"
                      >
                        Ir para a oferta ↗
                      </a>
                    ) : (
                      <span className="text-xs text-slate-400">sem link</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {visible.length > limit && (
        <div className="text-center">
          <button type="button" className="btn-secondary" onClick={() => setLimit((l) => l + PAGE)}>
            Mostrar mais ({visible.length - limit} restantes)
          </button>
        </div>
      )}
    </div>
  );
}
