import { AgentsView } from "@/components/agents-view";
import { Card, CardBody, CardHead } from "@/components/ui/card";

/**
 * Alle verfügbaren Agenten (Rollen-Presets) mit ihren Werkzeugen und Grenzen,
 * dazu der Live-Zustand der laufenden Instanz. Auswählen zeigt Details und
 * setzt den Agenten auf Wunsch als aktiven.
 */
export default function AgentsPage() {
  return (
    <Card>
      <CardHead
        title="Agenten"
        hint="Verfügbare Agenten-Profile — auswählen für Details, Werkzeuge und Grenzen."
      />
      <CardBody>
        <AgentsView />
      </CardBody>
    </Card>
  );
}
