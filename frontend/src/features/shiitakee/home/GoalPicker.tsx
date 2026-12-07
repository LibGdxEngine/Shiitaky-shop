"use client";

import { useSwap } from "./motion";

const GOALS = ["القولون والهضم", "تنظيم السكر", "الضغط", "مناعة", "طاقة", "تخسيس", "زيادة وزن", "بدائل صحية", "تغذية علاجية"];
const message = (goal: string) => `عايز استشارة عن: ${goal}`;

/** Pick a goal; the WhatsApp link updates at once and the visible preview crossfades after it. */
export function GoalPicker({ whatsapp }: { whatsapp: string }) {
  /* The link is right immediately; only the visible preview crossfades (120ms out, 200ms in). */
  const goal = useSwap(GOALS[0], 120);

  return (
    <>
      <p id="goal-label" style={{ marginTop: 10, fontWeight: 600 }}>
        اختار هدفك:
      </p>
      <div className="goals" role="group" aria-labelledby="goal-label">
        {GOALS.map((g) => (
          <button
            key={g}
            type="button"
            className="goal"
            aria-pressed={g === goal.target}
            onClick={() => {
              if (g !== goal.target) goal.set(g);
            }}
          >
            {g}
          </button>
        ))}
      </div>
      <a
        className="btn btn--green"
        href={`https://wa.me/${whatsapp}?text=${encodeURIComponent(message(goal.target))}`}
        style={{ alignSelf: "flex-start", marginTop: 10 }}
      >
        <svg
          aria-hidden="true"
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        >
          <path d="M4 5h16v11H9l-5 4z" />
        </svg>
        <span>ابدأ استشارتك على واتساب</span>
      </a>
      <p className="note">
        الرسالة اللي هتتبعت: «
        <span className={`wa-text${goal.swapping ? " is-swapping" : ""}`}>{message(goal.shown)}</span>»
      </p>
    </>
  );
}
