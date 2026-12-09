import type { InputHTMLAttributes, Ref } from "react";

import { cn } from "@/lib/cn";

const field =
  "h-9 w-full rounded-[8px] border border-line bg-surface px-2.5 text-[13px] text-fg outline-none transition-colors placeholder:text-placeholder hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent-soft";

export function Input({
  className,
  ref,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { ref?: Ref<HTMLInputElement> }) {
  return <input ref={ref} className={cn(field, className)} {...props} />;
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="eyebrow">{label}</span>
      {children}
      {hint ? <span className="text-[11px] text-muted">{hint}</span> : null}
    </label>
  );
}
