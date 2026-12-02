"use client";

import { useSyncExternalStore } from "react";
import { ACCOUNT_HINT_EVENT, hasAccountHint } from "@/lib/account-hint";

function subscribe(onChange: () => void) {
  window.addEventListener(ACCOUNT_HINT_EVENT, onChange);
  return () => window.removeEventListener(ACCOUNT_HINT_EVENT, onChange);
}

/** Whether this browser carries the sign-in hint; always false on the server (no mismatch). */
export function useAccountHint(): boolean {
  return useSyncExternalStore(subscribe, hasAccountHint, () => false);
}
