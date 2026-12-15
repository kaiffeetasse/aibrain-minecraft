import { NewInstanceForm } from "@/components/new-instance-form";
import { Card, CardBody, CardHead } from "@/components/ui/card";

/** Neue Instanz anlegen: Server-Adresse und Spezialisierung (oder Alleskönner). */
export default function NewInstancePage() {
  return (
    <Card>
      <CardHead
        title="Neue Instanz"
        hint="Server-Adresse eintragen und eine Spezialisierung wählen — oder Alleskönner."
      />
      <CardBody>
        <NewInstanceForm />
      </CardBody>
    </Card>
  );
}
