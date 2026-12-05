interface Props {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}

export function SwitchRow({ label, checked, onChange }: Props) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-control px-3 py-2.5 text-sm transition-colors hover:bg-sheet-2">
      <span>{label}</span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="peer sr-only"
      />
      <span
        aria-hidden
        className="relative h-6 w-10 shrink-0 rounded-full border border-muted/60 bg-line transition-colors peer-checked:border-accent peer-checked:bg-accent peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent peer-checked:[&>span]:translate-x-4"
      >
        <span className="absolute left-0.5 top-0.5 size-4 rounded-full bg-sheet transition-transform duration-200" />
      </span>
    </label>
  );
}
