// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { getSession } from "next-auth/react";
import { storeApi } from "../store";
import { clearAccountHint, setAccountHint } from "@/lib/account-hint";

vi.mock("next-auth/react", () => ({ getSession: vi.fn(async () => ({ accessToken: "access" })) }));
const fetchMock = vi.fn<typeof fetch>();
vi.stubGlobal("fetch", fetchMock);

afterEach(() => {
  clearAccountHint();
  fetchMock.mockReset();
});

const order = { idempotency_key: "k", customer_name: "a", phone: "1", country: "EG", city: "c", address: "x", notes: "", items: [], save_to_profile: false };

it("never asks NextAuth for a session for a guest", async () => {
  fetchMock.mockImplementation(async () => new Response("{}"));
  await storeApi.search("عسل");
  await storeApi.quote({ items: [] });
  await storeApi.createOrder(order);
  await storeApi.listReviews("عسل-سدر", { page: 2 });
  expect(getSession).not.toHaveBeenCalled();
  for (const [, init] of fetchMock.mock.calls) expect(new Headers(init?.headers).get("Authorization")).toBeNull();
  expect(String(fetchMock.mock.calls[3][0])).toContain(`/product/store/products/${encodeURIComponent("عسل-سدر")}/reviews/?page=2`);
});

it("attaches the session token to orders once the account hint is set", async () => {
  setAccountHint();
  fetchMock.mockImplementation(async () => new Response("{}"));
  await storeApi.createOrder(order);
  expect(getSession).toHaveBeenCalledTimes(1);
  expect(new Headers(fetchMock.mock.calls[0][1]?.headers).get("Authorization")).toBe("Bearer access");
});
