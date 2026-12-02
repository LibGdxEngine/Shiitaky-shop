"use client";

/**
 * A value persisted in localStorage and read with `useSyncExternalStore`: every tab shares it
 * (through the `storage` event), and the server snapshot is always `empty`, so the server HTML
 * never depends on what one visitor saved.
 */
export function createLocalStore<T>(key: string, parse: (raw: unknown) => T, empty: T) {
  const listeners = new Set<() => void>();
  let cache: { raw: string | null; value: T } = { raw: null, value: empty };

  function readRaw(): string | null {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function get(): T {
    const raw = readRaw();
    if (raw === cache.raw) return cache.value;
    let value = empty;
    if (raw) {
      try {
        value = parse(JSON.parse(raw));
      } catch {
        value = empty;
      }
    }
    cache = { raw, value };
    return value;
  }

  function set(value: T) {
    const raw = JSON.stringify(value);
    try {
      window.localStorage.setItem(key, raw);
    } catch {
      // Storage full or blocked: keep the value for this page view only.
    }
    cache = { raw: readRaw() === raw ? raw : cache.raw, value };
    listeners.forEach((listener) => listener());
  }

  function subscribe(listener: () => void) {
    listeners.add(listener);
    const onStorage = (event: StorageEvent) => {
      if (event.key === key || event.key === null) listener();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(listener);
      window.removeEventListener("storage", onStorage);
    };
  }

  return { get, set, subscribe, getServerSnapshot: () => empty };
}
