// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiError } from "@/lib/api/client";
import { storeAccountApi, storeApi } from "@/lib/api/store";
import { clearAccountHint, setAccountHint } from "@/lib/account-hint";
import { CheckoutForm } from "../checkout/CheckoutForm";
import { SuccessView } from "../checkout/SuccessView";
import { cart } from "../cart/cart-store";
import type { Country } from "../forms/fields";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: vi.fn() }) }));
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
    mobile_pattern: "^01[0125]\\d{8}$",
    cities: [
      { id: "c-cairo", name_ar: "القاهرة" },
      { id: "c-giza", name_ar: "الجيزة" },
    ],
  },
  { iso2: "SA", name_ar: "السعودية", dial_code: "+966", mobile_pattern: "", cities: [{ id: "c-riyadh", name_ar: "الرياض" }] },
];

const honey = { product_id: "p-1", slug: "عسل", name: "عسل سدر", thumb: null, unit_price: "350.00", regular_price: "400.00" };
const quote = {
  items: [
    { product_id: "p-1", available: true, quantity: 2, slug: "عسل", name: "عسل سدر", price: "350.00", regular_price: "400.00", on_sale: true, in_stock: true, line_total: "700.00", thumb: null },
  ],
  subtotal: "700.00",
  shipping_fee: "0.00",
  total: "700.00",
};
const created = {
  reference: "SK-ABC123",
  items: [{ product_id: "p-1", name: "عسل سدر", unit_price: "350.00", regular_price: "400.00", quantity: 2, line_total: "700.00" }],
  subtotal: "700.00",
  shipping_fee: "0.00",
  total: "700.00",
  whatsapp_url: "https://wa.me/201000000000?text=SK-ABC123",
};

beforeEach(() => {
  vi.mocked(storeApi.quote).mockResolvedValue(quote as never);
  cart.add(honey, 2);
});

afterEach(() => {
  cleanup();
  cart.clear();
  localStorage.clear();
  sessionStorage.clear();
  clearAccountHint();
});

function fillForm() {
  fireEvent.change(screen.getByLabelText("الاسم بالكامل"), { target: { value: "سارة علي" } });
  fireEvent.change(screen.getByLabelText("رقم الموبايل"), { target: { value: "01012345678" } });
  fireEvent.change(screen.getByLabelText("المدينة / المحافظة"), { target: { value: "c-giza" } });
  fireEvent.change(screen.getByLabelText("العنوان"), { target: { value: "شارع التحرير، عمارة 5" } });
}

it("limits cities to the chosen country and resets the city when the country changes", () => {
  render(<CheckoutForm countries={countries} />);
  const city = screen.getByLabelText("المدينة / المحافظة") as HTMLSelectElement;
  expect([...city.options].map((o) => o.textContent)).toEqual(["اختار المدينة", "القاهرة", "الجيزة"]);
  fireEvent.change(city, { target: { value: "c-giza" } });
  fireEvent.change(screen.getByLabelText("الدولة"), { target: { value: "SA" } });
  expect(city.value).toBe("");
  expect([...city.options].map((o) => o.textContent)).toEqual(["اختار المدينة", "الرياض"]);
});

it("shows Arabic inline errors and does not submit an invalid form", async () => {
  render(<CheckoutForm countries={countries} />);
  fireEvent.change(screen.getByLabelText("رقم الموبايل"), { target: { value: "0123" } });
  fireEvent.click(screen.getByRole("button", { name: /تأكيد الطلب/ }));
  expect(await screen.findByText("اكتب الاسم بالكامل")).toBeDefined();
  expect(screen.getByText(/رقم الموبايل غير صحيح/)).toBeDefined();
  expect(screen.getByText("اختار المدينة", { selector: ".field-err" })).toBeDefined();
  expect(storeApi.createOrder).not.toHaveBeenCalled();
});

