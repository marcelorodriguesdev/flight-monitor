import { useMemo } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HistoryPoint } from "../api/types";
import { pivotHistory } from "../lib/chart";
import { brl, brlShort, sourceLabel } from "../lib/format";

const COLORS = ["#2563eb", "#f97316", "#10b981", "#a855f7", "#e11d48", "#0891b2", "#ca8a04"];

const tickDate = (t: number) =>
  new Date(t).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });

export default function PriceHistoryChart({
  points,
  target,
}: {
  points: HistoryPoint[];
  target?: number | null;
}) {
  const { rows, sources } = useMemo(() => pivotHistory(points), [points]);
  return (
    <div className="h-72 w-full" role="img" aria-label="Gráfico da evolução do preço por fonte">
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-slate-200 dark:text-slate-800" />
          <XAxis
            dataKey="t"
            type="number"
            scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={tickDate}
            tick={{ fontSize: 12, fill: "#64748b" }}
            minTickGap={24}
          />
          <YAxis
            tickFormatter={(v: number) => brlShort(v)}
            tick={{ fontSize: 12, fill: "#64748b" }}
            width={84}
            domain={["auto", "auto"]}
          />
          <Tooltip
            labelFormatter={(t: number) => new Date(t).toLocaleString("pt-BR")}
            formatter={(v: number, name: string) => [brl(v), sourceLabel(name)]}
            contentStyle={{ borderRadius: 12, fontSize: 12 }}
          />
          <Legend formatter={(v: string) => sourceLabel(v)} wrapperStyle={{ fontSize: 12 }} />
          {target != null && (
            <ReferenceLine
              y={target}
              stroke="#16a34a"
              strokeDasharray="6 4"
              label={{ value: `Alvo ${brlShort(target)}`, fill: "#16a34a", fontSize: 11, position: "insideTopRight" }}
            />
          )}
          {sources.map((s, i) => (
            <Line
              key={s}
              type="monotone"
              dataKey={s}
              stroke={COLORS[i % COLORS.length]}
              strokeWidth={2}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
