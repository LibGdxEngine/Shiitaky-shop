import { createHash, timingSafeEqual } from "node:crypto";
import { revalidatePath, revalidateTag } from "next/cache";
import { logServerEvent } from "@/lib/telemetry/logger";

/** Next.js caps tags at 256 characters; longer ones are never assigned, so drop them. */
const MAX_TAG_LENGTH = 256;
const MAX_TAGS = 128;

/** Compares digests so neither the secret's content nor its length leaks through timing. */
function secretMatches(given: string | null): boolean {
  const expected = process.env.REVALIDATE_SECRET;
  if (!expected || !given) return false;
  const digest = (value: string) => createHash("sha256").update(value).digest();
  return timingSafeEqual(digest(given), digest(expected));
}

/**
 * Called by Django (`product.store.tasks.revalidate_frontend`) after a committed change.
 * Body: `{"tags": ["catalog", "product:<slug>"]}` or `{"all": true}`. Internal only: Caddy and
 * the gateway route public `/api/*` traffic to Django, never here.
 */
export async function POST(request: Request) {
  if (!secretMatches(request.headers.get("x-revalidate-secret"))) {
    logServerEvent("WARN", "storefront.revalidate_rejected");
    return Response.json({ error: { code: "forbidden", message: "Invalid revalidation secret." } }, { status: 401 });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    body = null;
  }
  const payload = body && typeof body === "object" ? (body as { tags?: unknown; all?: unknown }) : {};

  if (payload.all === true) {
    revalidatePath("/", "layout");
    logServerEvent("INFO", "storefront.revalidated");
    return Response.json({ revalidated: true, all: true });
  }

  const tags = Array.isArray(payload.tags)
    ? [...new Set(payload.tags.filter((tag): tag is string => typeof tag === "string" && tag.length > 0 && tag.length <= MAX_TAG_LENGTH))]
    : [];
  if (!tags.length || tags.length > MAX_TAGS) {
    return Response.json(
      { error: { code: "invalid", message: "Send `tags` (1-128 strings) or `all: true`." } },
      { status: 400 },
    );
  }

  // Webhook-style callers cannot use updateTag; expire at once so the next visit refetches.
  for (const tag of tags) revalidateTag(tag, { expire: 0 });
  logServerEvent("INFO", "storefront.revalidated");
  return Response.json({ revalidated: true, tags });
}
