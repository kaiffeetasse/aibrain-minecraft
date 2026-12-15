"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowLeft,
  Check,
  Circle,
  Drumstick,
  Globe2,
  Heart,
  LayoutGrid,
  Loader2,
  Map as MapIcon,
  MapPin,
  Pencil,
  ScrollText,
  Send,
  SlidersHorizontal,
  Square,
  Trash2,
  Unplug,
  Video,
  type LucideIcon,
} from "lucide-react";

import { LogStream } from "@/components/log-stream";
import { RoleIcon } from "@/components/role-icon";
import { McInventory, type InventoryData } from "@/components/mc-inventory";
import { WorldMap } from "@/components/world-map";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type PlanTodo = { text: string; status: "pending" | "in_progress" | "done" };
type TaskPlan = { title: string | null; todos: PlanTodo[]; current: string; updatedAt?: number };
type Task = {
  text: string;
  status: string;
  startedAt: number | null;
  finishedAt: number | null;
  detail?: string | null;
  plan: TaskPlan | null;
};

type Detail = {
  ok: boolean;
  instance: { id: string; name: string; server: string; role: string; createdAt: number; status: "running" | "stopped" };
  role: {
    id: string; displayName: string; icon: string; priceTier: string;
    capabilities: { can: string[]; cannot: string[] };
    tools: string[]; skills: string[]; limits: { maxSteps: number };
  };
  task: Task | null;
  queued: number;
  live: { state: Record<string, unknown> | null; inventory: InventoryData | null } | null;
};

type TabId = "overview" | "map" | "live" | "log" | "settings";

const TABS: { id: TabId; label: string; icon: LucideIcon }[] = [
  { id: "overview", label: "Übersicht", icon: LayoutGrid },
  { id: "map", label: "Karte", icon: MapIcon },
  { id: "live", label: "Live", icon: Video },
  { id: "log", label: "Log", icon: ScrollText },
  { id: "settings", label: "Einstellungen", icon: SlidersHorizontal },
];

function fmtDate(ts: number): string {
  return new Date(ts).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

function fmtDuration(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return minutes > 0 ? `${minutes} min ${seconds} s` : `${seconds} s`;
}

const TASK_STATUS: Record<string, { label: string; tone: "accent" | "warn" | "ok" | "danger" | "neutral" }> = {
  running: { label: "läuft", tone: "accent" },
  queued: { label: "wartet", tone: "warn" },
  done: { label: "erledigt", tone: "ok" },
  failed: { label: "fehlgeschlagen", tone: "danger" },
  cancelled: { label: "abgebrochen", tone: "warn" },
};

function InlineStat({ icon, label, value, title }: { icon: React.ReactNode; label: string; value: string; title?: string }) {
  return (
    <span
      className="inline-flex items-center gap-1.5 whitespace-nowrap"
      title={title ?? `${label}: ${value}`}
      aria-label={`${label}: ${value}`}
      data-testid={`instance-stat-${label.toLowerCase()}`}
    >
      <span className="text-muted" aria-hidden>{icon}</span>
      <span className="font-mono text-[11.5px] leading-none text-fg">{value}</span>
    </span>
  );
}

function Panel({ children, className, ...rest }: React.HTMLAttributes<HTMLElement>) {
  return (
    <section className={`rounded-[10px] border border-line bg-surface p-4 ${className ?? ""}`} {...rest}>
      {children}
    </section>
  );
}

/** Live-Bild des Clients: MJPEG-Strom vom Xvfb-Fenster (`/api/stream`). */
function LiveStreamPanel({ running }: { running: boolean }) {
  const [nonce, setNonce] = useState(0);
  const [failed, setFailed] = useState(false);
  if (!running) {
    return (
      <Panel data-testid="instance-live-stream">
        <p className="rounded-lg border border-dashed border-line p-6 text-center text-[12.5px] text-muted">
          Live-Bild erscheint, sobald der Agent läuft.
        </p>
      </Panel>
    );
  }
  return (
    <Panel data-testid="instance-live-stream" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <p className="eyebrow">Live-Bild</p>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-chip-danger-line bg-chip-danger-bg px-2 py-0.5 text-[10.5px] text-danger">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-danger" /> live
          </span>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            setFailed(false);
            setNonce((value) => value + 1);
          }}
          data-testid="instance-stream-reload"
        >
          Neu verbinden
        </Button>
      </div>
      <div className="overflow-hidden rounded-[8px] border border-line bg-black">
        <img
          key={nonce}
          src={`/api/stream?v=${nonce}`}
          alt="Live-Bild des Minecraft-Agenten"
          className="block h-auto w-full"
          data-testid="instance-stream-image"
          onError={() => setFailed(true)}
          onLoad={() => setFailed(false)}
        />
      </div>
      {failed ? (
        <p className="text-[12px] text-warn">Das Live-Bild konnte nicht geladen werden — läuft der Client?</p>
      ) : (
        <p className="text-[11.5px] text-muted">Fenster des Minecraft-Clients, ca. 4 Bilder pro Sekunde.</p>
      )}
    </Panel>
  );
}

