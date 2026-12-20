import { Link } from "react-router-dom";
import { Empty } from "../components/States";

export default function NotFound() {
  return (
    <Empty
      icon="🧭"
      title="Página não encontrada"
      action={
        <Link to="/" className="btn-primary">
          Voltar ao painel
        </Link>
      }
    />
  );
}
