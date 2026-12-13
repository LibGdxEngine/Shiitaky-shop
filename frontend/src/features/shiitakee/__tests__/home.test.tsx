// @vitest-environment jsdom
import React from "react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { HomeView } from "../home/HomeView";
import { resetShopTab } from "../home/shop-tab";
import { resetShopTabsCache } from "../home/ShopTabs";
import { StoreShell } from "../shell/StoreShell";
import { cart } from "../cart/cart-store";
import { splitName } from "../format";
import { homeFixture as home, statsFixture as stats } from "./fixtures/home";

// next/image needs the Next runtime; a plain <img> is enough to test behaviour.
vi.mock("next/image", () => ({
  default: (props: Record<string, unknown>) => {
    const img = { ...props };
    delete img.unoptimized;
    delete img.fetchPriority;
    return React.createElement("img", img);
  },
}));
// Node 25+ defines its own (disabled) `localStorage` global, which hides jsdom's; use jsdom's.
vi.stubGlobal("localStorage", (globalThis as unknown as { jsdom: { window: Window } }).jsdom.window.localStorage);

/** What `/shop-tabs` serves: every tab after the first, keyed by tab. */
const laterTabs = () => Object.fromEntries(home.tabs.slice(1).map((t) => [t.key, t.products]));
const fetchMock = vi.fn<(url: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(async () => new Response(JSON.stringify(laterTabs()), { status: 200 }));
vi.stubGlobal("fetch", fetchMock);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  resetShopTab();
  resetShopTabsCache();
  fetchMock.mockClear();
  cart.clear();
  localStorage.clear();
});

/** The landing page as the (shop) layout and page compose it. */
const Page = () => (
  <StoreShell whatsapp={home.settings.whatsapp_number}>
    <HomeView home={home} stats={stats} />
  </StoreShell>
);

const tab = (key: string) => home.tabs.find((t) => t.key === key)!;
const heroLabel = (i: number) => {
  const { title, size } = splitName(home.hero[i].name);
  return `${title} ${size}`;
};
const cardNames = () =>
  within(screen.getByRole("tabpanel"))
    .getAllByRole("heading", { level: 3 })
    .map((h) => h.textContent);
const showcase = () => screen.getByRole("region", { name: "منتجات مختارة" });

it("leads with products: a product showcase and the catalogue stats, not a consultation pitch", () => {
  render(<Page />);
  const first = splitName(home.hero[0].name);
  expect(first).toEqual({ title: "الشيلاجيت سائل", size: "30 مل" });
  expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("مكملات صحية طبيعية");
  expect(within(showcase()).getByRole("heading", { level: 2 }).textContent).toContain(first.title);
  expect(screen.getByRole("button", { name: `أضف ${first.title} للسلة` })).toBeDefined();
  expect(screen.getByText("منتج طبيعي").previousElementSibling?.textContent).toBe(String(stats.products));
  expect(screen.getByText("منتج عليه خصم").previousElementSibling?.textContent).toBe(String(stats.offers));
  expect(screen.getByText("قسم").previousElementSibling?.textContent).toBe(String(home.categories.length));
});

it("does not start the carousel timer in server HTML, where its end could be missed before hydration", () => {
  const html = renderToString(<Page />);
  /* The showcase holds the LCP photo, so it has no entrance animation (Phase 7). */
  expect(html).toContain('class="showcase"');
  expect(html).not.toContain("is-playing");

  render(<Page />);
  expect(showcase().className).toContain("is-playing");
});

it("stops auto-advancing once the visitor picks a product, and says so on the control", () => {
  render(<Page />);
  expect(screen.getByRole("button", { name: "إيقاف العرض التلقائي" })).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: heroLabel(2) }));
  expect(showcase().className).not.toContain("is-playing");
  expect(screen.getByRole("button", { name: "تشغيل العرض التلقائي" })).toBeDefined();
  expect(screen.getByRole("button", { name: heroLabel(2) }).getAttribute("aria-pressed")).toBe("true");
});