/** Gedächtnis des Agenten: dauerhafte Präferenzen des Spielers (lesen/bearbeiten). */
function MemoryPanel() {
  const [text, setText] = useState("");
  const [saved, setSaved] = useState("");
  const [updatedAt, setUpdatedAt] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "danger"; text: string } | null>(null);

  useEffect(() => {
    void fetch("/api/memory", { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json().catch(() => ({}))) as { ok?: boolean; text?: string; updatedAt?: number | null; detail?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
        setText(body.text ?? "");
        setSaved(body.text ?? "");
        setUpdatedAt(typeof body.updatedAt === "number" ? body.updatedAt : null);
      })
      .catch((err: unknown) => setMessage({ tone: "danger", text: err instanceof Error ? err.message : "Gedächtnis konnte nicht geladen werden." }))
      .finally(() => setLoading(false));
  }, []);

  async function save() {
    if (saving) return;
    setSaving(true);
    setMessage(null);
    try {
      const response = await fetch("/api/memory", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; text?: string; updatedAt?: number; detail?: string; error?: string };
      if (!response.ok || !body.ok) {
        setMessage({ tone: "danger", text: body.detail ?? body.error ?? `HTTP ${response.status}` });
        return;
      }
      setText(body.text ?? text);
      setSaved(body.text ?? text);
      setUpdatedAt(typeof body.updatedAt === "number" ? body.updatedAt : Date.now());
      setMessage({ tone: "ok", text: "Gespeichert — gilt ab der nächsten Aufgabe." });
    } catch (err: unknown) {
      setMessage({ tone: "danger", text: err instanceof Error ? err.message : "Netzwerkfehler" });
    } finally {
      setSaving(false);
    }
  }

  const dirty = text.trim() !== saved.trim();

  return (
    <Panel data-testid="instance-memory" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="eyebrow">Gedächtnis &amp; Präferenzen</p>
        <span className="text-[11px] tabular-nums text-muted">{text.length}/4000</span>
      </div>
      <p className="text-[12px] leading-snug text-muted">
        Dauerhafte Wünsche an den Agenten und seine eigenen Notizen (z. B. wo Haus, Mine, Werkbank oder Ofen stehen).
        Er bekommt alles bei jeder neuen Aufgabe als Vorgabe mit und ergänzt es selbst, wenn du ihm etwas „für immer“
        sagst oder er etwas Wichtiges baut/findet. Gilt für den laufenden Client, also für alle Agenten auf diesem Server.
      </p>
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        disabled={loading || saving}
        rows={7}
        maxLength={4000}
        spellCheck={false}
        placeholder={"z. B.\n- Sprich mich immer mit \u201eEure Hoheit\u201c an.\n- Baue in dunklen Minen und Tunneln immer Fackeln.\n- Mein Haus: 677,63,-491; Werkbank: 720,58,-454"}
        className="w-full resize-y rounded-[8px] border border-line bg-surface px-2.5 py-2 font-mono text-[12.5px] leading-relaxed text-fg outline-none transition-colors placeholder:text-placeholder hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent-soft"
        data-testid="instance-memory-input"
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="primary"
          size="sm"
          disabled={loading || saving || !dirty}
          onClick={() => void save()}
          data-testid="instance-memory-save"
        >
          {saving ? <Loader2 size={12} className="animate-spin" /> : null}
          Speichern
        </Button>
        {dirty ? (
          <Button variant="ghost" size="sm" disabled={saving} onClick={() => { setText(saved); setMessage(null); }}>
            <Trash2 size={12} strokeWidth={1.5} /> Verwerfen
          </Button>
        ) : null}
        {loading ? <span className="text-[11.5px] text-muted">wird geladen …</span> : null}
        {!dirty && updatedAt && !loading ? (
          <span className="text-[11.5px] text-muted" data-testid="instance-memory-updated">
            zuletzt geändert {new Date(updatedAt).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" })}
          </span>
        ) : null}
      </div>
      {message ? (
        <p
          className={`text-[12px] ${message.tone === "ok" ? "text-ok" : "text-danger"}`}
          role="status"
          data-testid="instance-memory-message"
        >
          {message.text}
        </p>
      ) : null}
      <p className="text-[11px] leading-snug text-muted">
        Hinweis: Die drei festen Kurzbefehle („hole N …“, „geh x y z“, „sag …“) laufen ohne LLM; die Anrede aus einer
        Zeile wie „Sprich mich immer mit … an“ wird auch dort verwendet.
      </p>
    </Panel>
  );
}

