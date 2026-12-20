import { useEffect, useId, useRef, useState } from "react";
import { api } from "../api/client";
import type { Airport } from "../api/types";

/** Campo IATA com autocomplete por cidade, nome do aeroporto ou código. */
export default function AirportInput({
  label,
  value,
  onChange,
  onSelect,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (iata: string) => void;
  /** Chamado só ao escolher uma sugestão. Se informado, o campo limpa após a escolha. */
  onSelect?: (iata: string) => void;
  placeholder?: string;
}) {
  const id = useId();
  const [text, setText] = useState(value);
  const [items, setItems] = useState<Airport[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const timer = useRef<number>();

  useEffect(() => {
    if (!onSelect) setText(value);
  }, [value, onSelect]);

  const query = (q: string) => {
    window.clearTimeout(timer.current);
    if (q.trim().length < 2) {
      setItems([]);
      return;
    }
    timer.current = window.setTimeout(() => {
      api
        .airports(q)
        .then((r) => {
          setItems(r);
          setActive(0);
          setOpen(true);
        })
        .catch(() => setItems([]));
    }, 200);
  };

  const pick = (a: Airport) => {
    setOpen(false);
    if (onSelect) {
      onSelect(a.iata);
      setText("");
      setItems([]);
      return;
    }
    onChange(a.iata);
    setText(a.iata);
  };

  return (
    <div className="relative">
      <label htmlFor={id} className="label">
        {label}
      </label>
      <input
        id={id}
        className="input uppercase placeholder:normal-case"
        value={text}
        placeholder={placeholder ?? "Cidade, aeroporto ou código"}
        autoComplete="off"
        role="combobox"
        aria-expanded={open && items.length > 0}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        onChange={(e) => {
          const v = e.target.value;
          setText(v);
          if (!onSelect) onChange(/^[a-zA-Z]{3}$/.test(v) ? v.toUpperCase() : "");
          query(v);
        }}
        onKeyDown={(e) => {
          if (!open || !items.length) return;
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setActive((i) => Math.min(i + 1, items.length - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActive((i) => Math.max(i - 1, 0));
          } else if (e.key === "Enter") {
            e.preventDefault();
            const a = items[active];
            if (a) pick(a);
          } else if (e.key === "Escape") setOpen(false);
        }}
        onBlur={() => window.setTimeout(() => setOpen(false), 150)}
        onFocus={() => items.length && setOpen(true)}
      />
      {open && items.length > 0 && (
        <ul
          id={`${id}-list`}
          role="listbox"
          className="absolute z-30 mt-1 max-h-72 w-full overflow-auto rounded-xl border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-900"
        >
          {items.map((a, i) => (
            <li
              key={a.iata}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(a);
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-center gap-3 px-3 py-2 text-sm ${
                i === active ? "bg-brand-50 dark:bg-brand-900/40" : ""
              }`}
            >
              <span className="w-10 font-mono font-semibold">{a.iata}</span>
              <span className="min-w-0">
                <span className="block truncate">{a.city}</span>
                <span className="block truncate text-xs text-slate-500">
                  {a.name} · {a.country}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
