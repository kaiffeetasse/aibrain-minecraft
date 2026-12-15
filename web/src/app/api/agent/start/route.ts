import { execFileSync, spawn } from "node:child_process";
import { chmodSync, mkdirSync, mkdtempSync, openSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { connection } from "next/server";

import { ClientRun, clearRun, dataDir, killGroup, pidAlive, readRun, repoRoot, startTaskProcess, writeRun } from "@/lib/agent-run";
import { appendAudit, shortIp } from "@/lib/audit";
import { pickFreePort } from "@/lib/client-port";
import { parseEntryAddress } from "@/lib/entry";
import { guard } from "@/lib/guard";
import { clientIp } from "@/lib/ratelimit";
import { accountToken, refreshAccount, savedAccount } from "@/lib/msauth";

type Body = { server?: string; task?: string };

/** Port der lokalen Client-API; muss zu `ConnectorClient.PORT` und den Skripten passen. */
const CLIENT_SERVICE = "aibrain-client.service";
const CLIENT_SERVER = "mc.kai.gg";
const CLIENT_ACCOUNT = "SuperAnii";
const CLIENT_PORT = Number(process.env.AIBRAIN_CLIENT_PORT ?? 18799);

/**
 * Startet den Client-Agenten für einen Server (CON-3). Kein RCON, keine Mod:
 * der Agent läuft als echter Minecraft-Client und verbindet sich wie ein Spieler.
 */
export async function POST(request: Request) {
  const denied = guard(request, "task", { route: "/api/agent/start", action: "agent.start", audit: true });
  if (denied) return denied;
  await connection();

  const body = (await request.json().catch(() => ({}))) as Body;
  const parsed = parseEntryAddress((body.server ?? "").trim());
  if (!parsed.ok) {
    return Response.json({ ok: false, error: parsed.error, detail: "Die Adresse sieht nicht richtig aus." }, { status: 400 });
  }
  const task = (body.task ?? "").replace(/\s+/g, " ").trim().slice(0, 500);

  const account = savedAccount();
  if (!account) {
    return Response.json(
      { ok: false, error: "login_required", detail: "Bitte zuerst mit Microsoft anmelden — der Agent spielt als echter Spieler." },
      { status: 401 },
    );
  }
  // Kein gültiger Microsoft-Token? Dann startet der Client offline (wie der
  // Dienst im Offline-Modus) — das klappt nur auf Servern mit online-mode=false.
  // Online verweigert der Server den Login; das steht dann im Client-Log.
  const token = accountToken(account.name) ?? (await refreshAccount(account.name))?.accessToken ?? null;

  // Ein Client pro Web-Prozess: ein alter Lauf (auch ein hängender) wird beendet —
  // außer es ist der Dienst-Client (`aibrain-client.service`): den hält systemd,
  // ein Kill auf seine MainPID startet ihn nur neu (Known Issue 31).
  const previous = readRun();
  const previousIsService =
    previous?.mode === "service" ||
    (previous?.mode === undefined && previous?.server === CLIENT_SERVER && previous?.account === CLIENT_ACCOUNT);
  const previousTask = previous?.task?.pid;
  if (typeof previousTask === "number" && pidAlive(previousTask)) {
    killGroup(previousTask);
    appendAudit({
      actor: "operator",
      action: "agent.task",
      route: "/api/agent/start",
      outcome: "ok",
      status: 200,
      target: "vorherige Aufgabe beendet",
      ip: shortIp(clientIp(request)),
    });
  }
  if (previous && !previousIsService && pidAlive(previous.pid)) {
    killGroup(previous.pid);
    for (let waited = 0; waited < 20 && pidAlive(previous.pid); waited += 1) {
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (pidAlive(previous.pid)) killGroup(previous.pid, "SIGKILL");
  }
  clearRun();

  let accountFile = "";
  if (token) {
    const dir = mkdtempSync(join(tmpdir(), "blockmate-"));
    accountFile = join(dir, "account.json");
    writeFileSync(accountFile, JSON.stringify({ name: account.name, uuid: account.uuid, access_token: token }), { mode: 0o600 });
    chmodSync(accountFile, 0o600);
  }

  mkdirSync(dataDir(), { recursive: true, mode: 0o700 });
  // Ein Account = ein Client. Der Client läuft als eigener Dienst, damit ein
  // Web-Deploy ihn nicht mitreißt und der Wachhund ihn neu starten kann.
  let pid = 0;
  let port = CLIENT_PORT;
  let mode: ClientRun["mode"] = "spawn";
  if (parsed.value.address === CLIENT_SERVER && account.name === CLIENT_ACCOUNT) {
    mode = "service";
    // reset-failed zuerst: nach einem haengenden auto-restart verweigert
    // systemd sonst den naechsten Start (2026-12-10 live erlebt).
    try {
      execFileSync("sudo", ["-n", "systemctl", "reset-failed", CLIENT_SERVICE], { stdio: "ignore" });
    } catch {
      // kein failed-State vorhanden — egal
    }
    execFileSync("sudo", ["-n", "systemctl", "restart", CLIENT_SERVICE], { stdio: "ignore" });
    for (let attempt = 0; attempt < 10; attempt++) {
      const value = Number(
        execFileSync("systemctl", ["show", "-p", "MainPID", "--value", CLIENT_SERVICE], { encoding: "utf8" }).trim(),
      );
      if (value > 0) {
        pid = value;
        break;
      }
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  } else {
    // Der Dienst behält 18799; ein Spawn nimmt den ersten freien Port darüber,
    // sonst stirbt der zweite Client beim Binden (Known Issue 31).
    port = await pickFreePort(CLIENT_PORT);
    const logFd = openSync(join(dataDir(), "client.log"), "a");
    const child = spawn(
      "python3",
      [
        join(repoRoot(), "scripts/launch_fabric.py"),
        "--root", join(repoRoot(), "connector"),
        "--server", parsed.value.address,
        "--username", account.name,
        ...(accountFile ? ["--account-file", accountFile] : []),
        "--port", String(port),
      ],
      { cwd: repoRoot(), detached: true, stdio: ["ignore", logFd, logFd] },
    );
    child.unref();
    pid = child.pid ?? 0;
  }

  const run: ClientRun = {
    pid,
    server: parsed.value.address,
    port,
    mode,
    account: account.name,
    startedAt: Date.now(),
    task: task ? { text: task, status: "queued", firstLine: 0 } : null,
  };
  writeRun(run);
  // Die Aufgabe startet sofort und wartet selbst auf `PLAY` — ein geschlossener
  // Browser-Tab darf sie nicht aufhalten (2026-12-10: „hole 3 sand" blieb
  // „queued", weil nur die offene Seite den Start auslöste).
  if (task) startTaskProcess(run, task);

  appendAudit({
    actor: "operator",
    action: "agent.start",
    route: "/api/agent/start",
    outcome: "ok",
    status: 200,
    target: `${parsed.value.address} als ${account.name}`,
    ip: shortIp(clientIp(request)),
    detail: task || undefined,
  });

  return Response.json({ ok: true, run: readRun() ?? run, account: account.name, server: parsed.value.address });
}

