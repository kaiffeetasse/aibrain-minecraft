import { cn } from "@/lib/cn";

type Tone = "neutral" | "accent" | "ok" | "warn" | "danger";

const tones: Record<Tone, string> = {
  neutral: "border-line bg-surface-2 text-muted",
  accent: "border-[oklch(0.88_0.04_258)] bg-accent-soft text-accent",
  ok: "border-[oklch(0.88_0.05_152)] bg-[oklch(0.97_0.03_152)] text-ok",
  warn: "border-[oklch(0.9_0.06_78)] bg-[oklch(0.975_0.04_78)] text-[oklch(0.52_0.12_78)]",
  danger: "border-[oklch(0.9_0.05_25)] bg-[oklch(0.972_0.025_25)] text-danger",
};

export function Badge({
  tone = "neutral",
  dot = false,
  children,
  className,
}: {
  tone?: Tone;
  dot?: boolean;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-full border px-2 text-[11px] font-medium",
        tones[tone],
        className,
      )}
    >
      {dot ? <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden /> : null}
      {children}
    </span>
  );
}

export function StatusDot({ state }: { state: "live" | "ok" | "idle" | "warn" }) {
  const cls = state === "live" ? "marker-live" : state === "ok" ? "marker-ok" : state === "warn" ? "marker-warn" : "marker-idle";
  return <span className={`marker ${cls}`} aria-hidden />;
}