it("keeps the cart and idempotency key after a network error, so the retry reuses the key", async () => {
  vi.mocked(storeApi.createOrder)
    .mockRejectedValueOnce(new ApiError("down", 0, "network_error"))
    .mockResolvedValueOnce(created as never);
  render(<CheckoutForm countries={countries} />);
  await waitFor(() => expect(storeApi.quote).toHaveBeenCalled());
  fillForm();
  fireEvent.click(screen.getByRole("button", { name: /تأكيد الطلب/ }));
  expect(await screen.findByText(/مش هيتكرر الطلب/)).toBeDefined();
  expect(cart.lines()).toHaveLength(1);

  fireEvent.click(screen.getByRole("button", { name: /تأكيد الطلب/ }));
  await waitFor(() => expect(push).toHaveBeenCalledWith("/checkout/success?ref=SK-ABC123"));
  const [first, second] = vi.mocked(storeApi.createOrder).mock.calls.map(([body]) => body);
  expect(second.idempotency_key).toBe(first.idempotency_key);
  expect(first).toMatchObject({
    customer_name: "سارة علي",
    phone: "01012345678",
    country: "EG",
    city: "c-giza",
    items: [{ product_id: "p-1", quantity: 2 }],
  });
  expect(cart.lines()).toHaveLength(0);
  expect(sessionStorage.getItem("sk-checkout-key")).toBeNull();
  expect(JSON.parse(sessionStorage.getItem("sk-last-order")!)).toMatchObject({ reference: "SK-ABC123", opened: false });
});

it("shows the existing order on an idempotency conflict; only 'طلب جديد' makes a new key", async () => {
  vi.mocked(storeApi.createOrder).mockRejectedValue(
    new ApiError("conflict", 409, "idempotency_conflict", {}, { reference: "SK-OLD1" }),
  );
  render(<CheckoutForm countries={countries} />);
  fillForm();
  fireEvent.click(screen.getByRole("button", { name: /تأكيد الطلب/ }));
  expect(await screen.findByText("SK-OLD1")).toBeDefined();
  expect(screen.getByRole("link", { name: "عرض الطلب المسجّل" }).getAttribute("href")).toBe("/checkout/success?ref=SK-OLD1");
  const oldKey = sessionStorage.getItem("sk-checkout-key");
  expect(storeApi.createOrder).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "طلب جديد" }));
  expect(sessionStorage.getItem("sk-checkout-key")).not.toBe(oldKey);
  expect(storeApi.createOrder).toHaveBeenCalledTimes(1);
});

it("prefills a signed-in shopper from the profile and offers to save", async () => {
  setAccountHint();
  vi.mocked(storeAccountApi.profile).mockResolvedValue({
    email: "s@example.com",
    email_verified: false,
    first_name: "سارة",
    last_name: "علي",
    mobile: "+201112223334",
    country: "EG",
    city: "c-cairo",
    address: "مدينة نصر",
    signup_method: "email",
    complete: true,
  });
  render(<CheckoutForm countries={countries} />);
  await waitFor(() => expect((screen.getByLabelText("الاسم بالكامل") as HTMLInputElement).value).toBe("سارة علي"));
  expect((screen.getByLabelText("رقم الموبايل") as HTMLInputElement).value).toBe("01112223334");
  expect((screen.getByLabelText("المدينة / المحافظة") as HTMLSelectElement).value).toBe("c-cairo");
  expect(screen.getByLabelText("احفظ البيانات دي في حسابي")).toBeDefined();
});

it("success page opens WhatsApp once, then offers the button", async () => {
  const assign = vi.fn();
  vi.spyOn(window, "location", "get").mockReturnValue({ ...window.location, assign } as Location);
  sessionStorage.setItem(
    "sk-last-order",
    JSON.stringify({ reference: "SK-ABC123", whatsapp_url: created.whatsapp_url, total: "700.00", count: 2, opened: false }),
  );
  render(<SuccessView reference="SK-ABC123" whatsapp="201000000000" />);
  await waitFor(() => expect(assign).toHaveBeenCalledWith(created.whatsapp_url));
  expect(JSON.parse(sessionStorage.getItem("sk-last-order")!).opened).toBe(true);
  expect(screen.getByRole("link", { name: /ابعت الطلب على واتساب/ }).getAttribute("href")).toBe(created.whatsapp_url);

  cleanup();
  assign.mockClear();
  await act(async () => {
    render(<SuccessView reference="SK-ABC123" whatsapp="201000000000" />);
  });
  expect(assign).not.toHaveBeenCalled();
});
