"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ACCOUNT_HINT_EVENT, clearAccountHint, hasAccountHint } from "@/lib/account-hint";
import { UserIcon } from "../ui/icons";

/**
 * The navbar account slot, a fixed 36×36 circle. Guests (no `sk_auth` hint) get a sign-in link
 * and this island makes no request at all. With the hint it loads NextAuth lazily and reads the
 * session once; a stale hint (no live session) is cleared. Signed in, it opens the account menu.
 * The API client (and NextAuth) load only on demand, so guests download neither.
 */
export function AccountSlot() {
  const [initial, setInitial] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  /* Runs on mount and again whenever the hint changes (sign-in or sign-out without a reload). */
  useEffect(() => {
    let live = true;
    const check = () => {
      if (!hasAccountHint()) {
        setInitial(null);
        return;
      }
      void import("next-auth/react")
        .then(({ getSession }) => getSession())
        .then((session) => {
          if (!live) return;
          if (session?.accessToken && !session.sessionExpired) {
            setInitial((session.username || session.email || "؟").trim().charAt(0).toUpperCase());
            void import("./session").then(({ mergeGuestWishlist }) => mergeGuestWishlist());
          } else {
            clearAccountHint();
          }
        })
        .catch(() => undefined);
    };
    check();
    window.addEventListener(ACCOUNT_HINT_EVENT, check);
    return () => {
      live = false;
      window.removeEventListener(ACCOUNT_HINT_EVENT, check);
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!initial) {
    return (
      <a className="acct" href="/login" aria-label="دخول">
        <UserIcon />
      </a>
    );
  }
  return (
    <div className="acct-wrap" ref={root}>
      <button
        ref={trigger}
        type="button"
        className="acct is-user"
        aria-label="حسابي"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {initial}
      </button>
      {open ? (
        <div className="acct-menu" role="menu" aria-label="حسابي">
          <Link role="menuitem" href="/account/orders">
            طلباتي
          </Link>
          <a role="menuitem" href="/wishlist">
            المفضلة
          </a>
          <a role="menuitem" href="/account">
            بيانات الحساب
          </a>
          <button role="menuitem" type="button" onClick={() => void import("./session").then(({ signOutStore }) => signOutStore())}>
            خروج
          </button>
        </div>
      ) : null}
    </div>
  );
}
