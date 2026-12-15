import { connection } from "next/server";
import { createRequire } from "node:module";

/**
 * Item-Icon aus den offiziellen Texturen (PrismarineJS/minecraft-assets):
 * 16×16-PNG als data-URL im Paket, hier als Bild ausgeliefert und lange
 * cachebar. Unbekannte IDs → 404; die Oberfläche zeigt dann einen Platzhalter.
 */

const require = createRequire(import.meta.url);

type Assets = { textureContent: Record<string, { texture?: string } | undefined> };

let cache: Assets | null = null;

function assets(): Assets {
  if (!cache) {
    const factory = require("minecraft-assets") as (version: string) => Assets;
    cache = factory(process.env.AIBRAIN_ASSETS_VERSION ?? "26.1");
  }
  return cache;
}

type Context = { params: Promise<{ name: string }> };

export async function GET(request: Request, { params }: Context) {
  await connection();
  const { name } = await params;
  const clean = name.replace(/^minecraft:/, "").toLowerCase();
  if (!/^[a-z0-9_]+$/.test(clean)) return new Response("bad name", { status: 400 });

  const texture = assets().textureContent[clean]?.texture;
  if (!texture || !texture.startsWith("data:image/png;base64,")) {
    return new Response("not found", { status: 404, headers: { "cache-control": "public, max-age=600" } });
  }
  const buffer = Buffer.from(texture.slice("data:image/png;base64,".length), "base64");
  return new Response(new Uint8Array(buffer), {
    status: 200,
    headers: { "content-type": "image/png", "cache-control": "public, max-age=86400, immutable" },
  });
}
