import "server-only";

import { redirect } from "next/navigation";
import { readSessionToken } from "@/lib/session-cookie";

/**
 * /account/* pages are dynamic and check the NextAuth cookie on the server (never
 * `getServerSession`, see lib/session-cookie.ts). No session sends the visitor to /login.
 */
export async function requireSession(returnTo: string): Promise<void> {
  const token = await readSessionToken();
  if (!token?.accessToken && !token?.refreshToken) {
    redirect(`/login?callbackUrl=${encodeURIComponent(returnTo)}`);
  }
}