it("shows \"added\" only for the product that was added, even after leaving the slide and coming straight back", () => {
  vi.useFakeTimers();
  render(<Page />);
  const add = () => showcase().querySelector(".add")!;
  const goTo = (i: number) => {
    fireEvent.click(screen.getByRole("button", { name: heroLabel(i) }));
    act(() => {
      vi.advanceTimersByTime(150);
    });
  };
  const button = add();

  fireEvent.click(button);
  expect(add().className).toContain("is-added");

  goTo(2);
  expect(add()).toBe(button);
  expect(add().getAttribute("aria-label")).toBe(`أضف ${splitName(home.hero[2].name).title} للسلة`);
  expect(add().className).not.toContain("is-added");

  goTo(0);
  expect(add().getAttribute("aria-label")).toBe(`أضف ${splitName(home.hero[0].name).title} للسلة`);
  expect(add().className).not.toContain("is-added");
});

it("shows the first tab's products and swaps the grid when another tab is chosen", async () => {
  render(<Page />);
  expect(cardNames()).toEqual(tab("best").products.map((p) => p.name));

  const nuts = tab("المكسرات");
  fireEvent.click(screen.getByRole("tab", { name: nuts.label }));
  expect(screen.getByRole("tab", { name: nuts.label }).getAttribute("aria-selected")).toBe("true");
  await waitFor(() => expect(cardNames()).toEqual(nuts.products.map((p) => p.name)));
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(String(fetchMock.mock.calls[0][0])).toBe("/shop-tabs");
  expect(screen.getByRole("link", { name: `كل منتجات قسم ${nuts.category!.name}` }).getAttribute("href")).toBe(
    `/categories/${encodeURIComponent(nuts.category!.slug!)}`,
  );
});

it("moves between tabs with the arrow keys in RTL order", () => {
  render(<Page />);
  const tabs = home.tabs;
  const first = screen.getByRole("tab", { name: tabs[0].label });
  first.focus();
  fireEvent.keyDown(first, { key: "ArrowLeft" });
  expect(screen.getByRole("tab", { name: tabs[1].label }).getAttribute("aria-selected")).toBe("true");
  expect(document.activeElement).toBe(screen.getByRole("tab", { name: tabs[1].label }));
  fireEvent.keyDown(document.activeElement!, { key: "ArrowRight" });
  fireEvent.keyDown(document.activeElement!, { key: "ArrowRight" });
  expect(screen.getByRole("tab", { name: tabs[tabs.length - 1].label }).getAttribute("aria-selected")).toBe("true");
});

it("server-renders only the first tab; later tabs stay out of the page payload", () => {
  const html = renderToString(<Page />);
  const first = new Set(tab("best").products.map((p) => p.slug));
  const later = home.tabs.slice(1).flatMap((t) => t.products).filter((p) => !first.has(p.slug));
  expect(later.length).toBeGreaterThan(0);
  for (const p of later) expect(html).not.toContain(`href="/products/${encodeURIComponent(p.slug!)}"`);
});

