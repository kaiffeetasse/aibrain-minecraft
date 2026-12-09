import {
  closeSync,
  mkdirSync,
  openSync,
  readFileSync,
  renameSync,
  statSync,
  unlinkSync,
  writeFileSync,
  appendFileSync,
} from "node:fs";
import path from "node:path";

import { appendAudit as appendAuditLine, dataDir } from "./audit";
import { type Tier, isTier } from "./tiers";

/**
 * Accounts and entitlements (BIZ-1).
 *
 * The store is a small JSON file next to the web app (`AIBRAIN_DATA_DIR`,
 * default `./data`). It is deliberately not a network database: one console
 * instance owns it, every mutation happens inside `mutateAccount()` under an
 * exclusive lock file, and writes go through a temp file + rename so a crash
 * can never leave half a quota on disk.
 */
export type Account = {
  id: string;
  tier: Tier;
  /** Role preset for specialist tiers (BIZ-2), null for everyone else. */
  role: string | null;
  /** YYYY-MM in UTC — the period the counter belongs to. */
  period: string;
  /** Tasks started in that period. */
  used: number;
  /** Pack credits; null when the tier is not credit based. */
  credits: number | null;
  creditsExpireAt: string | null;
  /** Hosts a free/limited account may connect to. Empty = none. */
  whitelist: string[];
  createdAt: string;
  updatedAt: string;
};

type Store = { schema: "aibrain.accounts/1"; accounts: Account[] };

const LOCK_STALE_MS = 3_000;
const LOCK_WAIT_MS = 1_000;

export { auditFile, dataDir } from "./audit";

export function accountsFile(): string {
  return path.join(dataDir(), "accounts.json");
}

export function usageFile(): string {
  const configured = process.env.AIBRAIN_USAGE_FILE?.trim();
  return configured ? path.resolve(configured) : path.join(process.cwd(), "..", "state", "usage.jsonl");
}


/** UTC month key; the reset happens when the key changes. */
export function periodOf(date: Date): string {
  return date.toISOString().slice(0, 7);
}

export function nextPeriodStart(date: Date): string {
  return new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 1)).toISOString();
}

function sleepSync(ms: number): void {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function withStoreLock<T>(fn: () => T): T {
  mkdirSync(dataDir(), { recursive: true });
  const lock = path.join(dataDir(), "accounts.lock");
  const deadline = Date.now() + LOCK_WAIT_MS;
  for (;;) {
    try {
      const fd = openSync(lock, "wx");
      try {
        return fn();
      } finally {
        closeSync(fd);
        try {
          unlinkSync(lock);
        } catch {
          /* already gone */
        }
      }
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
      try {
        if (Date.now() - statSync(lock).mtimeMs > LOCK_STALE_MS) {
          unlinkSync(lock);
          continue;
        }
      } catch {
        continue;
      }
      if (Date.now() > deadline) throw new Error("accounts store is locked (stale lock?)");
      sleepSync(10);
    }
  }
}

function seed(): Account {
  const now = new Date();
  const hosts = (process.env.AIBRAIN_FREE_HOSTS ?? "")
    .split(",")
    .map((host) => host.trim().toLowerCase())
    .filter(Boolean);
  return {
    id: "local",
    tier: "free",
    role: null,
    period: periodOf(now),
    used: 0,
    credits: null,
    creditsExpireAt: null,
    whitelist: hosts,
    createdAt: now.toISOString(),
    updatedAt: now.toISOString(),
  };
}

function readStore(): Store {
  try {
    const parsed = JSON.parse(readFileSync(accountsFile(), "utf8")) as Store;
    if (!Array.isArray(parsed.accounts)) throw new Error("accounts.json has no accounts[]");
    return parsed;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") {
      const store: Store = { schema: "aibrain.accounts/1", accounts: [seed()] };
      writeSync(store);
      return store;
    }
    throw error;
  }
}

function writeSync(store: Store): void {
  mkdirSync(dataDir(), { recursive: true });
  const target = accountsFile();
  const tmp = `${target}.${process.pid}.${Date.now()}.tmp`;
  writeFileSync(tmp, `${JSON.stringify(store, null, 2)}\n`, { mode: 0o600 });
  renameSync(tmp, target);
}

/**
 * Lazy monthly reset (AC3) and credit expiry, applied on every read so a
 * forgotten server still bills the right period. Pure — the caller decides
 * whether to persist.
 */
export function normalize(account: Account, now = new Date()): Account {
  const next = { ...account, whitelist: [...account.whitelist] };
  if (next.period !== periodOf(now)) {
    next.period = periodOf(now);
    next.used = 0;
  }
  if (next.credits !== null && next.creditsExpireAt && Date.parse(next.creditsExpireAt) <= now.getTime()) {
    next.credits = 0;
  }
  return next;
}

export function getAccount(id = "local", now = new Date()): Account {
  const store = readStore();
  const found = store.accounts.find((account) => account.id === id);
  if (!found) throw new Error(`unknown account: ${id}`);
  return normalize(found, now);
}

export function listAccounts(now = new Date()): Account[] {
  return readStore().accounts.map((account) => normalize(account, now));
}

type Patch = Partial<Pick<Account, "tier" | "role" | "credits" | "creditsExpireAt" | "used" | "whitelist">>;

