import { CheckCircle } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";
import type { Choice } from "./Segmented";

interface Props<T extends string> {
  legend: string;
  name: string;
  value: T;
  options: Choice<T>[];
  onChange: (value: T) => void;
}

/** Vertical radio list where each option explains itself. */
export function ChoiceList<T extends string>({ legend, name, value, options, onChange }: Props<T>) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm font-medium">{legend}</legend>
      <div className="grid gap-1.5">
        {options.map((option) => {
          const active = option.value === value;
          return (
            <label
              key={option.value}
              className={cn(
                "flex cursor-pointer items-start justify-between gap-3 rounded-control border px-4 py-3 transition-colors",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent",
                active ? "border-accent bg-accent-soft" : "border-line bg-sheet hover:bg-sheet-2",
              )}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={active}
                onChange={() => onChange(option.value)}
                className="sr-only"
              />
              <span>
                <span className="block text-sm font-medium">{option.label}</span>
                {option.hint && <span className="block text-sm text-muted">{option.hint}</span>}
              </span>
              {active && <CheckCircle size={20} weight="fill" className="mt-0.5 shrink-0 text-accent" aria-hidden />}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
