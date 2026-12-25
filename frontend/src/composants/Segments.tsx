interface Option<T extends string> { value: T; label: string; disabled?: boolean; hint?: string }

export function Segments<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: Option<T>[]; onChange: (v: T) => void;
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="etiquette">{label}</legend>
      <div className="inline-flex max-w-full flex-wrap rounded-lg bg-bulle p-0.5 dark:bg-lateral">
        {options.map((o) => (
          <button key={o.value} type="button" aria-pressed={o.value === value} disabled={o.disabled} title={o.hint} onClick={() => onChange(o.value)}
            className={`rounded-md border px-3 py-1 text-sm transition-colors disabled:opacity-40 ${
              o.value === value ? "border-trait bg-fond text-texte" : "border-transparent text-doux enabled:hover:text-texte"}`}>
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
