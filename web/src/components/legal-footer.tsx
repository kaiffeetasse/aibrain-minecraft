import Link from "next/link";

import { LEGAL_LINKS } from "@/lib/legal";

/**
 * BIZ-5 AC2: the Minecraft notice and the legal links must be visible, not
 * buried in the menu. One line, muted, wraps on 390 px.
 */
export function LegalFooter({ compact = false }: { compact?: boolean }) {
  return (
    <footer
      className={
        compact
          ? "flex flex-wrap items-center justify-center gap-x-2 gap-y-1 text-[10.5px] leading-snug text-muted"
          : "flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line px-4 py-3 text-[11px] leading-snug text-muted"
      }
      data-testid="legal-footer"
    >
      <span>Kein offizielles Minecraft-Produkt — nicht mit Mojang oder Microsoft verbunden.</span>
      <span className="hidden sm:inline" aria-hidden>
        ·
      </span>
      {LEGAL_LINKS.map((link) => (
        <Link key={link.href} href={link.href} className="hover:text-fg underline-offset-2 hover:underline">
          {link.label}
        </Link>
      ))}
    </footer>
  );
}