it("shows placeholders while a later tab loads, and a retry when loading fails", async () => {
  fetchMock.mockImplementationOnce(async () => new Response("", { status: 502 }));
  render(<Page />);
  const nuts = tab("المكسرات");
  fireEvent.click(screen.getByRole("tab", { name: nuts.label }));
  expect(screen.getByRole("tabpanel").getAttribute("aria-busy")).toBe("true");
  const retry = await screen.findByRole("button", { name: "حاول تاني" });
  fireEvent.click(retry);
  await waitFor(() => expect(cardNames()).toEqual(nuts.products.map((p) => p.name)));
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it("selects the offers tab from the hero call to action", () => {
  render(<Page />);
  fireEvent.click(screen.getByRole("link", { name: "شوف العروض" }));
  expect(screen.getByRole("tab", { name: tab("offers").label }).getAttribute("aria-selected")).toBe("true");
});

it("counts every add and announces it, including the same product twice", () => {
  render(<Page />);
  const product = tab("best").products[0];
  const add = screen.getByRole("button", { name: `أضف ${product.name} للسلة` });

  fireEvent.click(add);
  expect(screen.getByRole("button", { name: "السلة، 1 منتج" })).toBeDefined();
  /* The navbar search has its own live region; the cart announcer is the other one. */
  const announcer = () => screen.getAllByRole("status").find((s) => !s.closest(".search"))!;
  const first = announcer().textContent;
  expect(first).toContain(product.name);

  fireEvent.click(add);
  expect(screen.getByRole("button", { name: "السلة، 2 منتج" })).toBeDefined();
  expect(announcer().textContent).not.toBe(first);
});

it("updates the WhatsApp link at once and lets the visible preview follow after its crossfade", () => {
  vi.useFakeTimers();
  render(<Page />);
  const preview = () => document.querySelector(".wa-text")!;
  expect(preview().textContent).toBe("عايز استشارة عن: القولون والهضم");

  fireEvent.click(screen.getByRole("button", { name: "مناعة" }));
  expect(screen.getByRole("button", { name: "مناعة" }).getAttribute("aria-pressed")).toBe("true");
  const href = screen.getByRole("link", { name: "ابدأ استشارتك على واتساب" }).getAttribute("href")!;
  expect(href.startsWith(`https://wa.me/${home.settings.whatsapp_number}?text=`)).toBe(true);
  expect(decodeURIComponent(href)).toContain("عايز استشارة عن: مناعة");
  expect(preview().textContent).toBe("عايز استشارة عن: القولون والهضم");
  expect(preview().className).toContain("is-swapping");

  act(() => {
    vi.advanceTimersByTime(120);
  });
  expect(preview().textContent).toBe("عايز استشارة عن: مناعة");
  expect(preview().className).not.toContain("is-swapping");
});

it("links every product and category inside the site, never to the old shop domain", () => {
  const html = renderToString(<Page />);
  expect(html).not.toMatch(/shiitakee\.com/);
  for (const p of tab("best").products) expect(html).toContain(`href="/products/${encodeURIComponent(p.slug!)}"`);
  for (const c of home.categories) expect(html).toContain(`href="/categories/${encodeURIComponent(c.slug!)}"`);
});

it("shows the honey offer from the payload and jumps to the honey tab", async () => {
  render(<Page />);
  expect(screen.getByText(/21 نوع عسل طبيعي/)).toBeDefined();
  fireEvent.click(screen.getByRole("link", { name: "شوفي أنواع العسل" }));
  expect(screen.getByRole("tab", { name: "عسل طبيعى" }).getAttribute("aria-selected")).toBe("true");
  await waitFor(() => expect(cardNames()).toEqual(home.honey.map((p) => p.name)));
});

it("renders an empty payload without crashing (the backend-less build fallback)", () => {
  const empty = { ...home, hero: [], categories: [], tabs: [], honey: [], posts: [] };
  render(
    <StoreShell whatsapp="">
      <HomeView home={empty} stats={{ products: 0, offers: 0 }} />
    </StoreShell>,
  );
  expect(screen.getByRole("heading", { level: 1 })).toBeDefined();
  expect(screen.queryByRole("tablist")).toBeNull();
});

it("shows the Egyptian address and phone in the footer, and links the three policy pages", () => {
  const { container } = render(<Page />);
  // The founder quote has a <footer> too, so pick the site footer by its class.
  const footer = within(container.querySelector<HTMLElement>("footer.foot")!);
  expect(footer.getByText(/مدينة العبور، الحي التاسع، منطقة عباس العقاد، القليوبية، مصر/)).toBeDefined();
  expect(footer.getByRole("link", { name: /هاتف/ }).getAttribute("href")).toBe("tel:+201044705350");
  expect(footer.getByRole("link", { name: "الشحن والتوصيل" }).getAttribute("href")).toBe("/shipping-policy");
  expect(footer.getByRole("link", { name: "الاسترجاع" }).getAttribute("href")).toBe("/refund-policy");
  expect(footer.getByRole("link", { name: "الخصوصية" }).getAttribute("href")).toBe("/privacy-policy");
});
