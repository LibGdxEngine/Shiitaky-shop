// @vitest-environment jsdom
import React, { useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { storeAccountApi, storeApi } from "@/lib/api/store";
import { clearAccountHint, setAccountHint } from "@/lib/account-hint";
import { decodeSlug, productHref } from "../format";
import { SearchBox } from "../search/SearchBox";
import { CartView } from "../cart/CartView";
import { cart } from "../cart/cart-store";
import { StarInput } from "../product/StarInput";
import { ReviewForm } from "../product/Reviews";
import { mergeGuestWishlist } from "../account/session";
import { toggleWishlist, wishlist } from "../wishlist/wishlist-store";
import { passwordStrength } from "../auth/SignupForm";
import { safeCallback } from "../account/callback";

vi.mock("next-auth/react", () => ({ getSession: vi.fn(), signIn: vi.fn(), signOut: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
vi.mock("@/lib/api/store", () => ({
  storeApi: { search: vi.fn(), quote: vi.fn(), createReview: vi.fn() },
  storeAccountApi: { mergeWishlist: vi.fn(), addToWishlist: vi.fn(), removeFromWishlist: vi.fn() },
}));

const jsdomWindow = (globalThis as unknown as { jsdom: { window: Window } }).jsdom.window;
vi.stubGlobal("localStorage", jsdomWindow.localStorage);
vi.stubGlobal("sessionStorage", jsdomWindow.sessionStorage);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.clearAllMocks();
  cart.clear();
  wishlist.replace([]);
  localStorage.clear();
  sessionStorage.clear();
  clearAccountHint();
});

const card = (id: string, name: string, slug: string) => ({
  id,
  slug,
  name,
  price: "120.00",
  regular_price: null,
  on_sale: false,
  in_stock: true,
  thumb: null,
});

it("round-trips Arabic slugs through product links and the route param", () => {
  const slug = "عسل-سدر-جبلي-500-جم";
  const href = productHref(slug);
  expect(href).toBe(`/products/${encodeURIComponent(slug)}`);
  expect(decodeSlug(href.slice("/products/".length))).toBe(slug);
  expect(decodeSlug("%E0%A4%A")).toBe("%E0%A4%A");
});

it("only accepts same-site callback paths", () => {
  expect(safeCallback("/checkout")).toBe("/checkout");
  expect(safeCallback("//evil.test")).toBe("/");
  expect(safeCallback("/\\evil.test")).toBe("/");
  expect(safeCallback("https://evil.test", "/account")).toBe("/account");
});

it("scores passwords against the server rule", () => {
  expect(passwordStrength("short1").score).toBe(1);
  expect(passwordStrength("onlyletters").score).toBe(1);
  expect(passwordStrength("letters123").score).toBe(2);
  expect(passwordStrength("letters123!").score).toBe(3);
});

it("search: debounces, lists results, and moves through them with the keyboard", async () => {
  vi.mocked(storeApi.search).mockResolvedValue({
    count: 2,
    results: [card("p1", "شاي أخضر", "شاي-أخضر"), card("p2", "شاي ماتشا", "شاي-ماتشا")],
  } as never);
  const assign = vi.fn();
  vi.spyOn(window, "location", "get").mockReturnValue({ ...window.location, assign } as Location);
  render(<SearchBox />);
  const box = screen.getByRole("combobox");
  fireEvent.change(box, { target: { value: "ش" } });
  await new Promise((r) => setTimeout(r, 300));
  expect(storeApi.search).not.toHaveBeenCalled();

  fireEvent.change(box, { target: { value: "شاي" } });
  await waitFor(() => expect(screen.getAllByRole("option")).toHaveLength(3));
  expect(vi.mocked(storeApi.search).mock.calls[0][0]).toBe("شاي");
  expect(box.getAttribute("aria-expanded")).toBe("true");

  fireEvent.keyDown(box, { key: "ArrowDown" });
  fireEvent.keyDown(box, { key: "ArrowDown" });
  expect(box.getAttribute("aria-activedescendant")).toBe(screen.getAllByRole("option")[1].id);
  fireEvent.keyDown(box, { key: "Enter" });
  expect(assign).toHaveBeenCalledWith(productHref("شاي-ماتشا"));

  fireEvent.keyDown(box, { key: "Escape" });
  expect(box.getAttribute("aria-expanded")).toBe("false");
});

it("cart page flags unavailable lines and changed prices from the quote, and blocks checkout", async () => {
  cart.add({ product_id: "a", slug: "a", name: "عسل", thumb: null, unit_price: "100.00", regular_price: "100.00" }, 1);
  cart.add({ product_id: "b", slug: "b", name: "زيت", thumb: null, unit_price: "50.00", regular_price: "50.00" }, 2);
  vi.mocked(storeApi.quote).mockResolvedValue({
    items: [
      { product_id: "a", available: true, quantity: 1, slug: "a", name: "عسل", price: "120.00", regular_price: null, on_sale: false, in_stock: true, line_total: "120.00", thumb: null },
      { product_id: "b", available: false, quantity: 2, slug: "b", name: "زيت", price: null, regular_price: null, on_sale: false, in_stock: false, line_total: "0.00", thumb: null },
    ],
    subtotal: "120.00",
    shipping_fee: "0.00",
    total: "120.00",
  } as never);
  render(<CartView />);
  expect(await screen.findByText("غير متاح")).toBeDefined();
  expect(screen.getByText("السعر اتغير")).toBeDefined();
  expect(screen.getByRole("link", { name: /إتمام الطلب|كمّل الطلب|الدفع/ }).getAttribute("aria-disabled")).toBe("true");
  expect(cart.lines().find((l) => l.product_id === "a")?.unit_price).toBe("120.00");
});

it("star input follows RTL arrow keys, Home and End", () => {
  function Harness() {
    const [value, setValue] = useState(0);
    return <StarInput value={value} onChange={setValue} />;
  }
  render(<Harness />);
  const group = screen.getByRole("radiogroup");
  const checked = () => screen.getAllByRole("radio").findIndex((r) => r.getAttribute("aria-checked") === "true") + 1;
  fireEvent.keyDown(group, { key: "ArrowLeft" });
  expect(checked()).toBe(1);
  fireEvent.keyDown(group, { key: "ArrowLeft" });
  expect(checked()).toBe(2);
  fireEvent.keyDown(group, { key: "ArrowRight" });
  expect(checked()).toBe(1);
  fireEvent.keyDown(group, { key: "End" });
  expect(checked()).toBe(5);
  expect(document.activeElement).toBe(screen.getAllByRole("radio")[4]);
  fireEvent.keyDown(group, { key: "Home" });
  expect(checked()).toBe(1);
});

it("review form validates, sends, and shows the pending-moderation message", async () => {
  vi.mocked(storeApi.createReview).mockResolvedValue({ message: "تقييمك هيظهر بعد المراجعة" } as never);
  render(<ReviewForm slug="عسل" />);
  fireEvent.click(screen.getByRole("button", { name: "ابعت التقييم" }));
  expect(await screen.findByText("اختار عدد النجوم")).toBeDefined();
  expect(storeApi.createReview).not.toHaveBeenCalled();

  fireEvent.click(screen.getAllByRole("radio")[3]);
  fireEvent.change(screen.getByLabelText("اسمك"), { target: { value: "منى" } });
  fireEvent.change(screen.getByLabelText(/رأيك في المنتج/), { target: { value: "منتج ممتاز وطعمه حلو جداً" } });
  fireEvent.click(screen.getByRole("button", { name: "ابعت التقييم" }));
  expect(await screen.findByText(/تقييمك هيظهر بعد المراجعة/)).toBeDefined();
  expect(storeApi.createReview).toHaveBeenCalledWith("عسل", expect.objectContaining({ rating: 4, name: "منى", website: "" }));
});

it("signed-in shoppers review without a name field", () => {
  setAccountHint();
  render(<ReviewForm slug="x" />);
  expect(screen.queryByLabelText("اسمك")).toBeNull();
});

it("merges the guest wishlist once per session and keeps the server's union", async () => {
  wishlist.replace(["g1", "g2"]);
  vi.mocked(storeAccountApi.mergeWishlist).mockResolvedValue({ product_ids: ["g1", "g2", "s1"] } as never);
  await mergeGuestWishlist();
  expect(storeAccountApi.mergeWishlist).toHaveBeenCalledWith(["g1", "g2"]);
  expect(wishlist.ids()).toEqual(["g1", "g2", "s1"]);
  await mergeGuestWishlist();
  expect(storeAccountApi.mergeWishlist).toHaveBeenCalledTimes(1);
});

it("syncs a signed-in heart toggle and rolls it back when the server refuses", async () => {
  setAccountHint();
  vi.mocked(storeAccountApi.addToWishlist).mockRejectedValue(new Error("down"));
  expect(toggleWishlist("p9")).toBe(true);
  await waitFor(() => expect(storeAccountApi.addToWishlist).toHaveBeenCalledWith("p9"));
  await waitFor(() => expect(wishlist.has("p9")).toBe(false));

  clearAccountHint();
  await act(async () => {
    toggleWishlist("p8");
  });
  expect(wishlist.has("p8")).toBe(true);
  expect(storeAccountApi.addToWishlist).toHaveBeenCalledTimes(1);
});
