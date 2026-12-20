import { brl, pct } from "../lib/format";

/** Queda de preço = bom (verde, seta para baixo); alta = vermelho, seta para cima. */
export default function ChangeIndicator({
  changePct,
  changeAbs,
  compact = false,
}: {
  changePct: number | null | undefined;
  changeAbs?: number | null;
  compact?: boolean;
}) {
  if (changePct == null) {
    return <span className="text-xs text-slate-400">sem coleta anterior</span>;
  }
  if (Math.abs(changePct) < 0.05) {
    return <span className="chip bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">= estável</span>;
  }
  const down = changePct < 0;
  const cls = down
    ? "bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300"
    : "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300";
  return (
    <span
      className={`chip ${cls}`}
      aria-label={`${down ? "Caiu" : "Subiu"} ${pct(Math.abs(changePct))} desde a última coleta`}
    >
      <span aria-hidden>{down ? "▼" : "▲"}</span>
      {pct(changePct)}
      {!compact && changeAbs != null && <span className="opacity-75">({brl(changeAbs)})</span>}
    </span>
  );
}
