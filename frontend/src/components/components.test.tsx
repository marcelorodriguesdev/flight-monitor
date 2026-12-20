import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { bucketOf } from "../lib/chart";
import { brl, duration, pct, stopsLabel } from "../lib/format";
import { EMPTY_ROUTE, addDays, today, validateStep1 } from "../lib/routeForm";
import { makeComparison, makeRoute } from "../test/fixtures";
import ChangeIndicator from "./ChangeIndicator";
import ComparisonPanel from "./ComparisonPanel";
import PriceCalendar from "./PriceCalendar";
import ProviderStatus from "./ProviderStatus";
import RouteCard from "./RouteCard";

describe("formatação pt-BR", () => {
  it("formata moeda, duração e percentuais", () => {
    expect(brl(1234.5).replace(/\s/g, " ")).toBe("R$ 1.234,50");
    expect(brl(null)).toBe("—");
    expect(duration(155)).toBe("2h 35min");
    expect(duration(45)).toBe("45min");
    expect(pct(-12.345)).toBe("-12,3%");
    expect(pct(5)).toBe("+5,0%");
    expect(stopsLabel(0)).toBe("Direto");
  });
});

describe("<ChangeIndicator />", () => {
  it("queda é verde com seta para baixo; alta é vermelha com seta para cima", () => {
    const { rerender } = render(<ChangeIndicator changePct={-8} />);
    let el = screen.getByLabelText(/Caiu/);
    expect(el).toHaveTextContent("▼");
    expect(el.className).toContain("green");
    rerender(<ChangeIndicator changePct={3} />);
    el = screen.getByLabelText(/Subiu/);
    expect(el).toHaveTextContent("▲");
    expect(el.className).toContain("red");
  });

  it("sem coleta anterior", () => {
    render(<ChangeIndicator changePct={null} />);
    expect(screen.getByText("sem coleta anterior")).toBeInTheDocument();
  });
});

describe("<ComparisonPanel />", () => {
  it("explica o indicador de bom momento", () => {
    render(<ComparisonPanel data={makeComparison()} target={1000} />);
    expect(screen.getByTestId("good-moment")).toHaveTextContent("Bom momento para comprar");
    expect(screen.getByTestId("good-moment")).toHaveTextContent("Percentil 15");
    expect(screen.getByTestId("explanation")).toHaveTextContent("Explicação de teste");
    expect(screen.getByText("Menor preço já visto")).toBeInTheDocument();
    expect(screen.getByText("Seu preço-alvo")).toBeInTheDocument();
  });

  it("não recomenda quando caro", () => {
    render(<ComparisonPanel data={makeComparison({ good_moment: false, percentile: 80 })} />);
    expect(screen.getByTestId("good-moment")).toHaveTextContent("Aguarde ou acompanhe");
  });
});

describe("<RouteCard />", () => {
  it("mostra melhor preço, variação e selos", () => {
    render(
      <MemoryRouter>
        <RouteCard route={makeRoute()} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link")).toHaveAttribute("href", "/rotas/1");
    expect(screen.getByText(/950,00/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Caiu/)).toBeInTheDocument();
    expect(screen.getByText(/Bom momento/)).toBeInTheDocument();
    expect(screen.getByText(/Abaixo do alvo/)).toBeInTheDocument();
  });
});

describe("<RouteCard /> exclusão e origens", () => {
  it("mostra várias origens e chama onDelete pelo botão (sem navegar)", async () => {
    const onDelete = vi.fn();
    const route = makeRoute({ extra_origins: ["CGH", "VCP"] });
    render(
      <MemoryRouter>
        <RouteCard route={route} onDelete={onDelete} />
      </MemoryRouter>,
    );
    expect(screen.getByText("GRU/CGH/VCP")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Excluir rota/ }));
    expect(onDelete).toHaveBeenCalledWith(route);
  });

  it("não mostra botão de excluir sem onDelete", () => {
    render(
      <MemoryRouter>
        <RouteCard route={makeRoute()} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("button", { name: /Excluir/ })).toBeNull();
  });
});

describe("<ProviderStatus />", () => {
  it("rotula ok, lenta, bloqueada e sem chave", () => {
    render(
      <ProviderStatus
        status={{
          demo: { status: "ok", elapsed_ms: 10, offers: 5, error: null, attempts: 1 },
          kiwi: { status: "slow", elapsed_ms: 9000, offers: 5, error: null, attempts: 1 },
          scraper: { status: "blocked", elapsed_ms: 100, offers: 0, error: "robots.txt", attempts: 1 },
          amadeus: { status: "not_configured", elapsed_ms: 0, offers: 0, error: null, attempts: 0 },
        }}
      />,
    );
    expect(screen.getByText("Demo: ok")).toBeInTheDocument();
    expect(screen.getByText("Kiwi Tequila: lenta")).toBeInTheDocument();
    expect(screen.getByText("Scraping: bloqueada")).toBeInTheDocument();
    expect(screen.getByText("Amadeus: sem chave")).toBeInTheDocument();
  });
});

describe("<PriceCalendar />", () => {
  it("pinta o heatmap do mais barato ao mais caro", () => {
    expect(bucketOf(100, 100, 200)).toBe(0);
    expect(bucketOf(200, 100, 200)).toBe(4);
    expect(bucketOf(150, 150, 150)).toBe(0);
    render(
      <PriceCalendar
        days={[
          { departure_date: "2027-03-10", price: 500, source: "demo:kiwi" },
          { departure_date: "2027-03-11", price: 1000, source: "demo:kiwi" },
          { departure_date: "2027-04-02", price: 750, source: "demo:kiwi" },
        ]}
      />,
    );
    const cells = screen.getAllByTestId("calendar-day");
    expect(cells.map((c) => c.dataset.bucket)).toEqual(["0", "4", "2"]);
    expect(screen.getByText(/março de 2027/i)).toBeInTheDocument();
    expect(screen.getByText(/abril de 2027/i)).toBeInTheDocument();
  });
});

describe("validação do formulário (passo 1)", () => {
  it("exige IATA, datas e volta depois da ida", () => {
    expect(validateStep1(EMPTY_ROUTE).length).toBeGreaterThan(0);
    const dep = addDays(today(), 10);
    const ok = { ...EMPTY_ROUTE, origin: "GRU", destination: "REC", departure_date: dep, return_date: addDays(dep, 3) };
    expect(validateStep1(ok)).toEqual([]);
    expect(validateStep1({ ...ok, destination: "GRU" })).toContain("Origem e destino devem ser diferentes.");
    expect(validateStep1({ ...ok, extra_origins: ["REC"] })).toContain("Origem e destino devem ser diferentes.");
    expect(validateStep1({ ...ok, return_date: addDays(dep, -1) })).toContain("A volta deve ser depois da ida.");
    expect(validateStep1({ ...ok, trip_type: "one_way", return_date: null })).toEqual([]);
    expect(validateStep1({ ...ok, date_mode: "month", month: null })).toContain("Escolha o mês.");
  });
});
