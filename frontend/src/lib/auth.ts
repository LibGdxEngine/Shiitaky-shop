import { NextAuthOptions } from "next-auth";
import CredentialsProvider from "next-auth/providers/credentials";
import GoogleProvider from "next-auth/providers/google";
import { formatUserName } from "@/lib/backend-auth";
import { authApi } from "@/lib/api/auth";
import { ApiError } from "@/lib/api/client";
import { storeServerApi } from "@/lib/api/store-server";
import { clientIpFrom } from "@/lib/client-ip";
import { logServerEvent } from "@/lib/telemetry/logger";
import { needsRefresh, refreshAccessToken } from "@/lib/token-refresh";

const providers: NextAuthOptions["providers"] = [
  CredentialsProvider({
    name: "Shitake-Shop",
    credentials: {
      identifier: { label: "Email or Phone", type: "text" },
      password: { label: "Password", type: "password" },
    },
    async authorize(credentials) {
      if (!credentials?.identifier || !credentials?.password) return null;

      try {
        const data = await authApi.login({
          identifier: credentials.identifier,
          password: credentials.password,
        });

        return {
          id: data.user?.id || credentials.identifier,
          name: formatUserName(data.user, credentials.identifier),
          email: data.user?.email,
          phone: data.user?.phone ?? undefined,
          accessToken: data.access,
          refreshToken: data.refresh,
        };
      } catch (error: unknown) {
        if (error instanceof ApiError && error.code === "PHONE_VERIFICATION_REQUIRED") {
          throw new Error("PHONE_VERIFICATION_REQUIRED");
        }
        const msg = error instanceof Error ? error.message : "Authentication failed.";
        throw new Error(msg);
      }
    },
  }),
];

/** `profile.complete` for a fresh token; unknown (undefined) when the lookup fails. */
async function profileComplete(accessToken: string): Promise<boolean | undefined> {
  try {
    return (await storeServerApi.profile(accessToken)).complete;
  } catch {
    return undefined;
  }
}

/** `X-Forwarded-For` from NextAuth's `req`, whose headers may be a plain object or a `Headers`. */
export function forwardedFor(req: unknown): string | undefined {
  const headers = (req as { headers?: unknown } | undefined)?.headers;
  if (!headers) return undefined;
  if (typeof (headers as Headers).get === "function") return (headers as Headers).get("x-forwarded-for") ?? undefined;
  const value = (headers as Record<string, string | string[] | undefined>)["x-forwarded-for"];
  return Array.isArray(value) ? value.join(",") : value;
}

/** The storefront sign-in: email + password through Django's `account/login/` (email only). */
providers.push(
  CredentialsProvider({
    id: "store-credentials",
    name: "Shitake-Shop store",
    credentials: {
      email: { label: "Email", type: "email" },
      password: { label: "Password", type: "password" },
    },
    async authorize(credentials, req) {
      if (!credentials?.email || !credentials?.password) return null;
      try {
        const data = await storeServerApi.login(
          { email: credentials.email, password: credentials.password },
          clientIpFrom(forwardedFor(req)),
        );
        return {
          id: data.user.id,
          name: formatUserName(data.user, credentials.email),
          email: data.user.email,
          phone: data.user.phone ?? undefined,
          accessToken: data.access,
          refreshToken: data.refresh,
          profileComplete: await profileComplete(data.access),
        };
      } catch (error: unknown) {
        if (error instanceof ApiError && error.status === 429) throw new Error("THROTTLED");
        if (error instanceof ApiError && error.code === "invalid_credentials") throw new Error("INVALID_CREDENTIALS");
        throw new Error("UNAVAILABLE");
      }
    },
  }),
);

// A social provider only appears once its credentials are present in the environment.
if (process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET) {
  providers.push(
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET,
      authorization: {
        params: { prompt: "consent", access_type: "offline", response_type: "code" },
      },
    })
  );
}

export const authOptions: NextAuthOptions = {
  providers,
  logger: {
    error() { logServerEvent("ERROR", "auth.error"); },
    warn() { logServerEvent("WARN", "auth.warning"); },
    debug() {},
  },
  callbacks: {
    /**
     * Exchanges a social ID token for backend tokens. It runs here, not in `jwt`, because NextAuth
     * turns a string returned from `signIn` into the redirect, while anything thrown in `jwt` ends as
     * an opaque `error=Callback`. A 409 `link_requires_password` sends the visitor to /login with the
     * link ticket so the page can explain how to link Google; any other failure aborts sign-in.
     */
    async signIn({ account }) {
      if (account?.type !== "oauth") return true;
      if (!account.id_token) throw new Error(`${account.provider} did not return an ID token.`);
      try {
        account.backend = await authApi.exchangeSocialToken(account.provider, { token: account.id_token });
        account.profileComplete = await profileComplete(account.backend.access);
        return true;
      } catch (error) {
        if (error instanceof ApiError && error.code === "link_requires_password") {
          const ticket = typeof error.context?.ticket === "string" ? error.context.ticket : "";
          return `/login?error=LINK_REQUIRES_PASSWORD&ticket=${encodeURIComponent(ticket)}`;
        }
        throw error;
      }
    },
    async jwt({ token, user, account, trigger, session }) {
      // Updates carry the failed token; a late 401 cannot clear a different login.
      if (trigger === "update" && typeof session?.invalidateAccessToken === "string"
        && session.invalidateAccessToken === token.accessToken) {
        // The backend rejected this access token; a valid refresh token can still replace it.
        const refreshed = token.refreshToken ? await refreshAccessToken(token) : undefined;
        if (refreshed?.accessToken && refreshed.accessToken !== token.accessToken) return refreshed;
        return { ...token, accessToken: undefined, refreshToken: undefined, sessionExpired: true };
      }
      // The social exchange already ran in `signIn`; here we only copy its result (no network call).
      if (account?.type === "oauth") {
        const backend = account.backend;
        if (!backend) throw new Error(`${account.provider} sign-in has no backend tokens.`);
        token.sessionExpired = false;
        token.accessToken = backend.access;
        token.refreshToken = backend.refresh;
        token.username = formatUserName(backend.user, user?.email ?? account.provider);
        token.email = backend.user?.email;
        token.phone = backend.user?.phone ?? undefined;
        token.requiresPhone = backend.requires_phone ?? false;
        token.profileComplete = account.profileComplete;
        return token;
      }

      if (user) {
        token.sessionExpired = false;
        token.accessToken = user.accessToken;
        token.refreshToken = user.refreshToken;
        token.username = user.name ?? undefined;
        token.email = user.email ?? undefined;
        token.phone = user.phone;
        token.requiresPhone = false;
        token.profileComplete = user.profileComplete;
      }
      // Access tokens live 15 minutes; rotate shortly before expiry so long sessions keep working.
      // Only the /api/auth routes can save the rotated cookie, so server components must read
      // the session with readSessionToken (lib/session-cookie.ts), never getServerSession.
      if (needsRefresh(token)) return refreshAccessToken(token);
      return token;
    },
    async session({ session, token }) {
      session.sessionExpired = token.sessionExpired;
      session.accessToken = token.accessToken;
      session.refreshToken = token.refreshToken;
      session.username = token.username;
      session.email = token.email ?? session.user?.email ?? undefined;
      session.phone = token.phone;
      session.requiresPhone = token.requiresPhone;
      session.profileComplete = token.profileComplete;
      return session;
    },
  },
  pages: {
    signIn: "/login",
  },
  session: {
    strategy: "jwt",
  },
  secret: process.env.NEXTAUTH_SECRET,
};
