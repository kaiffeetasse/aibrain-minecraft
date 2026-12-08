/**
 * Product tiers (BIZ-1). The numbers are the agreed table from
 * docs/MONETIZATION.md §2/§4 — they are enforced in the execution path, not
 * in the UI: a start that would exceed the quota is rejected by the API.
 */
export type Tier = "free" | "pack50" | "specialist" | "allrounder" | "operator";

export type TierLimits = {
  label: string;
  /** Bots per account. Enforced when the connector pool lands (WEB-1). */
  bots: number;
  /** Tasks per month; null = unlimited within the role. */
  tasksPerMonth: number | null;
  /** 0 = credit based (pack), otherwise monthly counter. */
  creditGrant: number | null;
  /** Credit validity in months (0 = never). */
  creditMonths: number;
  maxRuntimeMin: number;
  servers: number;
  memory: boolean;
  priority: "low" | "normal" | "high";
  watermark: boolean;
  /** Tier is bound to one specialist role (BIZ-2). */
  roleBound: boolean;
};

export const TIERS: Record<Tier, TierLimits> = {
  free: {
    label: "Free",
    bots: 1,
    tasksPerMonth: 20,
    creditGrant: null,
    creditMonths: 0,
    maxRuntimeMin: 5,
    servers: 1,
    memory: false,
    priority: "low",
    watermark: true,
    roleBound: false,
  },
  pack50: {
    label: "Task-Paket 50",
    bots: 1,
    tasksPerMonth: null,
    creditGrant: 50,
    creditMonths: 12,
    maxRuntimeMin: 60,
    servers: 1,
    memory: false,
    priority: "normal",
    watermark: false,
    roleBound: false,
  },
  specialist: {
    label: "Spezialist",
    bots: 1,
    tasksPerMonth: null,
    creditGrant: null,
    creditMonths: 0,
    maxRuntimeMin: 60,
    servers: 1,
    memory: false,
    priority: "normal",
    watermark: false,
    roleBound: true,
  },
  allrounder: {
    label: "Allrounder",
    bots: 3,
    tasksPerMonth: 300,
    creditGrant: null,
    creditMonths: 0,
    maxRuntimeMin: 120,
    servers: 2,
    memory: true,
    priority: "high",
    watermark: false,
    roleBound: false,
  },
  operator: {
    label: "Server-Betreiber",
    bots: 10,
    tasksPerMonth: 1000,
    creditGrant: null,
    creditMonths: 0,
    maxRuntimeMin: 120,
    servers: 1,
    memory: true,
    priority: "high",
    watermark: false,
    roleBound: false,
  },
};

export function isTier(value: string): value is Tier {
  return Object.prototype.hasOwnProperty.call(TIERS, value);
}
