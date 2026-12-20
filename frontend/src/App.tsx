import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import RouteDetail from "./pages/RouteDetail";
import RouteForm from "./pages/RouteForm";
import NotFound from "./pages/NotFound";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/rotas/nova" element={<RouteForm />} />
        <Route path="/rotas/:id" element={<RouteDetail />} />
        <Route path="/rotas/:id/editar" element={<RouteForm />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Layout>
  );
}
