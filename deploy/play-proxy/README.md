# play-proxy (Traefik → HTPC-Konsole)

Läuft auf `pils` (`/home/server/play-proxy`), Container `play-proxy`, im externen
Traefik-Netz `web`. Beide Hosts zeigen auf dieselbe Konsole auf dem HTPC
(`http://100.68.37.7:3101` über Tailscale):

- `https://aibrain.kai.gg` (primär)
- `https://play.kai.gg` (Alias)

Das `nginx.conf` auf dem Server setzt zusätzlich den Header `x-aibrain-token`
(aus `~/.secrets/aibrain-web.env` des HTPC) — der Token steht **nicht** im Repo.
Ohne diesen Header antwortet `/api/*` mit 401/503.

Achtung: Es gibt bewusst **keine** Basic-Auth mehr (Inhaber-Entscheidung
2026-12-08). Wer die URL kennt, kann den Bot über die feste Kommandoliste
steuern. Wer das einschränken will: Traefik-Middleware `ipAllowList` oder
Zugriff nur über Tailscale.
