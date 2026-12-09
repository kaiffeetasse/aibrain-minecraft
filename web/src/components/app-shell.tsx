"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Boxes, Check, Copy, CreditCard, ExternalLink, FlaskConical, LayoutDashboard, Search, Server, Terminal } from "lucide-react";

import { CommandPalette } from "@/components/command-palette";
import { LegalFooter } from "@/components/legal-footer";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/cn";

const NAV = [
  { href: "/connect", label: "Konsole", icon: Terminal, hint: "Bot verbinden & steuern" },
  { href: "/sessions", label: "Sessions", icon: Server, hint: "Eigener Server, Bot joint" },
  { href: "/dashboard", label: "Übersicht", icon: LayoutDashboard, hint: "Status & Verlauf" },
  { href: "/runs", label: "Läufe", icon: FlaskConical, hint: "Labor, Erfolgsquote, Kosten" },
  { href: "/preise", label: "Preise", icon: CreditCard, hint: "Pakete & Abrechnung" },
];

const SERVER = "192.168.178.107:25565";
const RCON = "127.0.0.1:25574";

function CopyServer() {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(SERVER);
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        } catch {
          setDone(false);
        }
      }}
      className="group flex w-full items-center justify-between gap-2 rounded-[8px] border border-line bg-surface-2 px-2.5 py-2 text-left transition-colors hover:border-line-strong"
    >
      <span className="min-w-0">
        <span className="eyebrow block">Spielserver</span>
        <span className="mono block truncate text-[11.5px] text-fg">{SERVER}</span>
        <span className="mono block truncate text-[10.5px] text-muted">RCON {RCON}</span>
      </span>
      {done ? (
        <Check size={13} className="flex-none text-ok" />
      ) : (
        <Copy size={13} className="flex-none text-muted group-hover:text-fg" />
      )}
    </button>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const active = NAV.find((item) => pathname === item.href || pathname.startsWith(`${item.href}/`));
  const [paletteOpen, setPaletteOpen] = useState(false);

  // WEB-7 AC4: one shortcut, no per-page wiring.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // The entry (WEB-8) is a full page: no sidebar, no chrome around it.
  if (pathname === "/") return <>{children}</>;

  return (
    <div className="flex min-h-screen bg-bg">
      <aside className="sticky top-0 hidden h-screen w-[232px] flex-none flex-col border-r border-line bg-surface lg:flex">
        <div className="flex h-14 items-center gap-2.5 border-b border-line px-4">
          <span className="grid h-7 w-7 place-items-center rounded-[7px] bg-fg text-bg">
            <Boxes size={15} strokeWidth={2} />
          </span>
          <div className="leading-tight">
            <p className="text-[13px] font-semibold tracking-[-0.01em]">Blockmate</p>
            <p className="text-[10.5px] text-muted">Minecraft agent console</p>
          </div>
        </div>

        <nav className="flex flex-col gap-0.5 px-2.5 py-3">
          <p className="eyebrow px-2 pb-1.5">Arbeitsbereich</p>
          {NAV.map((item) => {
            const isActive = active?.href === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-2.5 rounded-[8px] px-2.5 py-2 text-[12.5px] transition-colors",
                  isActive
                    ? "bg-accent-soft font-medium text-accent"
                    : "text-muted hover:bg-surface-2 hover:text-fg",
                )}
              >
                <Icon size={15} strokeWidth={1.8} className="flex-none" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto flex flex-col gap-2 border-t border-line p-2.5">
          <CopyServer />
          <a
            href="https://github.com/kaiffeetasse/aibrain-minecraft"
            className="flex items-center gap-2 rounded-[8px] px-2.5 py-1.5 text-[11.5px] text-muted transition-colors hover:bg-surface-2 hover:text-fg"
          >
            <ExternalLink size={13} strokeWidth={1.8} /> Quellcode
          </a>
          <p className="px-2.5 pb-1 text-[10.5px] text-muted">v0.1 · Fabric 26.3</p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-14 items-center justify-between gap-3 border-b border-line bg-surface/95 px-4 backdrop-blur sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="grid h-6 w-6 place-items-center rounded-[6px] bg-fg text-bg lg:hidden">
              <Boxes size={13} strokeWidth={2} />
            </span>
            <div className="min-w-0">
              <p className="eyebrow leading-none">Blockmate</p>
              {active ? (
                <h1 className="truncate text-[13.5px] font-semibold leading-tight">{active.label}</h1>
              ) : (
                <p className="truncate text-[13.5px] font-semibold leading-tight">Blockmate</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="mono hidden text-[11px] text-muted lg:inline">{SERVER}</span>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Befehlspalette öffnen"
              title="Befehlspalette (Strg/Cmd+K)"
              data-testid="palette-trigger"
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-line bg-surface px-2 text-[12px] text-muted transition-colors hover:bg-surface-2 hover:text-fg"
            >
              <Search size={13} strokeWidth={1.8} />
              <span className="mono hidden text-[10.5px] sm:inline">⌘K</span>
            </button>
            <ThemeToggle />
            <Link
              href="/connect"
              className="inline-flex h-8 items-center rounded-[8px] border border-line bg-surface px-2.5 text-[12px] text-fg transition-colors hover:bg-surface-2 lg:hidden"
            >
              Konsole
            </Link>
          </div>
        </header>

        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6 sm:py-6">{children}</main>
        <LegalFooter />
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}
