"use client";

import Link from "next/link";
import { signOut } from "next-auth/react";

export function Rail({ user }: { user: { name: string } }) {
  return (
    <aside className="sticky top-0 flex h-screen w-[76px] flex-shrink-0 flex-col items-center gap-2.5 border-l border-line bg-white py-5">
      <Link href="/" className="flex items-baseline text-[22px] font-bold">
        و<span className="inline-block h-1.5 w-1.5 rounded-full bg-amber" />
      </Link>
      <div className="flex-1" />
      <Link href="/dashboard/billing" className="text-xs text-muted hover:text-ink">
        الباقات
      </Link>
      <button
        onClick={() => signOut({ callbackUrl: "/login" })}
        title="تسجيل الخروج"
        className="flex h-[42px] w-[42px] items-center justify-center rounded-full bg-violet text-sm font-semibold text-white"
      >
        {(user.name || "?").charAt(0).toUpperCase()}
      </button>
    </aside>
  );
}