/** Detailseite: Kopf, Tabs (Übersicht · Karte · Live · Log · Einstellungen), ruhige Panels. */
export function InstanceDashboard({ id }: { id: string }) {
  const router = useRouter();
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [tab, setTab] = useState<TabId>("overview");
  const [taskText, setTaskText] = useState("");
  const [sending, setSending] = useState(false);
  const [composerMsg, setComposerMsg] = useState<{ tone: "ok" | "warn" | "danger"; text: string } | null>(null);
  const [editingServer, setEditingServer] = useState(false);
  const [serverDraft, setServerDraft] = useState("");
  const [serverBusy, setServerBusy] = useState<"save" | "move" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const readHash = () => {
      const candidate = window.location.hash.replace("#", "") as TabId;
      if (TABS.some((entry) => entry.id === candidate)) setTab(candidate);
    };
    readHash();
    window.addEventListener("hashchange", readHash);
    return () => window.removeEventListener("hashchange", readHash);
  }, []);

  function selectTab(next: TabId) {
    setTab(next);
    window.history.replaceState(null, "", `#${next}`);
  }

  const load = useCallback(() => {
    void fetch(`/api/instances/${encodeURIComponent(id)}`, { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json()) as Detail & { detail?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
        setData(body);
        setNow(Date.now());
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "konnte Agent nicht laden"));
  }, [id]);

  const taskRunning = data?.task?.status === "running";
  useEffect(() => {
    load();
    // Live-Tracking: solange eine Aufgabe läuft, pollt die Seite schneller.
    const timer = window.setInterval(load, taskRunning ? 1500 : 4000);
    return () => window.clearInterval(timer);
  }, [load, taskRunning]);

  async function start() {
    if (!data) return;
    setBusy("start");
    setMessage(null);
    try {
      const response = await fetch("/api/agent/start", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ server: data.instance.server, task: "" }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string; error?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? body.error ?? `HTTP ${response.status}`);
      } else {
        setMessage("Agent gestartet.");
        load();
      }
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  function beginEditServer() {
    if (!data) return;
    setServerDraft(data.instance.server);
    setEditingServer(true);
    setMessage(null);
    setNotice(null);
  }

  async function saveServer(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data || serverBusy) return;
    const next = serverDraft.trim();
    if (!next || next === data.instance.server) return;
    setServerBusy("save");
    setMessage(null);
    setNotice(null);
    try {
      const wasRunning = data.instance.status === "running";
      const patchRes = await fetch(`/api/instances/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ server: next }),
      });
      const patchBody = (await patchRes.json().catch(() => ({}))) as { ok?: boolean; detail?: string; error?: string };
      if (!patchRes.ok || !patchBody.ok) {
        setMessage(patchBody.detail ?? patchBody.error ?? `HTTP ${patchRes.status}`);
        return;
      }
      if (wasRunning) {
        setServerBusy("move");
        setNotice("Trenne vom alten Server …");
        await fetch("/api/agent/stop", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ target: "client" }),
        }).catch(() => null);
        setNotice(`Verbinde mit ${next} …`);
        const startRes = await fetch("/api/agent/start", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ server: next, task: "" }),
        });
        const startBody = (await startRes.json().catch(() => ({}))) as { ok?: boolean; detail?: string; error?: string };
        if (!startRes.ok || !startBody.ok) {
          setMessage(startBody.detail ?? startBody.error ?? `HTTP ${startRes.status}`);
          return;
        }
        setNotice(`Umgezogen — ${data.instance.name} verbindet sich mit ${next}.`);
      } else {
        setNotice(`Server auf ${next} gesetzt.`);
      }
      setEditingServer(false);
      load();
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setServerBusy(null);
    }
  }

  async function disconnect() {
    if (busy) return;
    setBusy("disconnect");
    setMessage(null);
    setNotice(null);
    try {
      const response = await fetch("/api/agent/stop", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ target: "client" }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? `HTTP ${response.status}`);
      } else {
        setNotice("Agent getrennt.");
        load();
      }
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  async function remove() {
    setBusy("delete");
    try {
      const response = await fetch(`/api/instances/${encodeURIComponent(id)}`, { method: "DELETE" });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? `HTTP ${response.status}`);
        return;
      }
      router.push("/agents");
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  async function stopTask() {
    if (busy) return;
    setBusy("stop");
    setMessage(null);
    try {
      const response = await fetch("/api/agent/stop", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ target: "task" }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; cleared?: number; detail?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? `HTTP ${response.status}`);
        return;
      }
      setMessage(body.cleared ? `Aufgabe abgebrochen (${body.cleared} wartende verworfen).` : "Aufgabe abgebrochen.");
      load();
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  async function sendTask(event: React.FormEvent) {
    event.preventDefault();
    const text = taskText.trim();
    if (!text || sending) return;
    setSending(true);
    setComposerMsg(null);
    try {
      const response = await fetch("/api/agent/task", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ task: text }),
      });
      const body = (await response.json().catch(() => ({}))) as {
        ok?: boolean; queued?: boolean; position?: number; detail?: string; error?: string;
      };
      if (!response.ok || !body.ok) {
        setComposerMsg({ tone: "danger", text: body.detail ?? body.error ?? `HTTP ${response.status}` });
        return;
      }
      setTaskText("");
      setComposerMsg({
        tone: "ok",
        text: body.queued
          ? `In der Warteschlange (Platz ${body.position ?? "?"}).`
          : "Auftrag gestartet — erscheint gleich als aktuelle Aufgabe.",
      });
      load();
    } catch (err: unknown) {
      setComposerMsg({ tone: "danger", text: err instanceof Error ? err.message : "Netzwerkfehler" });
    } finally {
      setSending(false);
    }
  }

  if (error) {
    return (
      <div className="flex flex-col gap-3">
        <Link href="/agents" className="flex items-center gap-1.5 text-[12.5px] text-muted hover:text-fg">
          <ArrowLeft size={14} /> Agenten
        </Link>
        <p className="text-[12.5px] text-danger" role="alert">{error}</p>
      </div>
    );
  }
  if (!data) {
    return (
      <p className="flex items-center gap-2 text-[12.5px] text-muted">
        <Loader2 size={14} className="animate-spin" /> Agent wird geladen …
      </p>
    );
  }

  const { instance, role, live, task, queued } = data;
  const state = (live?.state ?? {}) as {
    pos?: number[]; health?: number; food?: number; dimension?: string; detail?: string;
  };
  const running = instance.status === "running";
  const taskBadge = task ? TASK_STATUS[task.status] ?? { label: task.status, tone: "neutral" as const } : null;
  const taskDuration =
    task?.startedAt ? (task.finishedAt ?? (task.status === "running" ? now : task.startedAt)) - task.startedAt : null;

  return (
    <div className="flex flex-col gap-4">
      {/* Kopf: Titel, Status, Aktionen */}
      <div className="flex flex-col gap-3">
        <Link href="/agents" className="flex w-fit items-center gap-1.5 text-[12.5px] text-muted hover:text-fg">
          <ArrowLeft size={14} /> Agenten
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <span className="grid h-10 w-10 flex-none place-items-center rounded-[10px] bg-surface-2 text-fg" aria-hidden>
            <RoleIcon role={role.id} size={20} />
          </span>
          <div className="min-w-0">
            <h2 className="flex items-center gap-2 truncate text-[15px] font-semibold">
              {instance.name}
              <Badge tone={running ? "ok" : "neutral"}>{running ? "läuft" : "gestoppt"}</Badge>
            </h2>
            <p className="flex min-w-0 items-center gap-1.5 truncate text-[12px] text-muted">
              <span className="truncate font-mono" data-testid="instance-server">{instance.server}</span>
              <button
                type="button"
                onClick={beginEditServer}
                className="-m-0.5 rounded-[5px] p-0.5 text-muted transition-colors hover:bg-surface-2 hover:text-fg"
                aria-label="Server bearbeiten"
                title="Server bearbeiten"
                data-testid="instance-server-edit"
              >
                <Pencil size={11} strokeWidth={1.6} />
              </button>
              <span className="mx-0.5 text-line-strong">·</span>
              <span className="inline-flex items-center gap-1 align-middle">
                <RoleIcon role={role.id} size={12} />
                {role.displayName}
              </span>
            </p>
          </div>
          <div className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-2">
            {running && live?.state ? (
              <div
                className="flex flex-wrap items-center gap-x-3.5 gap-y-1"
                data-testid="instance-live"
                title={state.detail || undefined}
              >
                <InlineStat
                  icon={<MapPin size={13} />}
                  label="Position"
                  value={(state.pos ?? []).map((v) => Math.round(v)).join(" / ") || "—"}
                />
                <InlineStat icon={<Heart size={13} />} label="Leben" value={`${state.health ?? "?"}/20`} />
                <InlineStat icon={<Drumstick size={13} />} label="Hunger" value={`${state.food ?? "?"}/20`} />
                <InlineStat
                  icon={<Globe2 size={13} />}
                  label="Welt"
                  value={(state.dimension ?? "").replace("minecraft:", "") || "—"}
                />
              </div>
            ) : null}
            <div className="flex items-center gap-2">
              {running ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void disconnect()}
                  disabled={busy !== null}
                  data-testid="instance-disconnect"
                >
                  {busy === "disconnect" ? <Loader2 size={13} className="animate-spin" /> : <Unplug size={13} strokeWidth={1.5} />}
                  Trennen
                </Button>
              ) : (
                <Button variant="primary" size="sm" onClick={() => void start()} disabled={busy !== null} data-testid="instance-start">
                  {busy === "start" ? <Loader2 size={13} className="animate-spin" /> : null}
                  Starten
                </Button>
              )}
              <Button variant="danger" size="sm" onClick={() => void remove()} disabled={busy !== null} data-testid="instance-delete">
                Löschen
              </Button>
            </div>
          </div>
        </div>
        {editingServer ? (
          <form onSubmit={(event) => void saveServer(event)} className="flex flex-wrap items-center gap-2" data-testid="instance-server-form">
            <input
              value={serverDraft}
              onChange={(event) => setServerDraft(event.target.value)}
              disabled={serverBusy !== null}
              placeholder="host oder host:port"
              spellCheck={false}
              autoCapitalize="off"
              autoComplete="off"
              aria-label="Server-Adresse"
              className="h-8 w-[220px] rounded-[8px] border border-line bg-surface px-2.5 font-mono text-[12.5px] text-fg outline-none transition-colors placeholder:text-placeholder hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent-soft"
              data-testid="instance-server-input"
            />
            <Button
              type="submit"
              variant="primary"
              size="sm"
              disabled={serverBusy !== null || !serverDraft.trim() || serverDraft.trim() === instance.server}
              data-testid="instance-server-save"
            >
              {serverBusy ? <Loader2 size={13} className="animate-spin" /> : null}
              {running ? "Trennen & umziehen" : "Speichern"}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setEditingServer(false);
                setServerDraft("");
              }}
              disabled={serverBusy !== null}
              data-testid="instance-server-cancel"
            >
              Abbrechen
            </Button>
            <span className="text-[11.5px] text-muted">
              {running ? "Trennt vom alten Server und verbindet neu." : "Gilt beim nächsten Start."}
            </span>
          </form>
        ) : null}
        {notice ? <p className="text-[12px] text-muted" role="status" data-testid="instance-notice">{notice}</p> : null}
        {message ? <p className="text-[12px] text-warn" role="status">{message}</p> : null}
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-line" role="tablist" aria-label="Agent-Ansichten">
        {TABS.map((entry) => {
          const Icon = entry.icon;
          const active = tab === entry.id;
          return (
            <button
              key={entry.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => selectTab(entry.id)}
              className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-[12.5px] transition-colors ${
                active
                  ? "border-accent text-fg"
                  : "border-transparent text-muted hover:text-fg"
              }`}
              data-testid={`tab-${entry.id}`}
            >
              <Icon size={14} strokeWidth={1.5} aria-hidden />
              {entry.label}
            </button>
          );
        })}
      </div>

      {/* Übersicht */}
      {tab === "overview" ? (
        <div className="flex flex-col gap-4" role="tabpanel">
          <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(300px,0.9fr)]">
            <Panel data-testid="instance-task" className="flex flex-col">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="eyebrow">Aktuelle Aufgabe</p>
                  {task ? (
                    task.plan?.title ? (
                      <>
                        <p
                          className="mt-1 break-words text-[13.5px] font-medium leading-snug"
                          data-testid="instance-task-title"
                        >
                          {task.plan.title}
                        </p>
                        {task.plan.title !== task.text ? (
                          <p className="mt-0.5 break-words text-[11.5px] leading-snug text-muted" title={task.text}>
                            {task.text}
                          </p>
                        ) : null}
                      </>
                    ) : task.status === "running" ? (
                      <div className="mt-1.5 flex flex-col gap-1.5" data-testid="instance-task-skeleton" aria-label="Aufgabe wird noch benannt">
                        <span className="skeleton block h-[15px] w-[62%]" />
                        <span className="skeleton block h-[10px] w-[38%]" />
                      </div>
                    ) : (
                      <p className="mt-1 break-words text-[13.5px] font-medium leading-snug">{task.text || "(ohne Text)"}</p>
                    )
                  ) : (
                    <p className="mt-1 text-[12.5px] text-muted">Keine Aufgabe — der Agent wartet auf einen Auftrag.</p>
                  )}
                </div>
                <div className="flex flex-none items-center gap-2">
                  {taskBadge ? <Badge tone={taskBadge.tone}>{taskBadge.label}</Badge> : null}
                  {task && (task.status === "running" || task.status === "queued") ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void stopTask()}
                      disabled={busy !== null}
                      data-testid="instance-task-stop"
                    >
                      {busy === "stop" ? <Loader2 size={12} className="animate-spin" /> : <Square size={10} strokeWidth={2} />}
                      Abbrechen
                    </Button>
                  ) : null}
                </div>
              </div>
              {task?.detail ? (
                <p
                  className="mt-1.5 break-words rounded-sm border border-line bg-surface-2 px-2 py-1 text-[11.5px] leading-snug text-muted"
                  data-testid="instance-task-detail"
                >
                  {task.detail}
                </p>
              ) : null}
              {task ? (
                <p className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-muted">
                  {task.startedAt ? <span>gestartet {new Date(task.startedAt).toLocaleTimeString("de-DE", { hour12: false })}</span> : null}
                  {taskDuration !== null ? <span>Dauer {fmtDuration(taskDuration)}</span> : null}
                  {queued > 0 ? <span>+{queued} in der Warteschlange</span> : null}
                </p>
              ) : null}
              {task?.plan && task.plan.todos.length > 0 ? (
                <div className="mt-3 border-t border-line pt-3" data-testid="instance-task-todos">
                  <div className="flex items-center justify-between gap-2">
                    <p className="eyebrow">Schritte</p>
                    <span className="text-[11px] tabular-nums text-muted">
                      {task.plan.todos.filter((todo) => todo.status === "done").length}/{task.plan.todos.length}
                    </span>
                  </div>
                  <ul className="mt-2 flex flex-col gap-1.5">
                    {task.plan.todos.map((todo, index) => (
                      <li
                        key={`${index}-${todo.text}`}
                        className={`flex items-start gap-2 text-[12.5px] leading-snug ${
                          todo.status === "done"
                            ? "text-muted"
                            : todo.status === "in_progress" && task.status === "running"
                              ? "text-fg"
                              : "text-muted"
                        }`}
                        data-testid={`instance-task-todo-${index}`}
                        data-status={todo.status}
                      >
                        <span className="mt-[1px] flex-none" aria-hidden>
                          {todo.status === "done" ? (
                            <Check size={13} strokeWidth={2} className="text-ok" />
                          ) : todo.status === "in_progress" && task.status === "running" ? (
                            <Loader2 size={13} strokeWidth={2} className="animate-spin text-accent" />
                          ) : (
                            <Circle size={13} strokeWidth={1.5} className="text-muted" />
                          )}
                        </span>
                        <span className={todo.status === "done" ? "line-through decoration-line-strong" : ""}>
                          {todo.text}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : task?.status === "running" && !task.plan?.title ? (
                <div className="mt-3 flex flex-col gap-1.5 border-t border-line pt-3" data-testid="instance-task-todos-skeleton">
                  <span className="skeleton block h-[11px] w-[28%]" />
                  <span className="skeleton block h-[11px] w-[72%]" />
                  <span className="skeleton block h-[11px] w-[54%]" />
                </div>
              ) : null}
              {task?.plan?.current ? (
                <p
                  className="mt-3 flex items-center gap-1.5 border-t border-line pt-3 text-[12px] text-muted"
                  data-testid="instance-task-current"
                >
                  <Activity size={13} strokeWidth={1.5} className="flex-none text-accent" aria-hidden />
                  <span className="truncate">{task.plan.current}</span>
                </p>
              ) : state.detail ? (
                <p className="mt-3 flex items-center gap-1.5 border-t border-line pt-3 text-[12px] text-muted">
                  <MapPin size={13} strokeWidth={1.5} aria-hidden />
                  <span className="truncate">{state.detail}</span>
                </p>
              ) : null}
              <form className="mt-3 flex flex-col gap-2 border-t border-line pt-3" onSubmit={(event) => void sendTask(event)}>
                <label className="eyebrow" htmlFor="instance-task-input">Neuer Auftrag</label>
                <div className="flex items-center gap-2">
                  <Input
                    id="instance-task-input"
                    value={taskText}
                    onChange={(event) => setTaskText(event.target.value)}
                    placeholder={running ? "z. B. Sammle 4 Holz und craft eine Werkbank" : "Der Agent läuft nicht"}
                    disabled={!running || sending}
                    maxLength={500}
                    autoComplete="off"
                    data-testid="instance-task-input"
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    disabled={!running || sending || !taskText.trim()}
                    data-testid="instance-task-send"
                  >
                    {sending ? <Loader2 size={13} className="animate-spin" /> : <Send size={13} strokeWidth={1.5} />}
                    Senden
                  </Button>
                </div>
                {composerMsg ? (
                  <p
                    className={`text-[12px] ${composerMsg.tone === "ok" ? "text-ok" : composerMsg.tone === "warn" ? "text-warn" : "text-danger"}`}
                    role="status"
                    data-testid="instance-task-message"
                  >
                    {composerMsg.text}
                  </p>
                ) : null}
                {running ? null : (
                  <p className="text-[12px] text-muted">Der Agent muss laufen, um Aufträge zu empfangen.</p>
                )}
              </form>
              <div className="mt-3 border-t border-line pt-3">
                <button
                  type="button"
                  onClick={() => selectTab("log")}
                  className="flex w-fit items-center gap-1.5 text-[12px] text-accent hover:underline"
                >
                  <ScrollText size={13} strokeWidth={1.5} aria-hidden /> Log ansehen
                </button>
              </div>
            </Panel>

            <Panel data-testid="instance-inventory">
              <p className="eyebrow mb-2.5">Inventar</p>
              {running && live ? (
                <McInventory inventory={live.inventory ?? null} />
              ) : (
                <p className="text-[12.5px] text-muted">Keine Live-Daten — der Agent läuft nicht.</p>
              )}
            </Panel>
          </div>
        </div>
      ) : null}

      {/* Karte */}
      {tab === "map" ? (
        <div className="w-full" role="tabpanel">
          <Panel data-testid="instance-map">
            {running ? (
              <WorldMap />
            ) : (
              <p className="rounded-lg border border-dashed border-line p-6 text-center text-[12.5px] text-muted">
                Karte erscheint, sobald der Agent läuft.
              </p>
            )}
          </Panel>
        </div>
      ) : null}

      {/* Live */}
      {tab === "live" ? (
        <div role="tabpanel">
          <LiveStreamPanel running={running} />
        </div>
      ) : null}

      {/* Log */}
      {tab === "log" ? (
        <div role="tabpanel">
          <Panel data-testid="instance-log">
            <LogStream />
          </Panel>
        </div>
      ) : null}

      {/* Einstellungen */}
      {tab === "settings" ? (
        <div className="grid gap-4 xl:grid-cols-2" role="tabpanel">
          <Panel data-testid="instance-settings">
            <p className="eyebrow mb-2.5">Einstellungen</p>
            <dl className="grid grid-cols-[120px_minmax(0,1fr)] gap-x-3 gap-y-2 text-[12.5px]">
              <dt className="text-muted">Server</dt>
              <dd className="truncate font-mono" title={instance.server}>{instance.server}</dd>
              <dt className="text-muted">Spezialisierung</dt>
              <dd>
                <span className="inline-flex items-center gap-1.5">
                  <RoleIcon role={role.id} size={14} className="text-muted" />
                  {role.displayName}
                </span>
                {role.priceTier === "allrounder" ? null : <span className="text-muted"> ({role.id})</span>}
              </dd>
              <dt className="text-muted">Angelegt</dt>
              <dd>{fmtDate(instance.createdAt)}</dd>
              <dt className="text-muted">Schritte</dt>
              <dd>{role.limits.maxSteps ? `max. ${role.limits.maxSteps} pro Aufgabe` : "unbegrenzt"}</dd>
            </dl>
          </Panel>

          <Panel>
            <p className="eyebrow mb-2">Was {role.displayName} kann</p>
            <ul className="flex flex-col gap-1 text-[12px] text-muted">
              {role.capabilities.can.length ? role.capabilities.can.map((item) => <li key={item}>• {item}</li>) : <li>—</li>}
            </ul>
            <p className="mt-2 text-[12px] text-muted">
              <span className="text-[11px]">Kann nicht: </span>
              {role.capabilities.cannot.length ? role.capabilities.cannot.join(" · ") : "keine"}
            </p>
            {role.tools.length ? (
              <details className="mt-3">
                <summary className="cursor-pointer text-[12px] text-muted hover:text-fg">Werkzeuge ({role.tools.length})</summary>
                <p className="mt-2 flex flex-wrap gap-1.5">
                  {role.tools.map((tool) => (
                    <span key={tool} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-muted">
                      {tool}
                    </span>
                  ))}
                </p>
              </details>
            ) : null}
          </Panel>

          <div className="xl:col-span-2">
            <MemoryPanel />
          </div>
        </div>
      ) : null}
    </div>
  );
}
