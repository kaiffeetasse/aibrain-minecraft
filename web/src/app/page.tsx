import { redirect } from "next/navigation";

/** The console is the product; the old marketing page stays in git history. */
export default function Home() {
  redirect("/connect");
}
