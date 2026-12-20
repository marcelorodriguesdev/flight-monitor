import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Search } from "../api/types";
import AlertsList from "../components/AlertsList";
import ComparisonPanel from "../components/ComparisonPanel";
import OffersTable from "../components/OffersTable";
import PriceCalendar from "../components/PriceCalendar";
import PriceHistoryChart from "../components/PriceHistoryChart";
import ProviderStatus from "../components/ProviderStatus";
import { Empty, ErrorState, Loading, Skeleton } from "../components/States";
import { CABIN_LABEL, brl, datesLabel, originsLabel, relativeTime, routeTitle } from "../lib/format";
import { useFetch } from "../lib/useFetch";

const FREQ: Record<number, string> = { 1: "1x ao dia", 2: "2x ao dia", 4: "4x ao dia" };

function Section({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="card p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export default function RouteDetail() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const [version, setVersion] = useState(0);
  const [days, setDays] = useState(90);
  const [running, setRunning] = useState(false);
  const [runMsg, setRunMsg] = useState<{ ok: boolean; text: string }>();

  const route = useFetch(() => api.getRoute(id), [id, version]);
  const lastSearch = useFetch(() => api.searches(id, 1), [id, version]);
  const comparison = useFetch(() => api.comparison(id), [id, version]);
  const history = useFetch(() => api.history(id, days), [id, version, days]);
  const calendar = useFetch(() => api.calendar(id), [id, version]);
  const offers = useFetch(() => api.offers(id), [id, version]);
  const alerts = useFetch(() => api.routeAlerts(id), [id, version]);

  const searchNow = async () => {
    setRunning(true);
    setRunMsg(undefined);
    try {
      const s: Search = await api.searchNow(id);
      setRunMsg({
        ok: s.status !== "failed",
        text:
          s.status === "failed"
            ? "Nenhuma fonte retornou ofertas. Veja o status das fontes abaixo."
            : `${s.offers_count} ofertas coletadas · melhor preço ${brl(s.best_price)}`,
      });
      setVersion((v) => v + 1);
    } catch (e) {
      setRunMsg({ ok: false, text: e instanceof Error ? e.message : "Falha na busca" });
    } finally {
      setRunning(false);
    }
  };

  const remove = async () => {
    if (!window.confirm("Excluir esta rota e todo o histórico? Esta ação não pode ser desfeita.")) return;
    try {
      await api.deleteRoute(id);
      navigate("/");
    } catch (e) {
      setRunMsg({ ok: false, text: e instanceof Error ? e.message : "Falha ao excluir" });
    }
  };

  if (route.loading && !route.data) return <Loading rows={4} />;
  if (route.error)
    return route.error.message.includes("não encontrada") ? (
      <Empty icon="🧭" title="Rota não encontrada" action={<Link to="/" className="btn-primary">Voltar ao painel</Link>} />
    ) : (
      <ErrorState error={route.error} onRetry={route.reload} />
    );
  const r = route.data;
  if (!r) return <Loading rows={4} />;
  const search = lastSearch.data?.[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/" className="text-xs text-brand-700 hover:underline dark:text-brand-300">
            ← Painel
          </Link>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">
            {originsLabel(r)} {r.trip_type === "round_trip" ? "⇄" : "→"} {r.destination}
            <span className="ml-2 text-base font-normal text-slate-500">{r.name && routeTitle(r)}</span>
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {datesLabel(r)} · {r.adults} {r.adults > 1 ? "passageiros" : "passageiro"} · {CABIN_LABEL[r.cabin]} ·{" "}
            {r.max_stops == null ? "qualquer nº de escalas" : r.max_stops === 0 ? "só voos diretos" : `até ${r.max_stops} escala(s)`} ·
            coleta {FREQ[r.frequency_per_day]}
            {!r.active && " · pausada"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-primary" onClick={searchNow} disabled={running}>
            {running ? (
              <>
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden />
                Buscando…
              </>
            ) : (
              "↻ Buscar agora"
            )}
          </button>
          <Link to={`/rotas/${id}/editar`} className="btn-secondary">
            Editar
          </Link>
          <a href={api.exportUrl(id)} className="btn-secondary" download>
            Exportar CSV
          </a>
          <button type="button" className="btn-danger" onClick={remove}>
            Excluir
          </button>
        </div>
      </div>

      {runMsg && (
        <div
          role="status"
          className={`rounded-xl px-4 py-2 text-sm ${
            runMsg.ok
              ? "bg-green-50 text-green-800 dark:bg-green-950/40 dark:text-green-300"
              : "bg-red-50 text-red-800 dark:bg-red-950/40 dark:text-red-300"
          }`}
        >
          {runMsg.text}
        </div>
      )}

      {search && (
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
          <span>Última coleta {relativeTime(search.finished_at ?? search.started_at)}</span>
          <ProviderStatus status={search.provider_status} />
        </div>
      )}

      {comparison.loading && !comparison.data ? (
        <Skeleton className="h-56" />
      ) : comparison.error ? (
        <ErrorState error={comparison.error} onRetry={comparison.reload} />
      ) : comparison.data && comparison.data.current == null ? (
        <Empty
          icon="⏳"
          title="Ainda não há coletas para esta rota"
          description="Clique em “Buscar agora” para a primeira consulta ou aguarde o agendamento."
        />
      ) : (
        comparison.data && <ComparisonPanel data={comparison.data} target={r.target_price} />
      )}

      <Section
        title="Evolução do preço por fonte"
        aside={
          <div className="flex gap-1" role="group" aria-label="Período">
            {[30, 90, 365].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDays(d)}
                aria-pressed={days === d}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                  days === d ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {d === 365 ? "1 ano" : `${d} dias`}
              </button>
            ))}
          </div>
        }
      >
        {history.loading && !history.data ? (
          <Skeleton className="h-72" />
        ) : history.error ? (
          <ErrorState error={history.error} onRetry={history.reload} />
        ) : !history.data?.length ? (
          <p className="text-sm text-slate-500">Sem histórico no período.</p>
        ) : (
          <PriceHistoryChart points={history.data} target={r.target_price} />
        )}
      </Section>

      {calendar.data && calendar.data.length > 1 && (
        <Section title="Calendário de preços por data de partida">
          <PriceCalendar days={calendar.data} />
        </Section>
      )}

      <Section title="Ofertas da última coleta">
        {offers.loading && !offers.data ? (
          <Loading rows={5} />
        ) : offers.error ? (
          <ErrorState error={offers.error} onRetry={offers.reload} />
        ) : !offers.data?.length ? (
          <Empty icon="🔎" title="Nenhuma oferta encontrada" description="Tente buscar agora ou ajuste os filtros da rota." />
        ) : (
          <OffersTable offers={offers.data} />
        )}
      </Section>

      <Section title="Alertas disparados">
        {alerts.error ? (
          <ErrorState error={alerts.error} onRetry={alerts.reload} />
        ) : (
          <AlertsList alerts={alerts.data ?? []} channels={r.alert_channels} />
        )}
      </Section>
    </div>
  );
}
