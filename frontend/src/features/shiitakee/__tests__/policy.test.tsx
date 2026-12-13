// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { storefrontApi } from "@/lib/api/storefront";
import PrivacyPolicyPage from "@/app/(store)/(shop)/privacy-policy/page";
import RefundPolicyPage from "@/app/(store)/(shop)/refund-policy/page";
import ShippingPolicyPage from "@/app/(store)/(shop)/shipping-policy/page";

vi.mock("@/lib/api/storefront", () => ({ storefrontApi: { settings: vi.fn() } }));

const settings = (over: Record<string, unknown> = {}) =>
  vi.mocked(storefrontApi.settings).mockResolvedValue({ whatsapp_number: "201026269640", free_shipping_threshold: "1500.00", ...over } as never);

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it.each([
  [PrivacyPolicyPage, "سياسة الخصوصية", "Privacy Policy"],
  [RefundPolicyPage, "سياسة الاسترجاع والاستبدال", "Refund & Return Policy"],
  [ShippingPolicyPage, "سياسة الشحن والتوصيل", "Shipping Policy"],
])("renders the policy in Arabic and English with the store's address and phone", async (Page, title, titleEn) => {
  settings();
  render(await Page());
  expect(screen.getByRole("heading", { level: 1, name: title })).toBeDefined();

  const arabic = within(screen.getByRole("region", { name: title }));
  expect(arabic.getByText(/مدينة العبور، الحي التاسع، منطقة عباس العقاد، القليوبية، مصر/)).toBeDefined();
  expect(arabic.getByRole("link", { name: "+20 104 470 5350" }).getAttribute("href")).toBe("tel:+201044705350");
  expect(arabic.getByRole("link", { name: "+20 102 626 9640" }).getAttribute("href")).toBe("https://wa.me/201026269640");

  const english = screen.getByRole("region", { name: titleEn });
  expect(english.getAttribute("lang")).toBe("en");
  expect(english.getAttribute("dir")).toBe("ltr");
  expect(within(english).getByText(/Obour City, Qalyubia, Egypt/)).toBeDefined();
  expect(within(english).getByRole("link", { name: "+20 104 470 5350" })).toBeDefined();

  // The other two policies are one click away; the page does not link itself.
  const others = within(screen.getByRole("navigation", { name: "سياسات المتجر" })).getAllByRole("link");
  expect(others).toHaveLength(2);
  expect(others.map((a) => a.textContent)).not.toContain(title);
});

it("states the confirmed refund terms", async () => {
  settings();
  render(await RefundPolicyPage());
  expect(screen.getByText(/within 14 days of the delivery date/)).toBeDefined();
  expect(screen.getByText(/within 30 days of\s+delivery/)).toBeDefined();
  expect(screen.getByText(/خلال 14 يوماً من تاريخ الاستلام، بشرط/)).toBeDefined();
});

it("prints the free-shipping threshold from Store settings, and drops the line when it is off", async () => {
  settings();
  const first = render(await ShippingPolicyPage());
  expect(screen.getByText(/الشحن مجاني للطلبات من 1,500 ج\.م/)).toBeDefined();
  expect(screen.getByText(/free for orders of EGP 1,500 or more/)).toBeDefined();
  expect(screen.getByText("Cairo and Giza: 1–3 business days.")).toBeDefined();
  expect(screen.getByText("All other governorates: 3–7 business days.")).toBeDefined();
  first.unmount();

  settings({ free_shipping_threshold: null });
  render(await ShippingPolicyPage());
  expect(screen.queryByText(/الشحن مجاني/)).toBeNull();
  expect(screen.queryByText(/Shipping is free/)).toBeNull();
});

it("omits the WhatsApp line when no number is set", async () => {
  settings({ whatsapp_number: "" });
  render(await PrivacyPolicyPage());
  expect(screen.queryByText(/واتساب: /)).toBeNull();
  expect(screen.getAllByRole("link", { name: "+20 104 470 5350" })).toHaveLength(2);
});
