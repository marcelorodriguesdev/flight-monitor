import { Line, LineChart, ResponsiveContainer, YAxis } from "recharts";
import type { SparkPoint } from "../api/types";

export default function Sparkline({ points, trend }: { points: SparkPoint[]; trend: "up" | "down" | "flat" }) {
  if (points.length < 2) {
    return <div className="h-12 text-xs text-slate-400">Sem histórico suficiente</div>;
  }
  const color = trend === "down" ? "#16a34a" : trend === "up" ? "#dc2626" : "#64748b";
  return (
    <div className="h-12" aria-hidden>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 4, bottom: 4, left: 0, right: 0 }}>
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Line type="monotone" dataKey="price" stroke={color} strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
