import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { LEGAL_DOCS, LEGAL_LINKS, legalDoc } from "@/lib/legal";

/**
 * BIZ-5: one route for all four legal drafts. The texts live in lib/legal.ts so
 * the footer, the tests and these pages cannot drift apart. The banner is not
 * decoration: the texts are a pre-lawyer draft and must say so.
 */

type Params = { params: Promise<{ slug: string }> };

export function generateStaticParams() {
  return LEGAL_DOCS.map((doc) => ({ slug: doc.slug }));
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const doc = legalDoc((await params).slug);
  return { title: doc ? `${doc.title} — Blockmate` : "Rechtliches — Blockmate" };
}

export default async function LegalPage({ params }: Params) {
  const doc = legalDoc((await params).slug);
  if (!doc) notFound();

  return (
    <div className="mx-auto w-full max-w-[720px] px-4 py-8 sm:py-12">
      <p className="eyebrow">Rechtliches</p>
      <h1 className="mt-1 text-[24px] font-semibold tracking-[-0.02em]">{doc.title}</h1>
      <p className="mt-2 text-[13px] leading-relaxed text-muted">{doc.lead}</p>

      <p
        className="mt-4 rounded-[8px] border border-line bg-surface-2 px-3 py-2 text-[11.5px] leading-snug text-muted"
        data-testid="legal-draft-banner"
      >
        Entwurf, Stand {doc.updated} — vor dem ersten Verkauf rechtlich zu prüfen (Story BIZ-5). Mit «…»
        markierte Stellen müssen vorher ausgefüllt werden.
      </p>

      <nav className="mt-5 flex flex-wrap gap-x-4 gap-y-1 text-[12px]" aria-label="Weitere Rechtstexte">
        {LEGAL_LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={link.href.endsWith(doc.slug) ? "text-accent" : "text-muted hover:text-fg"}
          >
            {link.label}
          </Link>
        ))}
      </nav>

      <article className="mt-6 flex flex-col gap-6 border-t border-line pt-6">
        {doc.sections.map((section) => (
          <section key={section.heading}>
            <h2 className="text-[14px] font-semibold tracking-[-0.01em]">{section.heading}</h2>
            {section.paragraphs?.map((text) => (
              <p key={text} className="mt-2 text-[12.5px] leading-relaxed text-muted">
                {text}
              </p>
            ))}
            {section.items ? (
              <ul className="mt-2 flex list-disc flex-col gap-1.5 pl-5 text-[12.5px] leading-relaxed text-muted">
                {section.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ) : null}
          </section>
        ))}
      </article>

      <p className="mt-8 border-t border-line pt-4 text-[11px] leading-snug text-muted">
        Kein offizielles Minecraft-Produkt — nicht von Mojang oder Microsoft genehmigt oder mit ihnen
        verbunden.
      </p>
    </div>
  );
}
