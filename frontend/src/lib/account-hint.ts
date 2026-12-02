/**
 * `sk_auth=1` says "this browser has signed in before". It carries no personal data and is not a
 * credential: it only lets storefront code skip `/api/auth/session` for guests, who never have it.
 */
export const ACCOUNT_HINT_COOKIE = "sk_auth";

const MAX_AGE_S = 30 * 24 * 60 * 60;

/** Fired on `window` whenever the hint is set or cleared, so mounted islands (navbar) can follow. */
export const ACCOUNT_HINT_EVENT = "sk-auth-change";

function announce() {
  window.dispatchEvent(new Event(ACCOUNT_HINT_EVENT));
}

export function hasAccountHint(): boolean {
  if (typeof document === "undefined") return false;
  return document.cookie.split(";").some((part) => part.trim() === `${ACCOUNT_HINT_COOKIE}=1`);
}

export function setAccountHint() {
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `${ACCOUNT_HINT_COOKIE}=1; Path=/; Max-Age=${MAX_AGE_S}; SameSite=Lax${secure}`;
  announce();
}

export function clearAccountHint() {
  document.cookie = `${ACCOUNT_HINT_COOKIE}=; Path=/; Max-Age=0; SameSite=Lax`;
  announce();
}
