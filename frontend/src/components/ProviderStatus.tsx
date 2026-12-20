import type { ProviderRun } from "../api/types";
import { STATUS_META } from "../lib/providerStatus";

const NAMES: Record<string, string> = {
  demo: "Demo",
  amadeus: "Amadeus",
  serpapi: "Google Flights (SerpAPI)",
  kiwi: "Kiwi Tequila",
  duffel: "Duffel",
  scraper: "Scraping",
};

export function ProviderChip({ name, run }: { name: string; run: ProviderRun }) {
  const meta = STATUS_META[run.status] ?? STATUS_META.error;
  const title = [
    `${run.offers} ofertas em ${(run.elapsed_ms / 1000).toFixed(1)}s`,
    run.error ? `Detalhe: ${run.error}` : null,
  ]
    .filter(Boolean)
    .join("\n");
  return (
    <span className={`chip ${meta.cls}`} title={title}>
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
      {NAMES[name] ?? name}: {meta.label}
    </span>
  );
}

export default function ProviderStatus({ status }: { status: Record<string, ProviderRun> }) {
  const entries = Object.entries(status).filter(([k]) => k !== "_");
  if (!entries.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5" aria-label="Status das fontes na última coleta">
      <span className="text-xs text-slate-500 dark:text-slate-400">Fontes:</span>
      {entries.map(([name, run]) => (
        <ProviderChip key={name} name={name} run={run} />
      ))}
    </div>
  );
}
