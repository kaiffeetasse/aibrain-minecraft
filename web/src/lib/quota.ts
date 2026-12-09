import {
  type Account,
  type UsageLine,
  consumeTask,
  finishTask,
  getAccount,
  nextPeriodStart,
  periodOf,
  refundTask,
} from "./accounts";
import { reconcile } from "./billing";
import { TIERS, type Tier } from "./tiers";

/**
 * Quota decisions for the execution path (BIZ-1).
 *
 * `startTask()` is the only gate: it checks the entitlement and decrements in
 * one atomic step before RCON is touched. Everything else (UI badge, admin
 * view) reads `quotaState()`.
 */
export type QuotaState = {
  account: string;
  tier: Tier;
  label: string;
  period: string;
  resetsAt: string;
  limit: number | null;
  used: number;
  remaining: number | null;
  credits: number | null;
  creditsExpireAt: string | null;
  maxRuntimeMin: number;
  priority: string;
  watermark: boolean;
  /** Role a bound tier owns (BIZ-2); null = any preset or the all-rounder. */
  boundRole: string | null;
  exhausted: boolean;
  upgrade: string | null;
};

const UPGRADE: Record<Tier, string | null> = {
  free: "Task-Paket 50 (4,99 €) oder Spezialist (3,99 €/Monat) freischalten.",
  pack50: "Neues Task-Paket kaufen.",
  specialist: null,
  allrounder: null,
  operator: null,
};

/**
 * Dev switch: `AIBRAIN_QUOTA_DISABLED=1` lifts the monthly task limit while the
 * agent is being tested. The account keeps counting usage; only the gate and
 * the "x/y Aufgaben" badge go away.
 */
export function quotaDisabled(): boolean {
  return (process.env.AIBRAIN_QUOTA_DISABLED ?? "").trim() === "1";
}

export function quotaState(account: Account, now = new Date()): QuotaState {
  const limits = TIERS[account.tier];
  const creditBased = limits.creditGrant !== null;
  const remaining = creditBased
    ? account.credits
    : limits.tasksPerMonth === null
      ? null
      : Math.max(0, limits.tasksPerMonth - account.used);
  if (quotaDisabled()) {
    return {
      account: account.id,
      tier: account.tier,
      label: "Ohne Limit",
      period: periodOf(now),
      resetsAt: nextPeriodStart(now),
      limit: null,
      used: account.used,
      remaining: null,
      credits: null,
      creditsExpireAt: null,
      maxRuntimeMin: 60,
      priority: limits.priority,
      watermark: false,
      boundRole: limits.roleBound ? account.role : null,
      exhausted: false,
      upgrade: null,
    };
  }
  return {
    account: account.id,
    tier: account.tier,
    label: limits.label,
    period: periodOf(now),
    resetsAt: nextPeriodStart(now),
    limit: creditBased ? account.credits : limits.tasksPerMonth,
    used: account.used,
    remaining,
    credits: account.credits,
    creditsExpireAt: account.creditsExpireAt,
    maxRuntimeMin: limits.maxRuntimeMin,
    priority: limits.priority,
    watermark: limits.watermark,
    boundRole: limits.roleBound ? account.role : null,
    exhausted: remaining !== null && remaining <= 0,
    upgrade: remaining !== null && remaining <= 0 ? UPGRADE[account.tier] : null,
  };
}

/** Free-tier runtime cap in ms. The env hook exists for the E2E proof only. */
export function runtimeCapMs(tier: Tier): number {
  // Dev-Betrieb ohne Limit: 60 Minuten pro Aufgabe statt der 5 des Free-Tarifs.
  if (quotaDisabled()) return 60 * 60_000;
  if (tier === "free") {
    const override = Number(process.env.AIBRAIN_FREE_MAX_RUNTIME_MS ?? "");
    if (Number.isFinite(override) && override > 0) return override;
  }
  return TIERS[tier].maxRuntimeMin * 60_000;
}

/** Free tier may only reach hosts the owner confirmed (AC4). */
export function hostAllowed(account: Account, host: string): boolean {
  if (account.tier !== "free") return true;
  const wanted = host.trim().toLowerCase();
  return account.whitelist.some((allowed) => allowed === wanted);
}

/**
 * BIZ-1/BIZ-2: which role a tier may run. The specialist tier is *bound* to the
 * one role that was bought; asking for another preset would hand out a product
 * the account does not own. Free/pack50/allrounder/operator are not bound: they
 * may start any preset, the monthly counter still limits them.
 *
 * The returned role is the one that actually runs — for a bound tier without an
 * explicit request that is the bound role, not the all-rounder default.
 */
export type RoleGate =
  /** `substituted`: the request was empty and the bound role runs instead. */
  | { ok: true; role: string | null; substituted: boolean }
  | { ok: false; code: "role_not_allowed" | "role_not_entitled"; detail: string; quota: QuotaState };

export function roleGate(
  account: Account,
  requested: string | null,
  now = new Date(),
  label: (id: string) => string = (id) => id,
): RoleGate {
  const limits = TIERS[account.tier];
  if (!limits.roleBound) return { ok: true, role: requested ?? null, substituted: false };
  if (!account.role) {
    return {
      ok: false,
      code: "role_not_allowed",
      detail: "Dieser Tarif ist an eine Spezialisten-Rolle gebunden; zuerst eine Rolle wählen (BIZ-2).",
      quota: quotaState(account, now),
    };
  }
  if (requested && requested !== account.role) {
    return {
      ok: false,
      code: "role_not_entitled",
      detail: `Der Spezialist-Tarif enthält nur „${label(account.role)}“. „${label(requested)}“ gibt es im Allrounder-Tarif (9,99 €/Monat).`,
      quota: quotaState(account, now),
    };
  }
  return { ok: true, role: account.role, substituted: !requested };
}

export type StartResult =
  | { ok: true; usage: UsageLine; account: Account; quota: QuotaState }
  | {
      ok: false;
      code: "quota_exhausted" | "role_not_allowed" | "role_not_entitled";
      detail: string;
      account: Account;
      quota: QuotaState;
    };

export function startTask(
  accountId: string,
  input: { source: "task" | "skill"; task: string; role?: string | null },
  now = new Date(),
): StartResult {
  // BIZ-3 AC3: a cancellation that reached its period end drops the tier
  // before the quota is read, so no task starts on an expired subscription.
  reconcile(accountId, now);
  const account = getAccount(accountId, now);
  const limits = TIERS[account.tier];

  const gate = roleGate(account, input.role ?? null, now);
  if (!gate.ok) {
    return { ok: false, code: gate.code, detail: gate.detail, account, quota: gate.quota };
  }

  const result = consumeTask(
    accountId,
    {
      source: input.source,
      task: input.task,
      limit: quotaDisabled() ? null : limits.tasksPerMonth,
      creditBased: limits.creditGrant !== null,
      role: gate.role,
    },
    now,
  );

  if (!result.ok) {
    return { ok: false, code: "quota_exhausted", detail: result.detail, account: result.account, quota: quotaState(result.account, now) };
  }
  return { ok: true, usage: result.usage, account: result.account, quota: quotaState(result.account, now) };
}

export function completeTask(
  usage: UsageLine,
  outcome: "ok" | "failed" | "unknown",
  durationMs: number,
  detail?: string,
  extra: { taskId?: string; llmUsd?: number; llmCalls?: number } = {},
): void {
  finishTask(usage, outcome, durationMs, detail, extra);
}

export function refundStart(accountId: string, usage: UsageLine, detail?: string): Account {
  return refundTask(accountId, usage, new Date(), detail);
}
