import { Card, CardBody, CardHead } from "@/components/ui/card";
import { WorldMap } from "@/components/world-map";

/**
 * Die Karte ist der schnellste Weg zu sehen, was der Bot gebaut hat: ein Bild
 * statt sechzig RCON-Zeilen. Datenweg: Mod (`/map`) -> `/api/map` -> Leinwand.
 */
export default function KartePage() {
  return (
    <Card>
      <CardHead
        title="Weltkarte"
        hint="Von oben, ein Block je Zelle, live aus den Chunks des Clients."
      />
      <CardBody>
        <WorldMap />
      </CardBody>
    </Card>
  );
}
