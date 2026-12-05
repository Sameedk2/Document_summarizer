import { motion } from "motion/react";
import { cn } from "@/lib/utils";

export interface Choice<T extends string> {
  value: T;
  label: string;
  hint?: string;
}

interface Props<T extends string> {
  legend: string;
  name: string;
  value: T;
  options: Choice<T>[];
  onChange: (value: T) => void;
}

/** Native radio inputs (arrow-key navigation, screen-reader semantics) with a sliding selection pill. */
export function Segmented<T extends string>({ legend, name, value, options, onChange }: Props<T>) {
  const selected = options.find((option) => option.value === value);
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm font-medium">{legend}</legend>
      <div
        className="grid rounded-full bg-sheet-2 p-1"
        style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}
      >
        {options.map((option) => {
          const active = option.value === value;
          return (
            <label
              key={option.value}
              className="relative flex h-9 cursor-pointer items-center justify-center rounded-full text-sm font-medium has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent"
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={active}
                onChange={() => onChange(option.value)}
                className="sr-only"
              />
              {active && (
                <motion.span
                  layoutId={`${name}-selection`}
                  className="absolute inset-0 rounded-full border border-line bg-sheet"
                  transition={{ type: "spring", stiffness: 380, damping: 32 }}
                />
              )}
              <span className={cn("relative transition-colors", active ? "text-ink" : "text-muted")}>
                {option.label}
              </span>
            </label>
          );
        })}
      </div>
      {selected?.hint && <p className="mt-2 text-sm text-muted">{selected.hint}</p>}
    </fieldset>
  );
}
