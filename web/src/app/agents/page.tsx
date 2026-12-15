import { AgentsList } from "@/components/agents-list";
import { Card, CardBody, CardHead } from "@/components/ui/card";

/**
 * Agenten: Liste der Instanzen (nur Name + Status) mit Button für eine neue
 * Instanz. Server-Adresse und Spezialisierung stehen erst in der Detailansicht.
 */
export default function AgentsPage() {
  return (
    <Card>
      <CardHead
        title="Agenten"
        hint="Laufende Instanzen — eine auswählen für Server, Spezialisierung und Live-Zustand."
      />
      <CardBody>
        <AgentsList />
      </CardBody>
    </Card>
  );
}
