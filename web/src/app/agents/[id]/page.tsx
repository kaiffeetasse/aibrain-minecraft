export const instant = false;

import { InstanceDashboard } from "@/components/instance-dashboard";
import { Card, CardBody, CardHead } from "@/components/ui/card";

/** Detailansicht einer Agenten-Instanz: Auftrag, Log, Karte, Inventar, Einstellungen. */
export default async function InstancePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Card>
      <CardHead title="Agent" hint="Übersicht, Karte, Live-Bild, Log und Einstellungen." />
      <CardBody>
        <InstanceDashboard id={decodeURIComponent(id)} />
      </CardBody>
    </Card>
  );
}
