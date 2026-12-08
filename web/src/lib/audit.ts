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
  /** `session.create` | `session.create_denied` | `session.stop` | `session.task` | `session.task_denied` */
  action: string;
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

/** No secrets, no absolute paths: what the console saw when it refused. */
export function denialDetail(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const ip = forwarded.split(",")[0]?.trim() || request.headers.get("x-real-ip") || "local";
  return ip;
}
