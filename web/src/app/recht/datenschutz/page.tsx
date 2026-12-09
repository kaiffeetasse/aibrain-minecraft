import type { Metadata } from "next";

import { LegalView, legalMetadata } from "@/components/legal-page";

export const metadata: Metadata = legalMetadata("datenschutz", "Blockmate");

export default function Page() {
  return <LegalView slug="datenschutz" />;
}
