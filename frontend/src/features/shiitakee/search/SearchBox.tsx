"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useDebounce } from "@/hooks/useDebounce";
import type { components } from "@/lib/api/generated";
import { fmt, price, productHref } from "../format";
import { SearchIcon } from "../ui/icons";

type Result = components["schemas"]["SearchResult"];

const MIN_LENGTH = 2;
const DEBOUNCE_MS = 250;

/**
 * Navbar product search: an ARIA 1.2 combobox with live results. Without JS it is a plain GET
 * form to /search. The API client loads on the first query, so pages that never search skip it.
 */
export function SearchBox() {
  const id = useId();
  const listId = `${id}-list`;
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<{ q: string; results: Result[]; failed: boolean }>({ q: "", results: [], failed: false });
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const root = useRef<HTMLFormElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const debounced = useDebounce(query.trim(), DEBOUNCE_MS);

  /* Results are keyed by the query they answer, so "loading" and "idle" are derived, not set. */
  const searching = debounced.length >= MIN_LENGTH;
  const status = !searching ? "idle" : found.q !== debounced ? "loading" : found.failed ? "error" : "done";
  const results = searching && found.q === debounced ? found.results : [];

  useEffect(() => {
    if (debounced.length < MIN_LENGTH) return;
    const controller = new AbortController();
    import("@/lib/api/store")
      .then(({ storeApi }) => storeApi.search(debounced, 8, controller.signal))
      .then((data) => {
        setFound({ q: debounced, results: data.results, failed: false });
        setActive(-1);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFound({ q: debounced, results: [], failed: true });
      });
    return () => controller.abort();
  }, [debounced]);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    return () => document.removeEventListener("pointerdown", onPointer);
  }, [open]);

  const showList = open && query.trim().length >= MIN_LENGTH && status !== "idle";
  const allHref = `/search?q=${encodeURIComponent(query.trim())}`;
  /* The last option is "all results", so the list always has something to move to. */
  const optionCount = results.length + 1;

  const go = (href: string) => {
    setOpen(false);
    window.location.assign(href);
  };

  const onKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      if (open) {
        event.preventDefault();
        setOpen(false);
        setActive(-1);
      } else {
        setQuery("");
      }
      return;
    }
    if (!showList) {
      if (event.key === "ArrowDown") setOpen(true);
      return;
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => (i + 1) % optionCount);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => (i <= 0 ? optionCount - 1 : i - 1));
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      go(active < results.length ? productHref(results[active].slug ?? "") : allHref);
    }
  };

  return (
    <form className="search" role="search" action="/search" method="get" ref={root}>
      <label className="sr-only" htmlFor={`${id}-q`}>
        ابحث عن منتج
      </label>
      <SearchIcon />
      <input
        ref={input}
        id={`${id}-q`}
        name="q"
        type="search"
        placeholder="ابحث عن عسل، ماتشا، مكملات…"
        autoComplete="off"
        enterKeyHint="search"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={showList}
        aria-controls={listId}
        aria-activedescendant={showList && active >= 0 ? `${id}-opt-${active}` : undefined}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
      />
      <div className="search-pop" hidden={!showList}>
        <ul id={listId} role="listbox" aria-label="نتائج البحث">
          {results.map((r, i) => (
            <li
              key={r.id}
              id={`${id}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "is-active" : undefined}
              onPointerDown={(event) => event.preventDefault()}
              onClick={() => go(productHref(r.slug ?? ""))}
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- a 320px Django rendition */}
              {r.thumb ? <img src={r.thumb} alt="" width={44} height={44} loading="lazy" /> : <span className="search-ph" />}
              <span className="search-name">{r.name}</span>
              <span className="search-price">
                {fmt(price(r.price))} <i>ج.م</i>
              </span>
            </li>
          ))}
          <li
            id={`${id}-opt-${results.length}`}
            role="option"
            aria-selected={active === results.length}
            className={`search-all${active === results.length ? " is-active" : ""}`}
            onPointerDown={(event) => event.preventDefault()}
            onClick={() => go(allHref)}
          >
            {status === "loading" && !results.length
              ? "بندوّر…"
              : status === "error"
                ? "البحث مش متاح دلوقتي، جرّب صفحة البحث"
                : results.length
                  ? `كل النتائج لـ «${query.trim()}»`
                  : `لا توجد نتائج لـ «${query.trim()}» · افتح صفحة البحث`}
          </li>
        </ul>
      </div>
      <div className="sr-only" role="status" aria-live="polite">
        {status === "done" && open ? `${results.length} نتيجة` : ""}
      </div>
    </form>
  );
}
