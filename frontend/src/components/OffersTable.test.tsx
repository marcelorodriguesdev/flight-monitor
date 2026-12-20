import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DEFAULT_FILTERS, filterOffers, pickBadges, sortOffers } from "../lib/offers";
import { OFFERS } from "../test/fixtures";
import OffersTable from "./OffersTable";

const airlinesInOrder = () =>
  screen.getAllByTestId("offer-row").map((r) => within(r).getAllByRole("cell")[1]?.textContent ?? "");

describe("lógica de ofertas", () => {
  it("filtra por companhia, escalas, horário e preço", () => {
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, airline: "GOL" })).toHaveLength(2);
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, maxStops: 0 })).toHaveLength(2);
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, timeWindow: "night" }).map((o) => o.airline)).toEqual(["GOL"]);
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, timeWindow: "dawn" })[0]?.price_total_brl).toBe(1500);
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, maxPrice: 1100 })).toHaveLength(2);
    expect(filterOffers(OFFERS, { ...DEFAULT_FILTERS, date: "2027-03-11" })[0]?.airline).toBe("Azul");
  });

  it("ordena por duração com desempate pelo preço", () => {
    const sorted = sortOffers(OFFERS, "duration", true);
    expect(sorted.map((o) => o.price_total_brl)).toEqual([1100, 1200, 900, 1500]);
    expect(sortOffers(OFFERS, "price", false)[0]?.price_total_brl).toBe(1500);
  });

  it("escolhe melhor preço e mais rápido", () => {
    const b = pickBadges(OFFERS);
    expect(b.cheapest).toBe(OFFERS[0]?.id);
    expect(b.fastest).toBe(OFFERS[2]?.id); // 150 min e mais barato que a LATAM
    expect(pickBadges([])).toEqual({});
  });
});

describe("<OffersTable />", () => {
  it("mostra selos e link que abre em nova aba", () => {
    render(<OffersTable offers={OFFERS} />);
    expect(screen.getAllByTestId("offer-row")).toHaveLength(4);
    const best = screen.getByText(/Melhor preço/).closest("tr");
    expect(best).toHaveTextContent("GOL");
    expect(best).toHaveTextContent("R$ 900,00");
    expect(screen.getByText(/Mais rápido/).closest("tr")).toHaveTextContent("Azul");

    const links = screen.getAllByRole("link", { name: /Ir para a oferta/ });
    expect(links).toHaveLength(3); // uma oferta sem link
    expect(links[0]).toHaveAttribute("target", "_blank");
    expect(links[0]).toHaveAttribute("rel", expect.stringContaining("noopener"));
    expect(screen.getByText("sem link")).toBeInTheDocument();
  });

  it("ordena ao clicar no cabeçalho e alterna a direção", async () => {
    const user = userEvent.setup();
    render(<OffersTable offers={OFFERS} />);
    expect(airlinesInOrder()[0]).toContain("GOL"); // padrão: preço crescente

    await user.click(screen.getByRole("button", { name: /Companhia/ }));
    expect(airlinesInOrder().map((t) => t.replace(/[A-Z]{2}\d+$/, ""))).toEqual(["Azul", "GOL", "GOL", "LATAM"]);

    await user.click(screen.getByRole("button", { name: /Companhia/ }));
    expect(airlinesInOrder()[0]).toContain("LATAM");
    expect(screen.getByRole("columnheader", { name: /Companhia/ })).toHaveAttribute("aria-sort", "descending");
  });

  it("filtra, mostra contagem e estado vazio, e limpa filtros", async () => {
    const user = userEvent.setup();
    render(<OffersTable offers={OFFERS} />);
    await user.selectOptions(screen.getByLabelText("Escalas"), "0");
    expect(screen.getByText("2 de 4 ofertas")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Preço máximo (R$)"), "500");
    expect(screen.getByText("Nenhuma oferta com esses filtros")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Limpar filtros" }));
    expect(screen.getAllByTestId("offer-row")).toHaveLength(4);
  });
});
