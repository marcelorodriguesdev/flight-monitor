import type { HistoryPoint } from "../api/types";

export const BUCKETS = [
  "bg-emerald-500 text-white",
  "bg-emerald-300 text-emerald-950",
  "bg-yellow-200 text-yellow-950",
  "bg-orange-300 text-orange-950",
  "bg-red-400 text-white",
];

export type Row = { t: number } & Record<string, number>;

export function pivotHistory(points: HistoryPoint[]): { rows: Row[]; sources: string[] } {
  const sources = [...new Set(points.map((p) => p.source))].sort();
  const byTime = new Map<number, Row>();
  for (const p of points) {
    const t = new Date(p.collected_at).getTime();
    const row = byTime.get(t) ?? ({ t } as Row);
    row[p.source] = Math.min(row[p.source] ?? Infinity, p.price);
    byTime.set(t, row);
  }
  return { rows: [...byTime.values()].sort((a, b) => a.t - b.t), sources };
}

export function bucketOf(price: number, min: number, max: number): number {
  if (max <= min) return 0;
  const ratio = (price - min) / (max - min);
  return Math.min(BUCKETS.length - 1, Math.floor(ratio * BUCKETS.length));
}

