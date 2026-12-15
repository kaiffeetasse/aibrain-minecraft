export const instant = false;

import { InstanceDetail } from "@/components/instance-detail";
import { Card, CardBody, CardHead } from "@/components/ui/card";

/** Detailansicht einer Agenten-Instanz: Einstellungen, Live-Zustand, Fähigkeiten. */
export default async function InstancePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Card>
      <CardHead title="Instanz" hint="Einstellungen, Live-Zustand und Fähigkeiten dieses Agenten." />
      <CardBody>
        <InstanceDetail id={decodeURIComponent(id)} />
      </CardBody>
    </Card>
  );
}
