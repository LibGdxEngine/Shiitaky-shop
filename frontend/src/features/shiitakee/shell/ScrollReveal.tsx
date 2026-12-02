"use client";

import { useRef } from "react";
import { useScrollReveal } from "../home/motion";

/** The `.sk` page root: reveals `.reveal` and `[data-stagger]` sections still below the fold. */
export function ScrollReveal({ className, children }: { className: string; children: React.ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  useScrollReveal(root);
  return (
    <div className={className} ref={root}>
      {children}
    </div>
  );
}
