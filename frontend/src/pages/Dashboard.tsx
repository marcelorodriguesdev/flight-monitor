import { Link } from "react-router-dom";
import { api } from "../api/client";
import ProviderPanel from "../components/ProviderPanel";
import RouteCard from "../components/RouteCard";
import { Empty, ErrorState, Skeleton } from "../components/States";
import { useFetch } from "../lib/useFetch";

export default function Dashboard() {
  const routes = useFetch(api.listRoutes);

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
            <RouteCard key={r.id} route={r} />
          ))}
        </div>
      )}

      <ProviderPanel />
    </div>
  );
}
