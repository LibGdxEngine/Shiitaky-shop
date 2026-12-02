import { redirect } from "next/navigation";

// Billing is the only dashboard screen; send the post-login landing there.
export default function DashboardPage() {
  redirect("/dashboard/billing");
}
