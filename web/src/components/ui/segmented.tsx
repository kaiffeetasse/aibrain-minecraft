"use client";

import { cn } from "@/lib/cn";

/** Small two-or-three way switch (variant filters, mode pickers). */
export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
  className,
}: {
  value: T;
  options: readonly T[];
  onChange: (next: T) => void;
  label: string;
  className?: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("flex items-center gap-1 rounded-[8px] border border-line bg-surface p-0.5", className)}
    >
      {options.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={value === option}
          onClick={() => onChange(option)}
          className={cn(
            "h-7 rounded-[6px] px-2.5 text-[11.5px] transition-colors",
            value === option ? "bg-accent-soft font-medium text-accent" : "text-muted hover:text-fg",
          )}
        >
          {option}
        </button>
      ))}
    </div>
  );
}
