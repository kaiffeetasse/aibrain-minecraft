"use client";

import type { ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

const base =
  "inline-flex items-center justify-center gap-1.5 rounded-[8px] border text-[12.5px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45";

const variants: Record<Variant, string> = {
  primary: "border-transparent bg-accent text-white hover:bg-[oklch(0.5_0.163_258)]",
  secondary: "border-line bg-surface text-fg hover:bg-surface-2",
  ghost: "border-transparent bg-transparent text-muted hover:text-fg hover:bg-surface-2",
  danger: "border-line bg-surface text-danger hover:bg-[oklch(0.97_0.03_25)]",
};

const sizes: Record<Size, string> = {
  sm: "h-7 px-2.5",
  md: "h-9 px-3.5",
};

export function Button({
  variant = "secondary",
  size = "md",
  className,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }) {
  return <button type={type} className={cn(base, variants[variant], sizes[size], className)} {...props} />;
}
