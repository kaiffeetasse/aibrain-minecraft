import { describe, expect, it } from "vitest";

import { DISCLAIMER_DE, DISCLAIMER_EN, LEGAL_DOCS, LEGAL_LINKS, legalDoc } from "../legal";

/**
 * BIZ-5: the texts are content, so the tests check invariants a lawyer or a
 * visitor would notice — not typography: every document exists, nothing is
 * empty, the privacy text names the data categories of AC4, and the draft
 * marker stays visible until the review happened.
 */
describe("legal texts", () => {
  it("ships the four documents with unique slugs and routes", () => {
    expect(LEGAL_DOCS.map((doc) => doc.slug)).toEqual(["impressum", "datenschutz", "agb", "widerruf"]);
    expect(LEGAL_LINKS.map((link) => link.href)).toEqual([
      "/recht/impressum",
      "/recht/datenschutz",
      "/recht/agb",
      "/recht/widerruf",
    ]);
  });

  it("has no empty sections", () => {
    for (const doc of LEGAL_DOCS) {
      expect(doc.title.length).toBeGreaterThan(3);
      expect(doc.sections.length).toBeGreaterThanOrEqual(3);
      for (const section of doc.sections) {
        const body = [...(section.paragraphs ?? []), ...(section.items ?? [])].join(" ");
        expect(body.trim().length, `${doc.slug}/${section.heading}`).toBeGreaterThan(20);
      }
    }
  });

  it("names the data categories and the retention promise (AC4)", () => {
    const privacy = legalDoc("datenschutz");
    expect(privacy).not.toBeNull();
    const text = JSON.stringify(privacy);
    for (const needle of ["Spielername", "IP", "Inventar", "Lösch", "KI-Anbieter", "12 Stunden"]) {
      expect(text, needle).toContain(needle);
    }
  });

  it("keeps the draft markers that must be filled before selling", () => {
    const imprint = JSON.stringify(legalDoc("impressum"));
    expect(imprint).toContain("§ 5");
    expect(imprint).toContain("«");
    expect(JSON.stringify(legalDoc("widerruf"))).toContain("§ 356 Abs. 5 BGB");
  });

  it("carries the Minecraft notice in German and English", () => {
    expect(DISCLAIMER_DE).toContain("Kein offizielles Minecraft-Produkt");
    expect(DISCLAIMER_EN).toContain("NOT AN OFFICIAL MINECRAFT PRODUCT");
    expect(JSON.stringify(legalDoc("agb"))).toContain(DISCLAIMER_DE);
  });

  it("returns null for an unknown slug", () => {
    expect(legalDoc("impressum")).not.toBeNull();
    expect(legalDoc("foo")).toBeNull();
  });
});
