import "server-only";

import { createApiClient } from "./client";
import { headers } from "next/headers";
import { context, propagation } from "@opentelemetry/api";
import { randomUUID } from "node:crypto";
import { currentRequestId, validRequestId } from "@/lib/telemetry/context";

function backendBaseUrl() {
  const publicUrl = process.env.NEXT_PUBLIC_API_URL;
  return process.env.BACKEND_API_URL || (publicUrl && /^https?:\/\//.test(publicUrl) ? publicUrl : "http://localhost/api");
}

/** Marks a call as coming from this server, so Django trusts the forwarded client IP and purpose. */
function internalHeaders(): Record<string, string> {
  const secret = process.env.INTERNAL_API_SECRET;
  return secret ? { "X-Storefront-Internal": secret } : {};
}

export function createServerApiClient(token?: string) {
  return createApiClient({
    baseUrl: backendBaseUrl(),
    token,
    async getHeaders() {
      const outgoing: Record<string, string> = {};
      propagation.inject(context.active(), outgoing);
      let incomingId: string | undefined;
      try {
        incomingId = validRequestId((await headers()).get("x-request-id"));
      } catch {
        // Background server calls have no Next.js request context.
      }
      outgoing["x-request-id"] = incomingId ?? currentRequestId() ?? randomUUID();
      return outgoing;
    },
  });
}

/**
 * For the tagged, cached catalog reads in `storefront.ts` only. It never calls `headers()`, so
 * pages stay static, and its headers are constant, so they never split the data-cache key.
 */
export function createPublicServerApiClient({ purpose }: { purpose: "isr" }) {
  return createApiClient({
    baseUrl: backendBaseUrl(),
    async getHeaders() {
      return { ...internalHeaders(), "X-Storefront-Purpose": purpose };
    },
  });
}

/**
 * For request-scoped server calls made on behalf of one visitor (the /search page, NextAuth
 * `authorize`): Django throttles them per forwarded client IP, never by the purpose marker.
 */
export function createRequestServerApiClient(clientIp?: string) {
  return createApiClient({
    baseUrl: backendBaseUrl(),
    async getHeaders() {
      return { ...internalHeaders(), ...(clientIp ? { "X-Storefront-Client-IP": clientIp } : {}) };
    },
  });
}
