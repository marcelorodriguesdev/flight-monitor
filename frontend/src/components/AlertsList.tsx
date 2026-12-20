import type { Alert } from "../api/types";
import { brl, dateTime } from "../lib/format";

export default function AlertsList({ alerts, channels }: { alerts: Alert[]; channels: string[] }) {
  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500 dark:text-slate-400">
        Canais desta rota:{" "}
        {channels.length ? channels.map((c) => (c === "email" ? "e-mail" : "Telegram")).join(", ") : "apenas o painel"}
      </p>
      {!alerts.length ? (
        <p className="text-sm text-slate-500">Nenhum alerta ainda. Avisaremos quando o preço cair.</p>
      ) : (
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {alerts.map((a) => (
            <li key={a.id} className="flex flex-wrap items-start justify-between gap-2 py-2 text-sm">
              <div>
                <span className="mr-2">{a.kind === "target" ? "🎯" : "📉"}</span>
                {a.message}
                <div className="text-xs text-slate-500">
                  {dateTime(a.created_at)} · {brl(a.price_brl)}
                </div>
              </div>
              <div className="flex flex-wrap gap-1">
                {Object.entries(a.delivery).map(([ch, st]) => (
                  <span
                    key={ch}
                    className={`chip ${
                      st === "enviado"
                        ? "bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300"
                        : "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300"
                    }`}
                  >
                    {ch}: {st}
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
