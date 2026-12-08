import dns from "node:dns/promises";
import net from "node:net";

import { HOST_PATTERN } from "./host-pattern";

export { HOST_PATTERN } from "./host-pattern";

/**
 * Target validation for the session form (WEB-2 AC4, SSRF guard).
 *
 * A public console must not be usable as a probe into the operator's private
 * network (`127.0.0.1`, `10.x`, `169.254.x`, …). Hostnames are resolved and
 * every returned address is checked. `AIBRAIN_ALLOW_PRIVATE_TARGETS=1` lifts
 * the restriction for local development (the docker test server is `mc`).
 */

export class TargetError extends Error {
  readonly code: "invalid_target" | "target_not_allowed" | "dns_failed";

  constructor(code: TargetError["code"], message: string) {
    super(message);
    this.code = code;
  }
}

function inV4Private(address: string): boolean {
  const parts = address.split(".").map(Number);
  if (parts.length !== 4 || parts.some((part) => !Number.isInteger(part) || part < 0 || part > 255)) {
    return true; // unparseable -> treat as unsafe
  }
  const [a, b] = parts;
  if (a === 0 || a === 10 || a === 127) return true;
  if (a === 169 && b === 254) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  if (a === 192 && b === 168) return true;
  if (a === 100 && b >= 64 && b <= 127) return true; // CGNAT
  if (a >= 224) return true; // multicast + reserved
  return false;
}

function inV6Private(address: string): boolean {
  const value = address.toLowerCase().split("%")[0];
  if (value === "::" || value === "::1") return true;
  const mapped = value.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/);
  if (mapped) return inV4Private(mapped[1]);
  if (/^f[cd]/.test(value)) return true; // fc00::/7 unique local
  if (/^fe[89ab]/.test(value)) return true; // fe80::/10 link local
  return false;
}

export function isPrivateAddress(address: string): boolean {
  const family = net.isIP(address);
  if (family === 4) return inV4Private(address);
  if (family === 6) return inV6Private(address);
  return true;
}

export function allowPrivateTargets(): boolean {
  return process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS === "1";
}

type Lookup = (host: string) => Promise<{ address: string }[]>;

/**
 * Throws `TargetError` for malformed names and for names that resolve into
 * private/loopback/link-local ranges (unless explicitly allowed).
 */
export async function validateTarget(host: string, lookup?: Lookup): Promise<void> {
  const name = host.trim();
  if (!HOST_PATTERN.test(name)) {
    throw new TargetError("invalid_target", "invalid host: letters, digits, dots and dashes only");
  }

  if (net.isIP(name)) {
    if (!allowPrivateTargets() && isPrivateAddress(name)) {
      throw new TargetError("target_not_allowed", `private address: ${name}`);
    }
    return;
  }

  const resolve: Lookup =
    lookup ?? (async (value: string) => (await dns.lookup(value, { all: true, verbatim: true })) as { address: string }[]);

  let addresses: { address: string }[];
  try {
    addresses = await resolve(name);
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code ?? "";
    throw new TargetError("dns_failed", `dns lookup failed for ${name}${code ? ` (${code})` : ""}`);
  }
  if (addresses.length === 0) {
    throw new TargetError("dns_failed", `no address for ${name}`);
  }

  if (!allowPrivateTargets()) {
    const blocked = addresses.find((entry) => isPrivateAddress(entry.address));
    if (blocked) {
      throw new TargetError("target_not_allowed", `${name} -> ${blocked.address} is a private address`);
    }
  }
}
