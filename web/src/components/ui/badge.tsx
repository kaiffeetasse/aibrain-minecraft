import { cn } from "@/lib/cn";

type Tone = "neutral" | "accent" | "ok" | "warn" | "danger";

const tones: Record<Tone, string> = {
  neutral: "border-line bg-surface-2 text-muted",
  accent: "border-chip-accent-line bg-chip-accent-bg text-accent",
  ok: "border-chip-ok-line bg-chip-ok-bg text-ok",
  warn: "border-chip-warn-line bg-chip-warn-bg text-chip-warn-fg",
  danger: "border-chip-danger-line bg-chip-danger-bg text-danger",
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
