import { connection } from "next/server";

import { throttle } from "@/lib/guard";
import { configured, pollDeviceLogin, pollLatest, retryWithSavedMsToken, savedAccount, startDeviceLogin } from "@/lib/msauth";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/** Startet den Microsoft-Device-Code-Login (CON-1, ersetzt RCON). */
export async function POST(request: Request) {
  const limited = throttle(request, "auth", { route: "/api/agent/login", action: "login" });
  if (limited) return limited;
  await connection();
  if (!configured()) {
    return noStore(
      {
        ok: false,
        error: "ms_not_configured",
        detail:
          "Microsoft-Login ist noch nicht eingerichtet: MS_CLIENT_ID fehlt. " +
          "Azure-Portal → App-Registrierung → öffentlicher Client, Device-Code-Flow erlauben, " +
          "Client-ID in ~/.secrets/aibrain-web.env als MS_CLIENT_ID eintragen.",
      },
      503,
    );
  }
  try {
    const start = await startDeviceLogin();
    return noStore({ ok: true, ...start });
  } catch (error) {
    return noStore({ ok: false, error: "ms_start_failed", detail: String(error) }, 502);
  }
}

/** Fragt den Status des Logins ab (ein Poll pro Aufruf). */
export async function GET(request: Request) {
  await connection();
  if (new URL(request.url).searchParams.get("retry") === "1") {
    try {
      const result = await retryWithSavedMsToken();
      return noStore(result, result.ok ? 200 : 502);
    } catch (error) {
      return noStore({ ok: false, detail: String(error) }, 502);
    }
  }
  const id = new URL(request.url).searchParams.get("id") ?? "";
  if (!id) {
    const account = savedAccount();
    return noStore({ ok: true, account });
  }
  if (id === "latest") {
    if (!configured()) return noStore({ ok: false, error: "ms_not_configured" }, 503);
    const result = await pollLatest();
    if (result.state === "done") {
      return noStore({ ok: true, state: "done", account: { name: result.profile.name, uuid: result.profile.uuid } });
    }
    return noStore({ ok: true, state: result.state, detail: result.state === "error" ? result.detail : null });
  }
  if (!configured()) {
    return noStore({ ok: false, error: "ms_not_configured" }, 503);
  }
  const result = await pollDeviceLogin(id);
  if (result.state === "done") {
    return noStore({
      ok: true,
      state: "done",
      account: { name: result.profile.name, uuid: result.profile.uuid },
    });
  }
  return noStore({ ok: true, state: result.state, detail: result.state === "error" ? result.detail : null });
}
