import type { RouteInput } from "../api/types";

export const today = () => new Date().toISOString().slice(0, 10);
export const addDays = (iso: string, n: number) => {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
};

export const EMPTY_ROUTE: RouteInput = {
  name: null,
  origin: "",
  extra_origins: [],
  destination: "",
  trip_type: "round_trip",
  date_mode: "fixed",
  departure_date: null,
  return_date: null,
  flex_days: 3,
  month: null,
  trip_length_days: 7,
  adults: 1,
  cabin: "ECONOMY",
  max_stops: null,
  target_price: null,
  alert_drop_percent: 10,
  alert_channels: [],
  frequency_per_day: 2,
  active: true,
};

/** Validação do passo 1 (trajeto e datas). Retorna mensagens de erro. */
export function validateStep1(v: RouteInput): string[] {
  const errs: string[] = [];
  if (!/^[A-Z]{3}$/.test(v.origin)) errs.push("Escolha a origem na lista (código IATA).");
  if (!/^[A-Z]{3}$/.test(v.destination)) errs.push("Escolha o destino na lista (código IATA).");
  if (v.origin && [v.origin, ...v.extra_origins].includes(v.destination)) errs.push("Origem e destino devem ser diferentes.");
  if (v.date_mode === "month") {
    if (!v.month) errs.push("Escolha o mês.");
  } else {
    if (!v.departure_date) errs.push("Informe a data de ida.");
    else if (v.departure_date < today()) errs.push("A data de ida já passou.");
    if (v.trip_type === "round_trip") {
      if (!v.return_date) errs.push("Informe a data de volta.");
      else if (v.departure_date && v.return_date < v.departure_date)
        errs.push("A volta deve ser depois da ida.");
    }
  }
  return errs;
}

