"use client";

import { useCallback, useEffect, useState } from "react";
import { ListOrdered, Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";

export type QueueJob = {
  id: string;
  text: string;
  requestedBy?: string;
  status?: string;
  createdAt?: string;
};

const STATUS_LABEL: Record<string, string> = {
  queued: "wartet",
  running: "läuft",
  paused: "pausiert",
  done: "fertig",
  failed: "fehlgeschlagen",
};

/**
 * WEB-3 AC4: the queue is the mod's (`WorkQueue`), the panel only calls it.
 * Jobs added while the agent works wait for their turn; nothing starts twice.
 */
export function QueuePanel({
  token,
  queue,
  onChanged,
}: {
  token: string;
  queue: QueueJob[];
  onChanged: () => void;
}) {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const headers = useCallback(
    (json: boolean) => ({
      ...(json ? { "content-type": "application/json" } : {}),
      ...(token ? { "x-aibrain-token": token } : {}),
    }),
    [token],
  );

  useEffect(() => {
    if (!queue.some((job) => job.status === "running")) return;
    // A running job ends without a push of its own yet; a slow refresh keeps
    // the list honest instead of showing "läuft" forever.
    const timer = setInterval(onChanged, 5000);
    return () => clearInterval(timer);
  }, [queue, onChanged]);

  const add = async () => {
    const value = text.trim();
    if (!value) return;
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/queue", {
        method: "POST",
        headers: headers(true),
        body: JSON.stringify({ text: value }),
      });
      const data = (await response.json()) as { ok?: boolean; error?: string; detail?: string };
      if (!response.ok || !data.ok) {
        setError(queueError(data.error, data.detail));
        return;
      }
      setText("");
      onChanged();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (id: string) => {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch(`/api/queue/${encodeURIComponent(id)}`, { method: "DELETE", headers: headers(false) });
      if (response.status !== 404 && !response.ok) {
        const data = (await response.json().catch(() => ({}))) as { error?: string; detail?: string };
        setError(queueError(data.error, data.detail));
        return;
      }
      onChanged();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHead
        title={
          <span className="inline-flex items-center gap-1.5">
            <ListOrdered size={13} strokeWidth={1.6} className="text-muted" /> Warteschlange
          </span>
        }
        hint={queue.length === 0 ? "leer" : `${queue.length} Aufträge`}
      />
      <CardBody className="flex flex-col gap-2">
        <div className="flex gap-2">
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void add();
            }}
            placeholder="Nächste Aufgabe in die Warteschlange"
            className="h-8 min-w-0 flex-1 rounded-[8px] border border-line bg-surface px-2.5 text-[12.5px] outline-none placeholder:text-placeholder focus:border-accent"
            data-testid="queue-input"
          />
          <Button variant="secondary" size="sm" onClick={() => void add()} disabled={!text.trim() || busy}>
            <Plus size={12} strokeWidth={1.75} /> Einreihen
          </Button>
        </div>

        {error ? <p className="border-l-2 border-warn bg-surface px-2 py-1.5 text-[11.5px] text-fg">{error}</p> : null}

        {queue.length === 0 ? (
          <p className="py-2 text-[12px] text-muted">Nichts geplant. Was jetzt läuft, steht oben.</p>
        ) : (
          <ul className="divide-y divide-line">
            {queue.map((job) => (
              <li key={job.id} className="flex items-center gap-2 py-1.5" data-testid="queue-item">
                <span className="min-w-0 flex-1 truncate text-[12px]" title={job.text}>
                  {job.text}
                </span>
                <span className="mono flex-none text-[10.5px] uppercase tracking-[0.06em] text-muted">
                  {STATUS_LABEL[job.status ?? "queued"] ?? job.status}
                </span>
                <button
                  type="button"
                  onClick={() => void remove(job.id)}
                  disabled={busy}
                  className="flex-none rounded p-1 text-muted transition-colors hover:text-danger disabled:opacity-50"
                  aria-label={`Auftrag entfernen: ${job.text}`}
                >
                  <Trash2 size={12} strokeWidth={1.6} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}

export function queueError(error?: string, detail?: string): string {
  if (error === "queue_unavailable") {
    return `Dieser Server hat noch keine Warteschlange (das Mod liefert sie ab CMP-1). Details: ${detail ?? "unbekannt"}`;
  }
  if (error === "rcon_not_configured") return "Kein RCON-Zugang verbunden — Warteschlange nicht erreichbar.";
  return detail ?? error ?? "Warteschlange nicht erreichbar.";
}
