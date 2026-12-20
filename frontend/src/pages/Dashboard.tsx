import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Route } from "../api/types";
import ProviderPanel from "../components/ProviderPanel";
import RouteCard from "../components/RouteCard";
import { Empty, ErrorState, Skeleton } from "../components/States";
import { routeTitle } from "../lib/format";
import { useFetch } from "../lib/useFetch";

export default function Dashboard() {
  const routes = useFetch(api.listRoutes);
  const [deletingId, setDeletingId] = useState<number>();
  const [deleteError, setDeleteError] = useState<string>();

  const remove = async (route: Route) => {
    if (
      !window.confirm(
        `Excluir a rota "${routeTitle(route)}" e todo o histórico de preços? Esta ação não pode ser desfeita.`,
      )
    )
      return;
    setDeletingId(route.id);
    setDeleteError(undefined);
    try {
      await api.deleteRoute(route.id);
      routes.reload();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : "Falha ao excluir a rota");
    } finally {
      setDeletingId(undefined);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Suas rotas monitoradas</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Melhor preço atual, variação desde a última coleta e tendência recente.
          </p>
        </div>
        <Link to="/rotas/nova" className="btn-primary">
          + Nova rota
        </Link>
      </div>

      {deleteError && (
        <div role="alert" className="rounded-xl bg-red-50 px-4 py-2 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-300">
          {deleteError}
        </div>
      )}

      {routes.loading && !routes.data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" role="status" aria-label="Carregando rotas">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-64" />
          ))}
        </div>
      ) : routes.error ? (
        <ErrorState error={routes.error} onRetry={routes.reload} />
      ) : !routes.data?.length ? (
        <Empty
          title="Nenhuma rota monitorada ainda"
          description="Cadastre origem, destino e datas. Vamos consultar os preços periodicamente e avisar quando caírem."
          action={
            <Link to="/rotas/nova" className="btn-primary">
              Cadastrar primeira rota
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {routes.data.map((r) => (
            <RouteCard key={r.id} route={r} onDelete={remove} deleting={deletingId === r.id} />
          ))}
        </div>
      )}

      <ProviderPanel />
    </div>
  );
}
