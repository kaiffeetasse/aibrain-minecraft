import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";

/**
 * Append-only audit trail (WEB-2 / WEB-5).
 *
 * One JSON object per line under `AIBRAIN_DATA_DIR/audit.jsonl`, mode 0600.
 * The web console has exactly one shared operator token, so the trail records
 * that an action came *through the console* and which token gate allowed it —
 * not a human identity. Real identities arrive with WEB-5 (per-user auth).
 *
 * Never secrets: host, username, session id, coordinates and error codes are
 * enough to reconstruct what happened; tokens and RCON passwords are not.
 */

export function dataDir(): string {
  const configured = process.env.AIBRAIN_DATA_DIR?.trim();
  return configured ? path.resolve(configured) : path.join(process.cwd(), "data");
}

export function auditFile(): string {
  return path.join(dataDir(), "audit.jsonl");
}

export type AuditEntry = {
  at: string;
  actor: string;
  /** `session.create` | `session.create_denied` | `session.stop` | `session.task` | `session.task_denied` | `command` … */
  action: string;
  /** WEB-5: which handler answered: `/api/command`, `/api/session`, … */
  route?: string;
  /** `ok` | `denied` | `error` | `rate_limited` */
  outcome?: string;
  status?: number;
  /** Short description of the attempt, already redacted (≤ 200 chars). */
  target?: string;
  /** IP shortened to /24 (v4) or /48 (v6) — GDPR-friendly, still groups bursts. */
  ip?: string;
  [key: string]: unknown;
};

/**
 * Append one line. Audit failures must not take the console down, but they
 * must be visible: `console.error` keeps them in the journal, and the caller
 * response stays intact. A broken audit path therefore shows up in ops, not as
 * a 500 for the player.
 */
export function appendAudit(entry: Omit<AuditEntry, "at"> & { at?: string }): void {
  const line = `${JSON.stringify({ at: entry.at ?? new Date().toISOString(), ...entry })}\n`;
  try {
    mkdirSync(dataDir(), { recursive: true });
    appendFileSync(auditFile(), line, { mode: 0o600 });
  } catch (error) {
    console.error(`[audit] cannot append to ${auditFile()}: ${String(error)}`);
  }
}

/** IPv4 → /24, IPv6 → /48. Anything unparsable becomes `local`. */
export function shortIp(ip: string): string {
  const value = ip.trim();
  if (!value) return "local";
  if (value.includes(":")) {
    const groups = value.split(":").filter(Boolean);
    if (groups.length < 3) return "local";
    return `${groups.slice(0, 3).join(":")}::/48`;
  }
  const parts = value.split(".");
  if (parts.length !== 4 || parts.some((part) => !/^\d{1,3}$/.test(part))) return "local";
  return `${parts[0]}.${parts[1]}.${parts[2]}.0/24`;
}

/**
 * Never write a secret into the trail, even if a caller smuggled one into a
 * command or a task text. Known env secrets are replaced verbatim; anything
 * that still looks like a 32+ char hex token is masked as well.
 */
export function redact(text: string, max = 200): string {
  let value = text;
  for (const name of ["AIBRAIN_WEB_TOKEN", "AIBRAIN_WEB_VIEW_TOKEN", "AIBRAIN_RCON_PASSWORD", "AIBRAIN_MANAGER_TOKEN"]) {
    const secret = (process.env[name] ?? "").trim();
    if (secret.length >= 8) value = value.split(secret).join("***");
  }
  value = value.replace(/\b[0-9a-fA-F]{32,}\b/g, "***");
  return value.length > max ? `${value.slice(0, max)}…` : value;
}

/** No secrets, no absolute paths: what the console saw when it refused. */
export function denialDetail(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const ip = forwarded.split(",")[0]?.trim() || request.headers.get("x-real-ip") || "local";
  return ip;
}
