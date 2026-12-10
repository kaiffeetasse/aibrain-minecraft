import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync, chmodSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

import { connection } from "next/server";

import { accountToken, refreshAccount, savedAccount } from "@/lib/msauth";

type Body = { server?: string; task?: string };

const ROOT = resolve(process.cwd(), "..");

/**
 * Startet den Client-Agenten für einen Server (CON-3). Kein RCON, keine Mod:
 * der Agent läuft als echter Minecraft-Client und verbindet sich wie ein Spieler.
 */
export async function POST(request: Request) {
  await connection();
  const body = (await request.json().catch(() => ({}))) as Body;
  const server = (body.server ?? "").trim();
  if (!server) {
    return Response.json({ ok: false, error: "server_required" }, { status: 400 });
  }
  const account = savedAccount();
  if (!account) {
    return Response.json({ ok: false, error: "login_required" }, { status: 401 });
  }
  const token = accountToken(account.name) ?? (await refreshAccount(account.name))?.accessToken ?? null;
  if (!token) {
    return Response.json(
      { ok: false, error: "token_expired", detail: "Bitte erneut mit Microsoft anmelden." },
      { status: 401 },
    );
  }

  const dir = mkdtempSync(join(tmpdir(), "blockmate-"));
  const file = join(dir, "account.json");
  writeFileSync(file, JSON.stringify({ name: account.name, uuid: account.uuid, access_token: token }), {
    mode: 0o600,
  });
  chmodSync(file, 0o600);

  const child = spawn(
    "python3",
    [
      join(ROOT, "scripts/launch_fabric.py"),
      "--root",
      "connector",
      "--server",
      server,
      "--username",
      account.name,
      "--account-file",
      file,
    ],
    { cwd: ROOT, detached: true, stdio: "ignore" },
  );
  child.unref();

  return Response.json({ ok: true, pid: child.pid, account: account.name, server });
}
