import { Readex_Pro } from "next/font/google";

/** The dashboard typeface. Used by the `(app)` layout and the sign-in pages until Phase 6 restyles them. */
export const readex = Readex_Pro({
  variable: "--font-readex",
  subsets: ["arabic", "latin"],
  weight: ["300", "400", "500", "600", "700"],
});
