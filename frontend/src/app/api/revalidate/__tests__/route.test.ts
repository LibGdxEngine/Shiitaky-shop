import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { revalidatePath, revalidateTag } from "next/cache";
import { POST } from "../route";

vi.mock("next/cache", () => ({ revalidateTag: vi.fn(), revalidatePath: vi.fn() }));
vi.mock("@/lib/telemetry/logger", () => ({ logServerEvent: vi.fn() }));

beforeEach(() => vi.stubEnv("REVALIDATE_SECRET", "dev-secret"));
afterEach(() => vi.unstubAllEnvs());

const post = (body: unknown, secret?: string) =>
  POST(
    new Request("http://localhost/api/revalidate", {
      method: "POST",
      headers: { "content-type": "application/json", ...(secret === undefined ? {} : { "x-revalidate-secret": secret }) },
      body: JSON.stringify(body),
    }),
  );

it("revalidates each posted tag with immediate expiry when the secret matches", async () => {
  const res = await post({ tags: ["catalog", "product:عسل-سدر", "catalog", 7] }, "dev-secret");
  expect(res.status).toBe(200);
  expect(await res.json()).toEqual({ revalidated: true, tags: ["catalog", "product:عسل-سدر"] });
  expect(revalidateTag).toHaveBeenCalledTimes(2);
  expect(revalidateTag).toHaveBeenCalledWith("catalog", { expire: 0 });
  expect(revalidateTag).toHaveBeenCalledWith("product:عسل-سدر", { expire: 0 });
});

it("revalidates the whole site for {all: true}", async () => {
  const res = await post({ all: true }, "dev-secret");
  expect(res.status).toBe(200);
  expect(revalidatePath).toHaveBeenCalledWith("/", "layout");
});

it.each([
  ["a wrong secret", "dev-secreT"],
  ["a longer secret", "dev-secret-and-more"],
  ["an empty secret", ""],
  ["no secret header", undefined],
])("rejects %s without revalidating", async (_, secret) => {
  const res = await post({ tags: ["catalog"] }, secret);
  expect(res.status).toBe(401);
  expect(revalidateTag).not.toHaveBeenCalled();
  expect(revalidatePath).not.toHaveBeenCalled();
});

it("rejects every request when no secret is configured", async () => {
  vi.stubEnv("REVALIDATE_SECRET", "");
  expect((await post({ tags: ["catalog"] }, "")).status).toBe(401);
  expect(revalidateTag).not.toHaveBeenCalled();
});

it("rejects a body without tags", async () => {
  expect((await post({ tags: [] }, "dev-secret")).status).toBe(400);
  expect((await post("nope", "dev-secret")).status).toBe(400);
  expect(revalidateTag).not.toHaveBeenCalled();
});
