"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Top bar and sticky navbar; the navbar gains a shadow once the top bar scrolls away. Below
 * 1100px the section links fold behind a ☰ button (right, beside the logo); following a link,
 * Escape, or widening the window closes it.
 */
export function NavShell({ children }: { children: React.ReactNode }) {
  const [stuck, setStuck] = useState(false);
  const [menu, setMenu] = useState(false);
  /* Opened from the keyboard (click with detail 0): the links appear at once, no stagger. */
  const [instant, setInstant] = useState(false);
  const topbar = useRef<HTMLDivElement>(null);
  const burger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!menu) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMenu(false);
      burger.current?.focus();
    };
    const wide = window.matchMedia("(min-width: 1101px)");
    const onWide = () => wide.matches && setMenu(false);
    document.addEventListener("keydown", onKey);
    wide.addEventListener("change", onWide);
    return () => {
      document.removeEventListener("keydown", onKey);
      wide.removeEventListener("change", onWide);
    };
  }, [menu]);

  useEffect(() => {
    const el = topbar.current;
    if (!el || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(([entry]) => setStuck(!entry.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <>
      <div id="top" className="topbar" ref={topbar}>
        الدفع عند الاستلام · توصيل لكل محافظات مصر لحد باب البيت
      </div>
      <nav
        className={`nav${stuck ? " is-stuck" : ""}${menu ? " is-menu-open" : ""}${instant ? " is-instant" : ""}`}
        aria-label="التنقل الرئيسي"
      >
        <div
          className="wrap nav-in"
          onClick={(event) => {
            if ((event.target as HTMLElement).closest(".nav-links a")) setMenu(false);
          }}
        >
          <button
            ref={burger}
            type="button"
            className="icon-btn nav-burger"
            aria-label={menu ? "اقفل القائمة" : "القائمة"}
            aria-expanded={menu}
            aria-controls="nav-links"
            onClick={(event) => {
              setInstant(event.detail === 0);
              setMenu((open) => !open);
            }}
          >
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round">
              {menu ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
            </svg>
          </button>
          {children}
        </div>
      </nav>
    </>
  );
}
