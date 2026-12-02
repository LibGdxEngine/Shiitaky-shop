"use client";

import Link from "next/link";
import { selectShopTab } from "./shop-tab";

/** Links like "شوف العروض" jump to the shop with the right tab already selected. */
export function TabLink({ tab, ...props }: { tab: string } & Omit<React.ComponentProps<"a">, "href">) {
  return <Link href="/#shop" {...props} onClick={() => selectShopTab(tab, false)} />;
}
