"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Check, Loader2 } from "lucide-react";

import { RoleIcon } from "@/components/role-icon";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type RoleOption = { id: string; displayName: string; priceTier: string };

const FALLBACK: RoleOption[] = [{ id: "allrounder", displayName: "Alleskönner", priceTier: "allrounder" }];

/** Neuer Agent: Server-Adresse und Spezialisierung (oder Alleskönner). */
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
        setError("Zum Anlegen eines Agenten ist der Zugangscode nötig — bitte auf der Startseite eingeben.");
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

  const options = roles.length ? roles : FALLBACK;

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

      <fieldset className="flex flex-col gap-1.5" data-testid="instance-role">
        <legend className="eyebrow mb-1.5">Spezialisierung</legend>
        <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
          {options.map((option) => {
            const active = role === option.id;
            return (
              <button
                key={option.id}
                type="button"
                onClick={() => setRole(option.id)}
                aria-pressed={active}
                className={`flex items-center gap-2 rounded-[8px] border px-2.5 py-2 text-left text-[12.5px] transition-colors ${
                  active
                    ? "border-accent bg-accent-soft text-fg"
                    : "border-line bg-surface text-muted hover:bg-surface-2 hover:text-fg"
                }`}
                data-testid={`instance-role-${option.id}`}
              >
                <RoleIcon role={option.id} size={16} className={active ? "text-accent" : "text-muted"} />
                <span className="min-w-0 flex-1 truncate">{option.displayName}</span>
                {active ? <Check size={14} strokeWidth={1.5} className="flex-none text-accent" /> : null}
              </button>
            );
          })}
        </div>
      </fieldset>

      {error ? (
        <p className="text-[12px] leading-snug text-danger" role="alert" data-testid="instance-error">
          {error}
        </p>
      ) : null}

      <div className="flex items-center gap-2">
        <Button type="submit" variant="primary" size="md" disabled={busy || !server.trim()} data-testid="instance-submit">
          {busy ? <Loader2 size={14} className="animate-spin" /> : null}
          Agent erstellen
        </Button>
        <Link href="/agents" className="text-[12.5px] text-muted underline-offset-2 hover:text-fg hover:underline">
          Abbrechen
        </Link>
      </div>
    </form>
  );
}
