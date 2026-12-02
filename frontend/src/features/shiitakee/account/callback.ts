/** Only same-site paths are allowed as a post-login destination (no `//host` or `/\host`). */
export function safeCallback(raw: string | null | undefined, fallback = "/"): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return fallback;
  return raw;
}