/** Admin path (AC6): change tier/credits and leave an audit line. */
export function updateAccount(id: string, patch: Patch, actor = "admin", now = new Date()): Account {
  return withStoreLock(() => {
    const store = readStore();
    const index = store.accounts.findIndex((account) => account.id === id);
    if (index === -1) throw new Error(`unknown account: ${id}`);
    const before = normalize(store.accounts[index], now);
    if (patch.tier !== undefined && !isTier(patch.tier)) throw new Error(`unknown tier: ${patch.tier}`);
    const after: Account = {
      ...before,
      ...patch,
      whitelist: patch.whitelist ? patch.whitelist.map((host) => host.trim().toLowerCase()) : before.whitelist,
      updatedAt: now.toISOString(),
    };
    const normalized = normalize(after, now);
    store.accounts[index] = normalized;
    writeSync(store);
    appendAudit({
      at: now.toISOString(),
      actor,
      action: "account.update",
      account: id,
      before: snapshotOf(before),
      after: snapshotOf(normalized),
    });
    return normalized;
  });
}

function snapshotOf(account: Account) {
  return {
    tier: account.tier,
    role: account.role,
    used: account.used,
    credits: account.credits,
    creditsExpireAt: account.creditsExpireAt,
    whitelist: account.whitelist,
  };
}

function appendAudit(entry: Record<string, unknown>): void {
  appendAuditLine(entry);
}

export type UsageLine = {
  schema: "aibrain.usage-web/1";
  id: string;
  phase: "start" | "finish";
  account: string;
  tier: Tier;
  role: string | null;
  source: "task" | "skill";
  task: string;
  at: string;
  durationMs?: number;
  outcome?: "ok" | "failed" | "refunded" | "unknown";
  detail?: string;
  /** BIZ-1 AC5: join key into the mod's telemetry/usage.jsonl. */
  taskId?: string;
  llmUsd?: number;
  llmCalls?: number;
  quotaAfter: { used: number; limit: number | null; credits: number | null };
};

export function appendUsage(line: UsageLine): void {
  const file = usageFile();
  mkdirSync(path.dirname(file), { recursive: true });
  appendFileSync(file, `${JSON.stringify(line)}\n`);
}

/**
 * Atomic quota mutation: check + decrement inside one synchronous critical
 * section. Node runs handlers on one thread, so two requests cannot interleave
 * here; the lock file additionally covers a second process.
 */
export function consumeTask(
  id: string,
  input: { source: "task" | "skill"; task: string; limit: number | null; creditBased: boolean; role?: string | null },
  now = new Date(),
): { ok: true; usage: UsageLine; account: Account } | { ok: false; code: string; detail: string; account: Account } {
  return withStoreLock(() => {
    const store = readStore();
    const index = store.accounts.findIndex((account) => account.id === id);
    if (index === -1) throw new Error(`unknown account: ${id}`);
    const account = normalize(store.accounts[index], now);

    if (input.creditBased) {
      if (account.credits === null || account.credits <= 0) {
        return {
          ok: false as const,
          code: "quota_exhausted",
          detail: "Kein Guthaben mehr. Task-Paket (50 Aufgaben, 4,99 €) kaufen.",
          account,
        };
      }
      account.credits -= 1;
    } else {
      if (input.limit !== null && account.used >= input.limit) {
        return {
          ok: false as const,
          code: "quota_exhausted",
          detail: `${account.used}/${input.limit} Aufgaben verbraucht — Paket kaufen oder nächsten Monat abwarten.`,
          account,
        };
      }
      account.used += 1;
    }
    account.updatedAt = now.toISOString();
    store.accounts[index] = account;
    writeSync(store);

    const usage: UsageLine = {
      schema: "aibrain.usage-web/1",
      id: `u-${now.getTime().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
      phase: "start",
      account: id,
      tier: account.tier,
      role: input.role ?? account.role,
      source: input.source,
      task: input.task.slice(0, 200),
      at: now.toISOString(),
      quotaAfter: {
        used: account.used,
        limit: input.limit,
        credits: account.credits,
      },
    };
    appendUsage(usage);
    return { ok: true as const, usage, account };
  });
}

export function refundTask(id: string, usage: UsageLine, now = new Date(), detail = "start rejected"): Account {
  return withStoreLock(() => {
    const store = readStore();
    const index = store.accounts.findIndex((account) => account.id === id);
    if (index === -1) throw new Error(`unknown account: ${id}`);
    const account = normalize(store.accounts[index], now);
    if (usage.tier === "pack50") account.credits = (account.credits ?? 0) + 1;
    else account.used = Math.max(0, account.used - 1);
    account.updatedAt = now.toISOString();
    store.accounts[index] = account;
    writeSync(store);
    appendUsage({
      ...usage,
      phase: "finish",
      at: now.toISOString(),
      outcome: "refunded",
      detail,
      quotaAfter: { used: account.used, limit: usage.quotaAfter.limit, credits: account.credits },
    });
    return account;
  });
}

export function finishTask(
  usage: UsageLine,
  outcome: "ok" | "failed" | "unknown",
  durationMs: number,
  detail?: string,
  extra: { taskId?: string; llmUsd?: number; llmCalls?: number } = {},
  now = new Date(),
): void {
  appendUsage({
    ...usage,
    phase: "finish",
    at: now.toISOString(),
    outcome,
    durationMs,
    detail: detail?.slice(0, 300),
    ...extra,
  });
}
