"use client";

import { useEffect } from "react";

const HOST_SELECTOR = "[data-mudrik-widget]";
const STYLE_ID = "sk-mudrik-skin";

/**
 * The widget's host box is fixed in a corner at the top z-index and sized to fit the chat panel even
 * while that panel is closed (it is only visibility: hidden). The host itself then swallows every click
 * in a ~368px x 80vh strip, e.g. over the navbar search. Only the parts a visitor can see take pointer
 * events here: the launcher, the proactive teaser, and the panel while open. The widget's own mobile
 * rule that disables the launcher behind the open panel is more specific, so it still applies.
 *
 * The rest re-skins it in the store palette (store.css) instead of the colour set in the Mudrik
 * dashboard. Later :host declarations win over the widget's own, which share the same specificity.
 */
function skinCss(fontFamily: string): string {
  return `
:host {
  pointer-events: none;
  font-family: ${fontFamily};
  --ha-primary: #48511A;
  --ha-on-primary: #FFF4DF;
  --ha-bg: #FFFFFF;
  --ha-thread: #FFFBF2;
  --ha-text: #262B10;
  --ha-muted: #5E6340;
  --ha-line: #E9DEC3;
  --ha-agent: #EEF2D3;
  --ha-field: #FFFBF2;
  --ha-soft: rgba(127, 139, 38, 0.16);
  --ha-accent-text: #66701E;
  --ha-head-bg: linear-gradient(135deg, #48511A 0%, #343A12 100%);
  --ha-head-fg: #FFF4DF;
  --ha-head-line: transparent;
  --ha-c2: #C6D680;
  --ha-c3: #EEF2D3;
  --ha-c4: #C9A24B;
  --ha-c5: #7F8B26;
  --ha-deep: #343A12;
  --ha-glow: rgba(127, 139, 38, 0.45);
  --ha-ring: rgba(198, 214, 128, 0.6);
}
.ha-launcher, .ha-teaser, :host(.ha-open) .ha-panel { pointer-events: auto; }
.ha-launcher {
  background: #C6D680;
  color: #343A12;
  box-shadow: 0 10px 28px -10px rgba(52, 58, 18, 0.55), 0 0 0 1px rgba(52, 58, 18, 0.12);
}
.ha-launcher:focus-visible { outline-color: #343A12; }
`;
}

/** The storefront's body font, resolved here because the next/font variables live on the layout div, not on <body>. */
function storeFontFamily(): string {
  const source = document.querySelector(".sk") ?? document.body;
  const family = getComputedStyle(source).fontFamily;
  return family && !/[;{}<>]/.test(family) ? family : "sans-serif";
}

function applySkin(host: Element): boolean {
  const root = host.shadowRoot;
  if (!root) return false;
  if (!root.getElementById(STYLE_ID)) {
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = skinCss(storeFontFamily());
    root.appendChild(style);
  }
  return true;
}

/** Waits for the third-party script to mount its host on <body>, then styles it once. */
export function MudrikWidgetSkin() {
  useEffect(() => {
    const existing = document.querySelector(HOST_SELECTOR);
    if (existing && applySkin(existing)) return;

    const observer = new MutationObserver(() => {
      const host = document.querySelector(HOST_SELECTOR);
      if (host && applySkin(host)) observer.disconnect();
    });
    observer.observe(document.body, { childList: true });
    return () => observer.disconnect();
  }, []);

  return null;
}
