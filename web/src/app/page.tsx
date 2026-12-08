import { EntryClient } from "./entry-client";

/**
 * WEB-8: the product starts here. One address, one task, one button — the
 * console behind it opens only after a session exists.
 */
export default function Home() {
  return <EntryClient />;
}
