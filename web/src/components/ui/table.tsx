import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

/** WEB-7 AC2: one table primitive, so numbers use the same hairlines everywhere. */
export function Table({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn("w-full overflow-x-auto", className)}>
      <table className="w-full border-collapse text-left text-[12px]">{children}</table>
    </div>
  );
}

export function THead({ children }: { children: ReactNode }) {
  return <thead className="border-b border-line text-[10.5px] uppercase tracking-[0.08em] text-muted">{children}</thead>;
}

export function TBody({ children }: { children: ReactNode }) {
  return <tbody className="divide-y divide-line">{children}</tbody>;
}

export function TR({ children, className }: { children: ReactNode; className?: string }) {
  return <tr className={cn("transition-colors hover:bg-surface-2", className)}>{children}</tr>;
}

export function TH({ children, className, align = "left" }: { children: ReactNode; className?: string; align?: "left" | "right" }) {
  return <th className={cn("py-2 pr-3 font-medium last:pr-0", align === "right" && "text-right", className)}>{children}</th>;
}

export function TD({ children, className, align = "left" }: { children: ReactNode; className?: string; align?: "left" | "right" }) {
  return <td className={cn("py-2 pr-3 align-top last:pr-0", align === "right" && "text-right", className)}>{children}</td>;
}
