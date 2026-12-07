import { fmt, price } from "../format";

/** Shown when the shop owner has not written any announcement in Store settings. */
export const DEFAULT_ANNOUNCEMENTS = ["الدفع عند الاستلام", "توصيل لكل محافظات مصر لحد باب البيت"];

/**
 * The top bar's messages: the owner's lines (one per line in Store settings), plus the
 * free-shipping offer while its threshold is on.
 */
export function announcementLines(settings: {
  announcement_text?: string | null;
  free_shipping_threshold?: string | null;
}): string[] {
  const lines = (settings.announcement_text ?? "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  const messages = lines.length ? lines : [...DEFAULT_ANNOUNCEMENTS];
  const threshold = price(settings.free_shipping_threshold ?? "");
  if (threshold > 0) messages.push(`شحن مجاني للطلبات من ${fmt(threshold)} ج.م`);
  return messages;
}
