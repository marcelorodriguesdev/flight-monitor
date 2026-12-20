import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Channel, RouteInput } from "../api/types";
import AirportInput from "../components/AirportInput";
import { ErrorState, Loading } from "../components/States";
import { EMPTY_ROUTE, addDays, today, validateStep1 } from "../lib/routeForm";

function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

function Segmented<T extends string | number>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: [T, string][];
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
      {options.map(([v, l]) => (
        <button
          key={String(v)}
          type="button"
          role="radio"
          aria-checked={value === v}
          onClick={() => onChange(v)}
          className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
            value === v ? "bg-white shadow-sm dark:bg-slate-950" : "text-slate-600 dark:text-slate-400"
          }`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}

export default function RouteForm() {
  const params = useParams();
  const editId = params.id ? Number(params.id) : null;
  const navigate = useNavigate();
  const [v, setV] = useState<RouteInput>(EMPTY_ROUTE);
  const [step, setStep] = useState<1 | 2>(1);
  const [errors, setErrors] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<Error>();
  const [loading, setLoading] = useState(editId != null);

  useEffect(() => {
    if (editId == null) return;
    api
      .getRoute(editId)
      .then((r) => {
        const { id: _id, created_at: _c, updated_at: _u, last_run_at: _l, summary: _s, ...input } = r;
        setV(input);
      })
      .catch((e: Error) => setLoadError(e))
      .finally(() => setLoading(false));
  }, [editId]);

  const set = <K extends keyof RouteInput>(k: K, val: RouteInput[K]) => setV((p) => ({ ...p, [k]: val }));

  const addOrigin = (iata: string) =>
    setV((p) =>
      iata === p.origin || p.extra_origins.includes(iata) || p.extra_origins.length >= 5
        ? p
        : { ...p, extra_origins: [...p.extra_origins, iata] },
    );
  const removeOrigin = (iata: string) =>
    setV((p) => ({ ...p, extra_origins: p.extra_origins.filter((o) => o !== iata) }));

  const next = () => {
    const errs = validateStep1(v);
    setErrors(errs);
    if (!errs.length) setStep(2);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (step === 1) return next();
    const errs = validateStep1(v);
    if (errs.length) {
      setErrors(errs);
      setStep(1);
      return;
    }
    setSaving(true);
    setErrors([]);
    try {
      const payload: RouteInput = {
        ...v,
        name: v.name?.trim() || null,
        return_date: v.trip_type === "round_trip" && v.date_mode !== "month" ? v.return_date : null,
        trip_length_days:
          v.trip_type === "round_trip" && v.date_mode === "month" ? v.trip_length_days ?? 7 : null,
      };
      const saved = editId != null ? await api.updateRoute(editId, payload) : await api.createRoute(payload);
      if (editId == null) {
        // Primeira coleta já na criação; se falhar, a tela da rota mostra o estado vazio.
        await api.searchNow(saved.id).catch(() => undefined);
      }
      navigate(`/rotas/${saved.id}`);
    } catch (err) {
      setErrors([err instanceof Error ? err.message : "Falha ao salvar"]);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Loading />;
  if (loadError) return <ErrorState error={loadError} />;

  const toggleChannel = (c: Channel) =>
    set("alert_channels", v.alert_channels.includes(c) ? v.alert_channels.filter((x) => x !== c) : [...v.alert_channels, c]);

  return (
    <form onSubmit={submit} className="mx-auto max-w-2xl space-y-6" noValidate>
      <div>
        <Link to={editId ? `/rotas/${editId}` : "/"} className="text-xs text-brand-700 hover:underline dark:text-brand-300">
          ← Voltar
        </Link>
        <h1 className="mt-1 text-2xl font-bold tracking-tight">{editId ? "Editar rota" : "Nova rota"}</h1>
        <ol className="mt-3 flex gap-2 text-xs font-medium" aria-label="Etapas">
          {["Trajeto e datas", "Preferências e alertas"].map((label, i) => (
            <li
              key={label}
              aria-current={step === i + 1 ? "step" : undefined}
              className={`flex-1 rounded-full px-3 py-1.5 text-center ${
                step === i + 1
                  ? "bg-brand-600 text-white"
                  : step > i + 1
                    ? "bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200"
                    : "bg-slate-100 text-slate-500 dark:bg-slate-800"
              }`}
            >
              {i + 1}. {label}
            </li>
          ))}
        </ol>
      </div>

      {errors.length > 0 && (
        <div role="alert" className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-300">
          <ul className="list-inside list-disc">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      {step === 1 ? (
        <div className="card space-y-5 p-5">
          <Segmented
            label="Tipo de viagem"
            value={v.trip_type}
            onChange={(t) => set("trip_type", t)}
            options={[
              ["round_trip", "Ida e volta"],
              ["one_way", "Só ida"],
            ]}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <AirportInput label="Origem" value={v.origin} onChange={(x) => set("origin", x)} placeholder="Ex.: São Paulo" />
            <AirportInput label="Destino" value={v.destination} onChange={(x) => set("destination", x)} placeholder="Ex.: Lisboa" />
          </div>
          <div>
            <AirportInput
              label="Outras origens (opcional)"
              value=""
              onChange={() => undefined}
              onSelect={addOrigin}
              placeholder="Ex.: Campinas — compara saídas de vários aeroportos"
            />
            {v.extra_origins.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-2" aria-label="Origens adicionais">
                {v.extra_origins.map((o) => (
                  <li key={o} className="chip bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200">
                    {o}
                    <button
                      type="button"
                      onClick={() => removeOrigin(o)}
                      aria-label={`Remover origem ${o}`}
                      className="ml-1 rounded-full px-1 hover:bg-brand-200 dark:hover:bg-brand-800"
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {v.extra_origins.length > 0 && (
              <p className="mt-1 text-xs text-slate-500">
                Cada origem gera consultas separadas (mais chamadas às APIs).
              </p>
            )}
          </div>

          <div className="space-y-3">
            <span className="label">Datas</span>
            <Segmented
              label="Flexibilidade de datas"
              value={v.date_mode}
              onChange={(m) => set("date_mode", m)}
              options={[
                ["fixed", "Datas fixas"],
                ["flex", "Flexível (± dias)"],
                ["month", "Qualquer dia do mês"],
              ]}
            />
            {v.date_mode === "month" ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Mês">
                  <input
                    type="month"
                    className="input"
                    min={today().slice(0, 7)}
                    value={v.month ?? ""}
                    onChange={(e) => set("month", e.target.value || null)}
                  />
                </Field>
                {v.trip_type === "round_trip" && (
                  <Field label="Duração da viagem (noites)">
                    <input
                      type="number"
                      className="input"
                      min={1}
                      max={60}
                      value={v.trip_length_days ?? 7}
                      onChange={(e) => set("trip_length_days", Number(e.target.value) || 7)}
                    />
                  </Field>
                )}
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-3">
                <Field label="Ida">
                  <input
                    type="date"
                    className="input"
                    min={today()}
                    value={v.departure_date ?? ""}
                    onChange={(e) => {
                      const d = e.target.value || null;
                      setV((p) => ({
                        ...p,
                        departure_date: d,
                        return_date: d && (!p.return_date || p.return_date < d) && p.trip_type === "round_trip" ? addDays(d, 7) : p.return_date,
                      }));
                    }}
                  />
                </Field>
                {v.trip_type === "round_trip" && (
                  <Field label="Volta">
                    <input
                      type="date"
                      className="input"
                      min={v.departure_date ?? today()}
                      value={v.return_date ?? ""}
                      onChange={(e) => set("return_date", e.target.value || null)}
                    />
                  </Field>
                )}
                {v.date_mode === "flex" && (
                  <Field label="Flexibilidade">
                    <select className="input" value={v.flex_days} onChange={(e) => set("flex_days", Number(e.target.value))}>
                      {[1, 2, 3, 5, 7].map((n) => (
                        <option key={n} value={n}>
                          ± {n} {n > 1 ? "dias" : "dia"}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="card space-y-5 p-5">
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Passageiros (adultos)">
              <input
                type="number"
                className="input"
                min={1}
                max={9}
                value={v.adults}
                onChange={(e) => set("adults", Math.min(9, Math.max(1, Number(e.target.value) || 1)))}
              />
            </Field>
            <Field label="Classe">
              <select className="input" value={v.cabin} onChange={(e) => set("cabin", e.target.value as RouteInput["cabin"])}>
                <option value="ECONOMY">Econômica</option>
                <option value="PREMIUM_ECONOMY">Premium Economy</option>
                <option value="BUSINESS">Executiva</option>
                <option value="FIRST">Primeira</option>
              </select>
            </Field>
            <Field label="Máximo de escalas">
              <select
                className="input"
                value={v.max_stops ?? ""}
                onChange={(e) => set("max_stops", e.target.value === "" ? null : Number(e.target.value))}
              >
                <option value="">Qualquer</option>
                <option value="0">Só diretos</option>
                <option value="1">Até 1</option>
                <option value="2">Até 2</option>
              </select>
            </Field>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Preço-alvo total (R$)" hint="Avisamos quando o melhor preço ficar abaixo deste valor.">
              <input
                type="number"
                className="input"
                min={1}
                placeholder="Opcional"
                value={v.target_price ?? ""}
                onChange={(e) => set("target_price", e.target.value ? Number(e.target.value) : null)}
              />
            </Field>
            <Field label="Avisar se cair (%)" hint="Em relação à coleta anterior.">
              <input
                type="number"
                className="input"
                min={1}
                max={90}
                value={v.alert_drop_percent ?? ""}
                onChange={(e) => set("alert_drop_percent", e.target.value ? Number(e.target.value) : null)}
              />
            </Field>
          </div>

          <fieldset>
            <legend className="label">Canais de alerta</legend>
            <div className="flex flex-wrap gap-4">
              {(["email", "telegram"] as Channel[]).map((c) => (
                <label key={c} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded border-slate-300 text-brand-600"
                    checked={v.alert_channels.includes(c)}
                    onChange={() => toggleChannel(c)}
                  />
                  {c === "email" ? "E-mail" : "Telegram"}
                </label>
              ))}
            </div>
            <p className="mt-1 text-xs text-slate-500">Os alertas sempre aparecem também no painel.</p>
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <span className="label">Frequência de coleta</span>
              <Segmented
                label="Frequência de coleta"
                value={v.frequency_per_day}
                onChange={(f) => set("frequency_per_day", f)}
                options={[
                  [1, "1x/dia"],
                  [2, "2x/dia"],
                  [4, "4x/dia"],
                ]}
              />
            </div>
            <Field label="Apelido (opcional)">
              <input
                className="input"
                maxLength={120}
                placeholder="Ex.: Férias de julho"
                value={v.name ?? ""}
                onChange={(e) => set("name", e.target.value)}
              />
            </Field>
          </div>
          {editId != null && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4" checked={v.active} onChange={(e) => set("active", e.target.checked)} />
              Monitoramento ativo
            </label>
          )}
        </div>
      )}

      <div className="flex justify-between gap-2">
        {step === 2 ? (
          <button type="button" className="btn-secondary" onClick={() => setStep(1)}>
            ← Voltar
          </button>
        ) : (
          <span />
        )}
        {step === 1 ? (
          <button type="submit" className="btn-primary">
            Continuar →
          </button>
        ) : (
          <button type="submit" className="btn-primary" disabled={saving}>
            {saving ? (editId ? "Salvando…" : "Salvando e buscando preços…") : editId ? "Salvar alterações" : "Começar a monitorar"}
          </button>
        )}
      </div>
    </form>
  );
}
