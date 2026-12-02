// @vitest-environment jsdom
import React from "react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { getSession } from "next-auth/react";
import { cart, MAX_QTY, useCartLines, type CartProduct } from "../cart/cart-store";
import { HeartToggle } from "../wishlist/HeartToggle";
import { wishlist } from "../wishlist/wishlist-store";
import { AccountSlot } from "../account/AccountSlot";
import { clearAccountHint, hasAccountHint, setAccountHint } from "@/lib/account-hint";

vi.mock("next-auth/react", () => ({ getSession: vi.fn() }));

// Node 25+ defines its own (disabled) `localStorage` global, which hides jsdom's; use jsdom's.
vi.stubGlobal("localStorage", (globalThis as unknown as { jsdom: { window: Window } }).jsdom.window.localStorage);

afterEach(() => {
  cleanup();
  cart.clear();
  wishlist.replace([]);
  localStorage.clear();
  clearAccountHint();
});

const honey: CartProduct = {
  product_id: "p-1",
  slug: "عسل-سدر",
  name: "عسل سدر",
  thumb: "http://media.test/p-1-320.webp",
  unit_price: "350.00",
  regular_price: "400.00",
};

function Lines() {
  const lines = useCartLines();
  return <output>{lines.map((l) => `${l.name}×${l.qty}`).join(",")}</output>;
}

it("persists the cart in localStorage, so it survives a reload", () => {
  cart.add(honey);
  cart.add(honey, 2);
  expect(JSON.parse(localStorage.getItem("sk-cart-v1")!)).toEqual([{ ...honey, qty: 3 }]);

  // A reload starts from storage alone.
  render(<Lines />);
  expect(screen.getByRole("status").textContent).toBe("عسل سدر×3");
});

it("clamps quantities, ignores corrupt storage and renders an empty cart on the server", () => {
  cart.add(honey, 500);
  expect(cart.lines()[0].qty).toBe(MAX_QTY);
  cart.setQty("p-1", 0);
  expect(cart.lines()[0].qty).toBe(1);

  localStorage.setItem("sk-cart-v1", "{not json");
  expect(cart.lines()).toEqual([]);
  localStorage.setItem("sk-cart-v1", JSON.stringify([{ product_id: "p-1", name: "عسل", qty: 2 }, { bogus: true }]));
  expect(cart.lines()).toMatchObject([{ product_id: "p-1", qty: 2 }]);
  expect(renderToString(<Lines />)).toBe("<output></output>");
});

it("follows changes made in another tab", () => {
  render(<Lines />);
  localStorage.setItem("sk-cart-v1", JSON.stringify([{ ...honey, qty: 4 }]));
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: "sk-cart-v1" }));
  });
  expect(screen.getByRole("status").textContent).toBe("عسل سدر×4");
});

it("keeps guest wishlist ids in localStorage, ready for a later server merge", () => {
  render(<HeartToggle productId="p-1" name="عسل سدر" />);
  const heart = screen.getByRole("button", { name: "أضف عسل سدر للمفضلة" });
  expect(heart.getAttribute("aria-pressed")).toBe("false");

  fireEvent.click(heart);
  expect(heart.getAttribute("aria-pressed")).toBe("true");
  expect(JSON.parse(localStorage.getItem("sk-wishlist-v1")!)).toEqual(["p-1"]);

  act(() => wishlist.replace(["p-1", "p-2", "p-2"]));
  expect(wishlist.ids()).toEqual(["p-1", "p-2"]);

  fireEvent.click(heart);
  expect(wishlist.ids()).toEqual(["p-2"]);
  expect(renderToString(<HeartToggle productId="p-2" name="x" />)).toContain('aria-pressed="false"');
});

it("gives guests a sign-in link and never asks NextAuth for a session", async () => {
  render(<AccountSlot />);
  expect(screen.getByRole("link", { name: "دخول" }).getAttribute("href")).toBe("/login");
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(getSession).not.toHaveBeenCalled();
});

it("reads the session once when the hint is set, and clears a stale hint", async () => {
  setAccountHint();
  vi.mocked(getSession).mockResolvedValueOnce({ expires: "", accessToken: "a", username: "amal" });
  render(<AccountSlot />);
  expect(await screen.findByRole("button", { name: "حسابي" })).toBeDefined();
  expect(screen.getByRole("button", { name: "حسابي" }).textContent).toBe("A");
  expect(getSession).toHaveBeenCalledTimes(1);
  cleanup();

  vi.mocked(getSession).mockResolvedValueOnce(null);
  render(<AccountSlot />);
  await waitFor(() => expect(hasAccountHint()).toBe(false));
  expect(screen.getByRole("link", { name: "دخول" })).toBeDefined();
});
