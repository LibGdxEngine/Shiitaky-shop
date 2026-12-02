import { Alexandria, Noto_Sans_Arabic } from "next/font/google";

/* Variable fonts: one file per subset covers every weight store.css uses (400-800). */
const alexandria = Alexandria({
  subsets: ["arabic", "latin"],
  variable: "--font-alexandria",
  display: "swap",
});

const notoArabic = Noto_Sans_Arabic({
  subsets: ["arabic", "latin"],
  variable: "--font-noto-arabic",
  display: "swap",
});

/** CSS variables `--display` and `--body` in store.css read. */
export const storeFontVariables = `${alexandria.variable} ${notoArabic.variable}`;
