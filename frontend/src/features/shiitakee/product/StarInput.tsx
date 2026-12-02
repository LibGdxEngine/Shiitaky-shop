"use client";

import { useRef } from "react";
import { StarIcon } from "../ui/icons";

const LABELS = ["وحش", "مش كويس", "معقول", "كويس", "ممتاز"];

/**
 * A 1–5 star input: a radiogroup of five radios with a roving tabindex. Arrow keys follow the RTL
 * reading order (left = more stars). The fill changes colour over 120ms, with no bounce.
 */
export function StarInput({
  value,
  onChange,
  invalid,
  describedBy,
}: {
  value: number;
  onChange: (value: number) => void;
  invalid?: boolean;
  describedBy?: string;
}) {
  const refs = useRef<(HTMLSpanElement | null)[]>([]);
  const focusable = value > 0 ? value : 1;

  const move = (next: number) => {
    const clamped = Math.min(5, Math.max(1, next));
    onChange(clamped);
    refs.current[clamped - 1]?.focus();
  };

  return (
    <div
      className="star-input"
      role="radiogroup"
      aria-label="تقييمك"
      aria-required="true"
      aria-invalid={invalid || undefined}
      aria-describedby={describedBy}
      onKeyDown={(event) => {
        const current = value || 0;
        if (event.key === "ArrowLeft" || event.key === "ArrowUp") move(current + 1);
        else if (event.key === "ArrowRight" || event.key === "ArrowDown") move(current - 1);
        else if (event.key === "Home") move(1);
        else if (event.key === "End") move(5);
        else return;
        event.preventDefault();
      }}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <span
          key={n}
          ref={(el) => {
            refs.current[n - 1] = el;
          }}
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} من 5، ${LABELS[n - 1]}`}
          tabIndex={n === focusable ? 0 : -1}
          className={`star${n <= value ? " is-on" : ""}`}
          onClick={() => move(n)}
          onKeyDown={(event) => {
            if (event.key === " " || event.key === "Enter") {
              event.preventDefault();
              move(n);
            }
          }}
        >
          <StarIcon size={28} />
        </span>
      ))}
    </div>
  );
}
