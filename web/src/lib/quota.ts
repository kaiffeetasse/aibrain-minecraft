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

export function quotaState(account: Account, now = new Date()): QuotaState {
  const limits = TIERS[account.tier];
  const creditBased = limits.creditGrant !== null;
  const remaining = creditBased
    ? account.credits
    : limits.tasksPerMonth === null
      ? null
      : Math.max(0, limits.tasksPerMonth - account.used);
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
    exhausted: remaining !== null && remaining <= 0,
    upgrade: remaining !== null && remaining <= 0 ? UPGRADE[account.tier] : null,
  };
}

/** Free-tier runtime cap in ms. The env hook exists for the E2E proof only. */
export function runtimeCapMs(tier: Tier): number {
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

export type StartResult =
  | { ok: true; usage: UsageLine; account: Account; quota: QuotaState }
  | { ok: false; code: "quota_exhausted" | "role_not_allowed"; detail: string; account: Account; quota: QuotaState };

export function startTask(
  accountId: string,
  input: { source: "task" | "skill"; task: string; role?: string | null },
  now = new Date(),
): StartResult {
  const account = getAccount(accountId, now);
  const limits = TIERS[account.tier];

  if (limits.roleBound) {
    const role = input.role ?? account.role;
    if (!role) {
      return {
        ok: false,
        code: "role_not_allowed",
        detail: "Dieser Tarif ist an eine Spezialisten-Rolle gebunden; zuerst eine Rolle wählen (BIZ-2).",
        account,
        quota: quotaState(account, now),
      };
    }
  }

  const result = consumeTask(
    accountId,
    {
      source: input.source,
      task: input.task,
      limit: limits.tasksPerMonth,
      creditBased: limits.creditGrant !== null,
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
