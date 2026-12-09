import type { Metadata } from "next";

import { LegalView, legalMetadata } from "@/components/legal-page";

export const metadata: Metadata = legalMetadata("agb", "Blockmate");

export default function Page() {
  return <LegalView slug="agb" />;
}
