import { api } from "../api/client";
import { relativeTime } from "../lib/format";
import { useFetch } from "../lib/useFetch";
import { STATUS_META } from "../lib/providerStatus";
import { ErrorState, Skeleton } from "./States";

const KIND: Record<string, string> = { api: "API", scraper: "Scraping", demo: "Demo" };

export default function ProviderPanel() {
  const { data, error, loading, reload } = useFetch(api.providers);

  return (
    <section className="card p-5" aria-labelledby="providers-title">
      <div className="mb-3 flex items-center justify-between">
        <h2 id="providers-title" className="font-semibold">
          Fontes de preço
        </h2>
        <button type="button" onClick={reload} className="text-xs text-brand-700 hover:underline dark:text-brand-300">
          Atualizar
        </button>
      </div>
      {loading && !data ? (
        <Skeleton className="h-24" />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : (
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {data?.map((p) => {
            const status = !p.enabled
              ? { label: "desativada", cls: "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400" }
              : !p.configured
                ? STATUS_META.not_configured
                : p.last_status
                  ? STATUS_META[p.last_status]
                  : { label: "aguardando", cls: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300" };
            return (
              <li
                key={p.name}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 px-3 py-2 dark:border-slate-800"
                title={p.last_error ?? undefined}
              >
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium">{p.label}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {KIND[p.kind]}
                    {p.last_checked_at && ` · ${relativeTime(p.last_checked_at)}`}
                    {p.last_elapsed_ms != null && p.enabled && ` · ${(p.last_elapsed_ms / 1000).toFixed(1)}s`}
                  </div>
                </div>
                <span className={`chip shrink-0 ${status.cls}`}>{status.label}</span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
        “Sem chave”: configure as credenciais no arquivo <code>.env</code>. “Bloqueada”: o site recusou
        acesso automatizado (robots.txt, CAPTCHA etc.) e foi ignorado.
      </p>
    </section>
  );
}
