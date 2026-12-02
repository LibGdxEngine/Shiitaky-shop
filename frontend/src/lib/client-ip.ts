/**
 * The client IP from an `X-Forwarded-For` header, picked the way DRF's `get_ident` does:
 * the entry `numProxies` from the end (clamped to the first), since each trusted proxy appends one.
 */
export function clientIpFrom(
  xff: string | null | undefined,
  numProxies = Number(process.env.NUM_PROXIES ?? 1),
): string | undefined {
  const addresses = (xff ?? "").split(",").map((part) => part.trim()).filter(Boolean);
  if (!addresses.length) return undefined;
  const hops = Number.isFinite(numProxies) && numProxies >= 1 ? Math.floor(numProxies) : 1;
  return addresses[addresses.length - Math.min(hops, addresses.length)];
}
