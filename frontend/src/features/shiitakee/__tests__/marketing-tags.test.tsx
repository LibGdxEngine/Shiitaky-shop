import { isValidElement, type ReactElement, type ReactNode } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { MarketingTags } from "../MarketingTags";

afterEach(() => vi.unstubAllEnvs());

/** Flattens the returned tree into the props of each next/script element. */
function scripts(node: ReactNode): { src?: string; id?: string; children?: string }[] {
  if (!isValidElement(node)) return [];
  const el = node as ReactElement<{ children?: ReactNode; src?: string; id?: string }>;
  if (typeof el.props.children === "string" || el.props.src) return [el.props as { src?: string; id?: string; children?: string }];
  const kids = Array.isArray(el.props.children) ? el.props.children : [el.props.children];
  return kids.flatMap(scripts);
}

it("renders nothing without measurement IDs", () => {
  vi.stubEnv("GA_MEASUREMENT_ID", "");
  vi.stubEnv("META_PIXEL_ID", "");
  expect(MarketingTags()).toBeNull();
});

it("loads GA4 and the Meta Pixel when their IDs are set", () => {
  vi.stubEnv("GA_MEASUREMENT_ID", "G-ABC123");
  vi.stubEnv("META_PIXEL_ID", "1234567890");
  const out = scripts(MarketingTags());
  expect(out.find((s) => s.src)?.src).toBe("https://www.googletagmanager.com/gtag/js?id=G-ABC123");
  expect(out.find((s) => s.id === "ga4")?.children).toContain("gtag('config','G-ABC123')");
  expect(out.find((s) => s.id === "meta-pixel")?.children).toContain("fbq('init','1234567890')");
});

it("ignores an ID that is not a plain token, so it cannot inject script", () => {
  vi.stubEnv("GA_MEASUREMENT_ID", "G-1');alert(1);//");
  vi.stubEnv("META_PIXEL_ID", "");
  expect(MarketingTags()).toBeNull();
});
