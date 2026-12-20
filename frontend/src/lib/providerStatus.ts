import type { ProviderRunStatus } from "../api/types";

export const STATUS_META: Record<ProviderRunStatus, { label: string; cls: string; dot: string }> = {
  ok: { label: "ok", cls: "bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300", dot: "bg-green-500" },
  slow: { label: "lenta", cls: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300", dot: "bg-amber-500" },
  blocked: { label: "bloqueada", cls: "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300", dot: "bg-red-500" },
  error: { label: "erro", cls: "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300", dot: "bg-red-500" },
  not_configured: {
    label: "sem chave",
    cls: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
    dot: "bg-slate-400",
  },
};

