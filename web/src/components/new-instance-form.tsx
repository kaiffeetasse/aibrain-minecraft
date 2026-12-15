"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type RoleOption = { id: string; displayName: string; icon: string; priceTier: string };

/** Neue Instanz: Server-Adresse und Spezialisierung (oder Alleskönner). */
export function NewInstanceForm() {
  const router = useRouter();
  const [roles, setRoles] = useState<RoleOption[]>([]);
  const [server, setServer] = useState("");
  const [role, setRole] = useState("allrounder");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void fetch("/api/roles", { cache: "no-store" })
      .then((response) => response.json())
      .then((body: { roles?: RoleOption[] }) => setRoles(body.roles ?? []))
      .catch(() => setError("Spezialisierungen konnten nicht geladen werden."));
  }, []);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/instances", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ server: server.trim(), role }),
      });
      const body = (await response.json().catch(() => ({}))) as {
        ok?: boolean; detail?: string; error?: string; instance?: { id: string };
      };
      if (response.status === 401) {
        setError("Zum Anlegen einer Instanz ist der Zugangscode nötig — bitte auf der Startseite eingeben.");
        return;
      }
      if (!response.ok || !body.ok || !body.instance) {
        setError(body.detail ?? body.error ?? `HTTP ${response.status}`);
        return;
      }
      router.push(`/agents/${encodeURIComponent(body.instance.id)}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="flex max-w-[520px] flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <label className="flex flex-col gap-1.5">
        <span className="eyebrow">Server-Adresse</span>
        <Input
          value={server}
          onChange={(event) => setServer(event.target.value)}
          placeholder="mc.example.com oder 1.2.3.4:25565"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          data-testid="instance-server"
        />
      </label>

      <label className="flex flex-col gap-1.5">
        <span className="eyebrow">Spezialisierung</span>
        <select
          value={role}
          onChange={(event) => setRole(event.target.value)}
          className="h-9 w-full rounded-[8px] border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-accent focus:ring-2 focus:ring-accent-soft"
          data-testid="instance-role"
        >
          {(roles.length ? roles : [{ id: "allrounder", displayName: "Alleskönner", icon: "✳︎", priceTier: "allrounder" }]).map((option) => (
            <option key={option.id} value={option.id}>
              {option.icon ? `${option.icon} ` : ""}
              {option.displayName}
              {option.id === "allrounder" ? " (Alleskönner)" : ""}
            </option>
          ))}
        </select>
      </label>

      {error ? (
        <p className="text-[12px] leading-snug text-danger" role="alert" data-testid="instance-error">
          {error}
        </p>
      ) : null}

      <div className="flex items-center gap-2">
        <Button type="submit" variant="primary" size="md" disabled={busy !== null || !server.trim()} data-testid="instance-submit">
          {busy ? <Loader2 size={14} className="animate-spin" /> : null}
          Instanz erstellen
        </Button>
        <Link href="/agents" className="text-[12.5px] text-muted underline-offset-2 hover:text-fg hover:underline">
          Abbrechen
        </Link>
      </div>
    </form>
  );
}
