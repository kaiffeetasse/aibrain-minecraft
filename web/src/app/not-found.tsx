import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-[60vh] w-full max-w-lg flex-col items-center justify-center gap-3 px-6 text-center">
      <p className="eyebrow">Seite nicht gefunden</p>
      <h1 className="text-[22px] font-semibold tracking-[-0.02em]">Diese Seite gibt es nicht (mehr).</h1>
      <p className="text-[13px] leading-relaxed text-muted">
        Alles Wichtige findest du auf der Startseite: Server verbinden, Aufgabe geben, live zusehen.
      </p>
      <Link
        href="/"
        className="mt-2 inline-flex h-9 items-center rounded-[8px] border border-line bg-fg px-3.5 text-[13px] font-medium text-bg"
      >
        Zur Startseite
      </Link>
    </main>
  );
}
