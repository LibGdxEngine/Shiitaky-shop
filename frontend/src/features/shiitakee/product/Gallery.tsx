"use client";

import { useRef, useState } from "react";
import type { StoreImage } from "../types";
import { ResponsiveImage } from "../ui/ResponsiveImage";

const MAIN_SIZES = "(max-width: 900px) 100vw, 560px";

/**
 * Product gallery: thumbnails are buttons; a pointer change crossfades (200ms), a keyboard change
 * is instant. On phones the main image strip scrolls with CSS scroll-snap (no library).
 */
export function Gallery({ images, name }: { images: StoreImage[]; name: string }) {
  const [index, setIndex] = useState(0);
  const [instant, setInstant] = useState(false);
  const strip = useRef<HTMLDivElement>(null);

  if (!images.length) return <div className="gal gal--empty" aria-hidden="true" />;

  const show = (i: number, fromKeyboard: boolean) => {
    setInstant(fromKeyboard);
    setIndex(i);
    const el = strip.current?.children[i] as HTMLElement | undefined;
    if (el && strip.current && getComputedStyle(strip.current).overflowX !== "visible") {
      strip.current.scrollTo?.({ left: el.offsetLeft - strip.current.offsetLeft, behavior: fromKeyboard ? "auto" : "smooth" });
    }
  };

  return (
    <div className="gal">
      <div
        className={`gal-main${instant ? " is-instant" : ""}`}
        ref={strip}
        onScroll={(event) => {
          const el = event.currentTarget;
          if (getComputedStyle(el).overflowX === "visible" || !el.clientWidth) return;
          const i = Math.round(Math.abs(el.scrollLeft) / el.clientWidth);
          if (i !== index && i < images.length) setIndex(i);
        }}
      >
        {images.map((image, i) => (
          <div key={image.src} className={`gal-slide${i === index ? " is-active" : ""}`} aria-hidden={i !== index}>
            <ResponsiveImage image={image} sizes={MAIN_SIZES} alt={image.alt || name} priority={i === 0} />
          </div>
        ))}
      </div>
      {images.length > 1 ? (
        <div className="gal-thumbs" role="group" aria-label="صور المنتج">
          {images.map((image, i) => (
            <button
              key={image.src}
              type="button"
              className={`gal-thumb${i === index ? " is-active" : ""}`}
              aria-label={`صورة ${i + 1} من ${images.length}`}
              aria-pressed={i === index}
              onClick={(event) => show(i, event.detail === 0)}
            >
              <ResponsiveImage image={image} sizes="72px" alt="" />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
