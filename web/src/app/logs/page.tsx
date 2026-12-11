import { Card, CardBody, CardHead } from "@/components/ui/card";
import { LogStream } from "@/components/log-stream";

/**
 * Alles, was der Agent tut, live: LLM-Anfragen und -Antworten, Tool-Aufrufe,
 * Positionen, Sprünge, RCON-Befehle und die Ausgabe des Laufs.
 */
export default function LogsPage() {
  return (
    <Card>
      <CardHead
        title="Live-Log"
        hint="Denken, Entscheiden, Handeln — jede Zeile mit Zeitstempel, filterbar nach Art."
      />
      <CardBody>
        <LogStream />
      </CardBody>
    </Card>
  );
}
