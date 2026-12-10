import { connection } from "next/server";

import { throttle } from "@/lib/guard";
import { importLauncherJson } from "@/lib/launcher-import";

/**
 * Importiert einen Launcher-Account (Prism/MultiMC/offizieller Launcher).
 * Body: { text: "<Inhalt der accounts.json>" } — max. 200 KB.
 */
export async function POST(request: Request) {
  const limited = throttle(request, "auth", { route: "/api/agent/import", action: "import" });
  if (limited) return limited;
  await connection();
  const body = (await request.json().catch(() => ({}))) as { text?: string };
  const text = (body.text ?? "").trim();
  if (!text) {
    return Response.json({ ok: false, error: "no_file", detail: "Datei-Inhalt fehlt." }, { status: 400 });
  }
  if (text.length > 200_000) {
    return Response.json({ ok: false, error: "too_large", detail: "Datei ist zu groß." }, { status: 413 });
  }
  try {
    const profile = await importLauncherJson(text);
    return Response.json({ ok: true, account: profile });
  } catch (error) {
    return Response.json(
      { ok: false, error: "import_failed", detail: error instanceof Error ? error.message : String(error) },
      { status: 400 },
    );
  }
}
