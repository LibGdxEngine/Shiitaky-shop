import { expect, it, vi } from "vitest";
import type { Account } from "next-auth";
import { authOptions } from "@/lib/auth";
import { ApiError } from "@/lib/api/client";
import { authApi } from "@/lib/api/auth";
import { storeServerApi } from "@/lib/api/store-server";

vi.mock("@/lib/api/auth", () => ({ authApi: { login: vi.fn(), exchangeSocialToken: vi.fn() } }));
vi.mock("@/lib/api/store-server", () => ({ storeServerApi: { login: vi.fn(), profile: vi.fn() } }));

type Callbacks = NonNullable<typeof authOptions.callbacks>;
type SignInArgs = Parameters<NonNullable<Callbacks["signIn"]>>[0];
type JwtArgs = Parameters<NonNullable<Callbacks["jwt"]>>[0];
const signIn = (account: Account | null) =>
  authOptions.callbacks!.signIn!({ user: { id: "g-1", email: "a@example.com" }, account } as SignInArgs);
const jwt = (args: Partial<JwtArgs>) => authOptions.callbacks!.jwt!(args as JwtArgs);

const google = (): Account => ({
  provider: "google",
  type: "oauth",
  providerAccountId: "g-1",
  id_token: "google-id-token",
});

const backend = {
  access: "backend-access",
  refresh: "backend-refresh",
  user: { id: "u-1", email: "a@example.com", phone: null, first_name: "Amal", last_name: "" },
  requires_phone: true,
};

it("exchanges the Google ID token in signIn and hands the backend tokens to jwt", async () => {
  vi.mocked(authApi.exchangeSocialToken).mockResolvedValue(backend as never);
  vi.mocked(storeServerApi.profile).mockResolvedValue({ complete: false } as never);
  const account = google();

  await expect(signIn(account)).resolves.toBe(true);
  expect(authApi.exchangeSocialToken).toHaveBeenCalledWith("google", { token: "google-id-token" });

  const token = await jwt({ token: {}, user: { id: "g-1", email: "a@example.com" }, account });
  expect(token).toMatchObject({
    accessToken: "backend-access",
    refreshToken: "backend-refresh",
    email: "a@example.com",
    requiresPhone: true,
    sessionExpired: false,
    profileComplete: false,
  });
  expect(storeServerApi.profile).toHaveBeenCalledWith("backend-access");
  // jwt only reads the result: the exchange is never repeated there.
  expect(authApi.exchangeSocialToken).toHaveBeenCalledTimes(1);
});

it("turns a 409 link_requires_password into the /login redirect carrying the ticket", async () => {
  vi.mocked(authApi.exchangeSocialToken).mockRejectedValue(
    new ApiError("Sign in with your password.", 409, "link_requires_password", {}, { ticket: "t.o/k+en=" }),
  );
  await expect(signIn(google())).resolves.toBe(
    `/login?error=LINK_REQUIRES_PASSWORD&ticket=${encodeURIComponent("t.o/k+en=")}`,
  );
});

it("throws on any other exchange error and when Google returns no ID token", async () => {
  vi.mocked(authApi.exchangeSocialToken).mockRejectedValue(new ApiError("Down.", 503, "http_error"));
  await expect(signIn(google())).rejects.toThrow("Down.");

  await expect(signIn({ ...google(), id_token: undefined })).rejects.toThrow("did not return an ID token");
  expect(authApi.exchangeSocialToken).toHaveBeenCalledTimes(1);
});

it("leaves credentials sign-ins to the authorize/user path", async () => {
  const account: Account = { provider: "credentials", type: "credentials", providerAccountId: "u-1" };
  await expect(signIn(account)).resolves.toBe(true);
  const token = await jwt({ token: {}, user: { id: "u-1", accessToken: "a", refreshToken: "r" }, account });
  expect(token).toMatchObject({ accessToken: "a", refreshToken: "r" });
  expect(authApi.exchangeSocialToken).not.toHaveBeenCalled();
});

type Authorize = (credentials: Record<string, string> | undefined, req: unknown) => Promise<unknown>;
function storeAuthorize(): Authorize {
  // CredentialsProvider keeps the caller's id and authorize on `options` (merged later by NextAuth).
  const provider = authOptions.providers.find(
    (p) => (p as unknown as { options?: { id?: string } }).options?.id === "store-credentials",
  ) as unknown as { options: { authorize: Authorize } };
  return provider.options.authorize;
}

const storeTokens = {
  access: "store-access",
  refresh: "store-refresh",
  user: { id: "u-9", email: "s@example.com", phone: null, status: "active", first_name: "سارة", last_name: "علي" },
};

it("store-credentials logs in by email, forwards the client IP and records profileComplete", async () => {
  vi.mocked(storeServerApi.login).mockResolvedValue(storeTokens as never);
  vi.mocked(storeServerApi.profile).mockResolvedValue({ complete: true } as never);
  const user = await storeAuthorize()(
    { email: "s@example.com", password: "pass1234" },
    { headers: { "x-forwarded-for": "203.0.113.9, 10.0.0.2" } },
  );
  expect(storeServerApi.login).toHaveBeenCalledWith({ email: "s@example.com", password: "pass1234" }, "10.0.0.2");
  expect(user).toMatchObject({ id: "u-9", name: "سارة علي", accessToken: "store-access", profileComplete: true });

  const account: Account = { provider: "store-credentials", type: "credentials", providerAccountId: "u-9" };
  const token = await jwt({ token: {}, user: user as never, account });
  expect(token).toMatchObject({ accessToken: "store-access", refreshToken: "store-refresh", profileComplete: true });
});

it("store-credentials maps a wrong password to INVALID_CREDENTIALS and a throttle to THROTTLED", async () => {
  vi.mocked(storeServerApi.login).mockRejectedValue(new ApiError("x", 400, "invalid_credentials"));
  await expect(storeAuthorize()({ email: "s@example.com", password: "bad" }, {})).rejects.toThrow("INVALID_CREDENTIALS");
  vi.mocked(storeServerApi.login).mockRejectedValue(new ApiError("x", 429, "throttled"));
  await expect(storeAuthorize()({ email: "s@example.com", password: "bad" }, {})).rejects.toThrow("THROTTLED");
  await expect(storeAuthorize()({ email: "", password: "" }, {})).resolves.toBeNull();
});
