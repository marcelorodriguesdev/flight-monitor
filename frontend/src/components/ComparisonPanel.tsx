import type { Comparison } from "../api/types";
import { brl, dateTime, pct } from "../lib/format";
import ChangeIndicator from "./ChangeIndicator";

function Diff({ value }: { value: number | null }) {
  if (value == null) return <span className="text-slate-400">—</span>;
  const cls =
    Math.abs(value) < 0.05
      ? "text-slate-500"
      : value < 0
        ? "text-green-700 dark:text-green-400"
        : "text-red-700 dark:text-red-400";
  return <span className={`text-xs font-medium ${cls}`}>{pct(value)}</span>;
}

function Stat({ label, value, diff, hint }: { label: string; value: string; diff?: number | null; hint?: string }) {
  return (
    <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/50">
      <div className="text-xs text-slate-500 dark:text-slate-400">{label}</div>
      <div className="mt-0.5 flex items-baseline gap-2">
        <span className="font-semibold tabular-nums">{value}</span>
        {diff !== undefined && <Diff value={diff} />}
      </div>
      {hint && <div className="text-[11px] text-slate-400">{hint}</div>}
    </div>
  );
}

export default function ComparisonPanel({ data, target }: { data: Comparison; target?: number | null }) {
  const pctile = data.percentile;
  return (
    <section className="card space-y-4 p-5" aria-labelledby="cmp-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="cmp-title" className="text-sm font-medium text-slate-500 dark:text-slate-400">
            Melhor preço na última coleta
          </h2>
          <div className="text-3xl font-bold tabular-nums">{brl(data.current)}</div>
          <div className="mt-1 flex items-center gap-2 text-sm">
            <ChangeIndicator changePct={data.change_pct} changeAbs={data.change_abs} />
            <span className="text-xs text-slate-500">vs. coleta anterior ({brl(data.previous)})</span>
          </div>
        </div>
        <div
          data-testid="good-moment"
          className={`rounded-2xl px-4 py-3 text-sm ${
            data.good_moment
              ? "bg-emerald-50 text-emerald-900 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-200 dark:ring-emerald-900"
              : "bg-slate-50 text-slate-700 ring-1 ring-slate-200 dark:bg-slate-800/50 dark:text-slate-300 dark:ring-slate-700"
          }`}
        >
          <div className="font-semibold">
            {data.good_moment ? "✓ Bom momento para comprar" : "Aguarde ou acompanhe"}
          </div>
          {pctile != null && (
            <div className="text-xs opacity-80">
              Percentil {pctile.toFixed(0)} do histórico (limite: {data.good_moment_threshold.toFixed(0)})
            </div>
          )}
        </div>
      </div>

      {pctile != null && (
        <div aria-hidden className="space-y-1">
          <div className="relative h-2 rounded-full bg-gradient-to-r from-emerald-400 via-yellow-300 to-red-400">
            <div
              className="absolute top-0 h-2 border-l-2 border-dashed border-slate-700 dark:border-slate-200"
              style={{ left: `${data.good_moment_threshold}%` }}
            />
            <div
              className="absolute -top-1 h-4 w-4 -translate-x-1/2 rounded-full border-2 border-white bg-slate-900 shadow dark:border-slate-900 dark:bg-white"
              style={{ left: `${Math.min(100, Math.max(0, pctile))}%` }}
            />
          </div>
          <div className="flex justify-between text-[10px] text-slate-400">
            <span>mais barato já visto</span>
            <span>mais caro</span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Stat label="Média 30 dias" value={brl(data.window_30.avg)} diff={data.window_30.diff_vs_avg_pct} hint={`${data.window_30.samples} coletas`} />
        <Stat label="Mínimo 30 dias" value={brl(data.window_30.min)} diff={data.window_30.diff_vs_min_pct} />
        <Stat label="Média 90 dias" value={brl(data.window_90.avg)} diff={data.window_90.diff_vs_avg_pct} hint={`${data.window_90.samples} coletas`} />
        <Stat label="Mínimo 90 dias" value={brl(data.window_90.min)} diff={data.window_90.diff_vs_min_pct} />
        <Stat
          label="Menor preço já visto"
          value={brl(data.all_time_min)}
          diff={data.diff_vs_all_time_min_pct}
          hint={data.all_time_min_at ? `em ${dateTime(data.all_time_min_at)}` : undefined}
        />
        {target != null && (
          <Stat
            label="Seu preço-alvo"
            value={brl(target)}
            diff={data.current != null ? ((data.current - target) / target) * 100 : null}
          />
        )}
      </div>

      <details className="text-sm text-slate-600 dark:text-slate-300">
        <summary className="cursor-pointer text-xs font-medium text-brand-700 dark:text-brand-300">
          Como calculamos o “bom momento”?
        </summary>
        <p className="mt-2" data-testid="explanation">
          {data.explanation}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Usamos o menor preço de cada coleta (todas as fontes e datas). As porcentagens ao lado de
          cada número mostram quanto o preço atual está acima (vermelho) ou abaixo (verde) daquela
          referência.
        </p>
      </details>
    </section>
  );
}
