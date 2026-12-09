"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

import { cn } from "@/lib/cn";

/**
 * WEB-7 AC3: one switch for dark/light, system default, remembered per browser.
 * The first paint is set by the inline script in `layout.tsx`; this component
 * only mirrors that state and writes changes back.
 */
const KEY = "blockmate-theme";
const EVENT = "blockmate:theme";

function current(): "dark" | "light" {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

function apply(theme: "dark" | "light") {
  document.documentElement.classList.toggle("dark", theme === "dark");
}

/** Shared with the command palette, so both paths persist the same choice. */
export function toggleTheme() {
  const next = current() === "dark" ? "light" : "dark";
  apply(next);
  localStorage.setItem(KEY, next);
  window.dispatchEvent(new Event(EVENT));
  return next;
}

export function ThemeToggle({ className, withLabel = false }: { className?: string; withLabel?: boolean }) {
  const [theme, setTheme] = useState<"dark" | "light" | null>(null);

  useEffect(() => {
    const sync = () => setTheme(current());
    sync();
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    // Only follow the system while the user has not chosen explicitly.
    const onSystem = () => {
      if (!localStorage.getItem(KEY)) {
        apply(media.matches ? "dark" : "light");
        sync();
      }
    };
    media.addEventListener("change", onSystem);
    window.addEventListener(EVENT, sync);
    return () => {
      media.removeEventListener("change", onSystem);
      window.removeEventListener(EVENT, sync);
    };
  }, []);

  const toggle = () => {
    setTheme(toggleTheme());
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={theme === "dark" ? "Helles Design einschalten" : "Dunkles Design einschalten"}
      title={theme === "dark" ? "Helles Design" : "Dunkles Design"}
      data-testid="theme-toggle"
      className={cn(
        "inline-flex h-8 items-center justify-center gap-1.5 rounded-[8px] border border-line bg-surface text-[12px] text-muted transition-colors hover:bg-surface-2 hover:text-fg",
        withLabel ? "px-2.5" : "w-8",
        className,
      )}
    >
      {theme === null ? (
        <span className="h-3.5 w-3.5" aria-hidden />
      ) : theme === "dark" ? (
        <Sun size={14} strokeWidth={1.8} aria-hidden />
      ) : (
        <Moon size={14} strokeWidth={1.8} aria-hidden />
      )}
      {withLabel ? <span>{theme === "dark" ? "Hell" : "Dunkel"}</span> : null}
    </button>
  );
}
