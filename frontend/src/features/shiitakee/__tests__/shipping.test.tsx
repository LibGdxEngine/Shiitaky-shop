// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { storeApi } from "@/lib/api/store";
import { CartView } from "../cart/CartView";
import { FreeShippingBar } from "../cart/FreeShippingBar";
import { cart } from "../cart/cart-store";
import { shippingCity } from "../cart/shipping-city";
import type { Quote } from "../cart/useCartQuote";
import { CheckoutForm } from "../checkout/CheckoutForm";
import { saveLastOrder } from "../checkout/order-session";
import { SuccessView } from "../checkout/SuccessView";
import type { Country } from "../forms/fields";
import { announcementLines, DEFAULT_ANNOUNCEMENTS } from "../shell/announcements";
import { NavShell } from "../shell/NavShell";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
vi.mock("@/lib/api/store", () => ({
  storeApi: { quote: vi.fn(), createOrder: vi.fn() },
  storeAccountApi: { profile: vi.fn() },
}));

const jsdomWindow = (globalThis as unknown as { jsdom: { window: Window } }).jsdom.window;
vi.stubGlobal("localStorage", jsdomWindow.localStorage);
vi.stubGlobal("sessionStorage", jsdomWindow.sessionStorage);

const countries: Country[] = [
  {
    iso2: "EG",
    name_ar: "مصر",
    dial_code: "+20",
    mobile_pattern: "",
    cities: [
      { id: "c-cairo", name_ar: "القاهرة" },
      { id: "c-giza", name_ar: "الجيزة" },
    ],
  },
];
const honey = { product_id: "p-1", slug: "عسل", name: "عسل سدر", thumb: null, unit_price: "350.00", regular_price: "350.00" };
const line = { product_id: "p-1", available: true, quantity: 2, slug: "عسل", name: "عسل سدر", price: "350.00", regular_price: "350.00", on_sale: false, in_stock: true, line_total: "700.00", thumb: null };
const quoteOf = (extra: Partial<Quote>): Quote => ({
  items: [line],
  subtotal: "700.00",
  shipping_fee: "50.00",
  shipping_waived: false,
  total: "750.00",
  free_shipping_threshold: "1500.00",
  free_shipping_remaining: "800.00",
  ...extra,
});

beforeEach(() => {
  vi.mocked(storeApi.quote).mockImplementation(((body: { city?: string }) =>
    Promise.resolve(body.city === "c-giza" ? quoteOf({ shipping_fee: "80.00", total: "780.00" }) : quoteOf({}))) as never);
  cart.add(honey, 2);
});

afterEach(() => {
  cleanup();
  cart.clear();
  localStorage.clear();
  sessionStorage.clear();
  vi.clearAllMocks();
});

it("re-quotes the cart with the chosen city and shows that city's fee", async () => {
  render(<CartView countries={countries} />);
  await waitFor(() => expect(screen.getByText("50 ج.م")).toBeTruthy());
  expect(vi.mocked(storeApi.quote).mock.lastCall?.[0]).not.toHaveProperty("city");
  expect(screen.getByText(/اختار مدينتك عشان يتحسب/)).toBeTruthy();

  fireEvent.change(screen.getByLabelText("المدينة / المحافظة"), { target: { value: "c-giza" } });
  await waitFor(() => expect(screen.getByText("80 ج.م")).toBeTruthy());
  expect(vi.mocked(storeApi.quote).mock.lastCall?.[0]).toMatchObject({ city: "c-giza" });
  expect(shippingCity.get()).toEqual({ country: "EG", city: "c-giza" });
  expect(screen.queryByText(/اختار مدينتك عشان يتحسب/)).toBeNull();
});

it("carries the cart's city into checkout and quotes with it", async () => {
  shippingCity.set({ country: "EG", city: "c-giza" });
  render(<CheckoutForm countries={countries} />);
  expect((screen.getByLabelText("المدينة / المحافظة") as HTMLSelectElement).value).toBe("c-giza");
  await waitFor(() => expect(screen.getByText("80 ج.م")).toBeTruthy());

  fireEvent.change(screen.getByLabelText("المدينة / المحافظة"), { target: { value: "c-cairo" } });
  await waitFor(() => expect(vi.mocked(storeApi.quote).mock.lastCall?.[0]).toMatchObject({ city: "c-cairo" }));
});

it("shows what is left for free shipping, then congratulates once it is reached", () => {
  const { rerender } = render(<FreeShippingBar quote={quoteOf({})} />);
  expect(screen.getByRole("status").textContent).toContain("باقي 800 ج.م");
  expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("47");

  rerender(<FreeShippingBar quote={quoteOf({ shipping_fee: "0.00", shipping_waived: true, free_shipping_remaining: "0.00" })} />);
  expect(screen.getByRole("status").textContent).toContain("شحن طلبك مجاني");

  rerender(<FreeShippingBar quote={quoteOf({ free_shipping_threshold: null, free_shipping_remaining: null })} />);
  expect(screen.queryByRole("status")).toBeNull();
});

it("builds the top bar from the owner's lines plus the free-shipping offer", () => {
  expect(announcementLines({ announcement_text: " خصم 10% على المكملات \n\nاستشارة مجانية", free_shipping_threshold: "1500.00" })).toEqual([
    "خصم 10% على المكملات",
    "استشارة مجانية",
    "شحن مجاني للطلبات من 1,500 ج.م",
  ]);
  expect(announcementLines({ announcement_text: "", free_shipping_threshold: null })).toEqual(DEFAULT_ANNOUNCEMENTS);
  expect(announcementLines({})).toEqual(DEFAULT_ANNOUNCEMENTS);
});

it("renders the ticker twice for a seamless loop, with the copy hidden from assistive tech", () => {
  render(
    <NavShell announcements={["رسالة أولى", "رسالة تانية"]}>
      <span>nav</span>
    </NavShell>,
  );
  const groups = document.querySelectorAll(".topbar .ticker-group");
  expect(groups).toHaveLength(2);
  expect(groups[0].getAttribute("aria-hidden")).toBeNull();
  expect(groups[1].getAttribute("aria-hidden")).toBe("true");
  expect(groups[0].textContent).toBe("رسالة أولىرسالة تانية");
});

it("shows an itemised receipt on the success page", () => {
  saveLastOrder({
    reference: "SK-ABC123",
    whatsapp_url: "https://wa.me/201000000000?text=SK-ABC123",
    total: "780.00",
    count: 2,
    opened: true,
    subtotal: "700.00",
    shipping_fee: "80.00",
    shipping_waived: false,
    items: [{ name: "عسل سدر", quantity: 2, line_total: "700.00" }],
  });
  render(<SuccessView reference="SK-ABC123" whatsapp="201000000000" />);
  const receipt = screen.getByLabelText("إيصال الطلب");
  expect(receipt.textContent).toContain("عسل سدر × 2");
  expect(receipt.textContent).toContain("700 ج.م");
  expect(receipt.textContent).toContain("80 ج.م");
  expect(receipt.textContent).toContain("780 ج.م");
});
