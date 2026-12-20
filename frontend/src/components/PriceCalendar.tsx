import { useMemo } from "react";
import type { CalendarDay } from "../api/types";
import { BUCKETS, bucketOf } from "../lib/chart";
import { brl, brlShort, parseDay, sourceLabel } from "../lib/format";

const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const WEEKDAYS = ["D", "S", "T", "Q", "Q", "S", "S"];

const key = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export default function PriceCalendar({ days }: { days: CalendarDay[] }) {
  const { months, byDate, min, max } = useMemo(() => {
    const byDate = new Map(days.map((d) => [d.departure_date, d]));
    const prices = days.map((d) => d.price);
    const monthKeys = [...new Set(days.map((d) => d.departure_date.slice(0, 7)))].sort();
    return { months: monthKeys, byDate, min: Math.min(...prices), max: Math.max(...prices) };
  }, [days]);

  if (!days.length) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-6">
        {months.map((m) => {
          const first = parseDay(`${m}-01`);
          const cells: (Date | null)[] = Array.from({ length: first.getDay() }, () => null);
          for (let d = new Date(first); d.getMonth() === first.getMonth(); d.setDate(d.getDate() + 1)) {
            cells.push(new Date(d));
          }
          return (
            <div key={m} className="w-full max-w-xs">
              <div className="mb-2 text-sm font-semibold">
                {capitalize(first.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }))}
              </div>
              <div className="grid grid-cols-7 gap-1 text-center text-[11px]">
                {WEEKDAYS.map((w, i) => (
                  <div key={i} className="text-slate-400" aria-hidden>
                    {w}
                  </div>
                ))}
                {cells.map((d, i) => {
                  if (!d) return <div key={`e${i}`} />;
                  const info = byDate.get(key(d));
                  if (!info)
                    return (
                      <div key={key(d)} className="rounded-md py-1.5 text-slate-300 dark:text-slate-700">
                        {d.getDate()}
                      </div>
                    );
                  const b = bucketOf(info.price, min, max);
                  return (
                    <div
                      key={key(d)}
                      data-testid="calendar-day"
                      data-bucket={b}
                      className={`flex flex-col rounded-md py-1 leading-tight ${BUCKETS[b]} ${info.price === min ? "ring-2 ring-emerald-700 ring-offset-1 dark:ring-offset-slate-900" : ""}`}
                      title={`${d.toLocaleDateString("pt-BR")}: ${brl(info.price)} (${sourceLabel(info.source)})`}
                    >
                      <span className="font-semibold">{d.getDate()}</span>
                      <span className="text-[9px] opacity-90">{brlShort(info.price).replace("R$", "").trim()}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span>Mais barato</span>
        {BUCKETS.map((c) => (
          <span key={c} className={`h-3 w-6 rounded ${c.split(" ")[0]}`} aria-hidden />
        ))}
        <span>Mais caro</span>
        <span className="ml-2">
          ({brl(min)} – {brl(max)})
        </span>
      </div>
    </div>
  );
}
