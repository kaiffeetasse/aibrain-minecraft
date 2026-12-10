"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Check, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { loginWithToken } from "@/lib/client-auth";

type Product = { id: string; label: string; price: string; summary: string; tier: string };
type Billing = {
  mode: "off" | "test" | "live";
  /** null for an anonymous visitor: the catalog is public, the account is not. */
  tier: string | null;
  role: string | null;
  subscription: { product: string; cancelAt: string | null; currentPeriodEnd: string | null } | null;
  purchases: { at: string; product: string; amountCents: number; currency: string }[];
  products: Product[];
};

const TIER_LABEL: Record<string, string> = {
  free: "Free",
  pack50: "Task-Paket 50",
  specialist: "Spezialist",
  allrounder: "Allrounder",
  operator: "Server-Betreiber",
};

function euro(cents: number, currency: string) {
  return new Intl.NumberFormat("de-DE", { style: "currency", currency: currency.toUpperCase() }).format(cents / 100);
}

/**
 * BIZ-3: the only page that sells. Prices come from the server (`PRODUCTS`);
 * the button sends an id, never an amount. In test mode a visible banner says
 * so, so nobody mistakes a demo purchase for a real one.
 */
export default function PreisePage() {
  const [billing, setBilling] = useState<Billing | null>(null);
  // WEB-8: the price table is public; `signedIn` decides whether the badge
  // ("Aktuell: …") makes sense. Buying still needs the code.
  const [signedIn, setSignedIn] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [needToken, setNeedToken] = useState(false);
  const [token, setToken] = useState("");
  const tokenRef = useRef<HTMLInputElement>(null);
  const pending = useRef<string | null>(null);

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/billing/status", { cache: "no-store" });
      if (response.status === 401 || response.status === 503) {
        setNeedToken(true);
        return;
      }
      const answer = (await response.json()) as { ok: boolean; signedIn?: boolean; billing?: Billing; detail?: string };
      if (answer.ok && answer.billing) {
        setBilling(answer.billing);
        setSignedIn(answer.signedIn === true);
      }
    } catch {
      setError("Der Status konnte nicht geladen werden. Seite neu laden?");
    }
  }, []);

  useEffect(() => {
    // Deferred by a tick so the first paint is not part of the fetch cascade.
    const timer = setTimeout(() => {
      void load();
      const params = new URLSearchParams(window.location.search);
      if (params.get("erfolg")) setNotice("Gebucht. Dein Tarif ist sofort aktiv.");
      if (params.get("schon-gebucht")) setNotice("Dieser Kauf war schon gebucht — nichts doppelt berechnet.");
    }, 0);
    return () => clearTimeout(timer);
  }, [load]);

  const buy = useCallback(
    async (productId: string): Promise<void> => {
      if (token) await loginWithToken(token);
      setBusy(productId);
      setError(null);
      try {
        const response = await fetch("/api/billing/checkout", {
          method: "POST",
          headers: { "content-type": "application/json", ...(token ? { "x-aibrain-token": token } : {}) },
          body: JSON.stringify({ product: productId }),
        });
        const answer = (await response.json().catch(() => ({}))) as { ok?: boolean; url?: string; error?: string; detail?: string };
        if (response.status === 401 || response.status === 503) {
          pending.current = productId;
          setNeedToken(true);
          setError("Zum Kaufen fehlt der Zugangscode dieses Servers.");
          setBusy(null);
          setTimeout(() => tokenRef.current?.focus(), 50);
          return;
        }
        if (!answer.ok || !answer.url) {
          setError(answer.detail ?? "Der Kauf konnte nicht gestartet werden.");
          setBusy(null);
          return;
        }
        window.location.href = answer.url;
      } catch {
        setError("Der Kauf konnte nicht gestartet werden. Verbindung prüfen?");
        setBusy(null);
      }
    },
    [token],
  );

  const submitToken = useCallback(async () => {
    if (!token.trim()) return;
    const login = await loginWithToken(token);
    if (!login.ok) {
      setError("Zugangscode falsch.");
      return;
    }
    setNeedToken(false);
    setError(null);
    const product = pending.current;
    pending.current = null;
    if (product) await buy(product);
    else await load();
  }, [token, buy, load]);

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 px-4 py-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Preise</p>
          <h1 className="mt-1 text-[20px] font-semibold tracking-tight">Blockmate Pakete</h1>
          <p className="mt-1 text-[12.5px] text-muted">
            Kaufen mit Karte oder PayPal über Stripe. Kein Abo-Zwang — das Task-Paket gilt 12 Monate.
          </p>
        </div>
        <Link href="/connect" className="inline-flex items-center gap-1.5 text-[12px] text-muted hover:text-fg">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden /> Zur Konsole
        </Link>
      </header>

      {billing?.mode === "test" ? (
        <div className="rounded-[8px] border border-chip-warn-line bg-chip-warn-bg px-3 py-2 text-[12px] text-chip-warn-fg" data-testid="billing-test-banner">
          Testmodus: Käufe sind kostenlos und nur zum Ausprobieren. Es wird kein Geld abgebucht.
        </div>
      ) : null}

      {billing?.mode === "off" ? (
        <div className="rounded-[8px] border border-line bg-surface-2 px-3 py-2 text-[12px] text-muted" data-testid="billing-off-banner">
          Bezahlung ist auf diesem Server noch nicht eingerichtet. Preise sind sichtbar, kaufen geht noch nicht.
        </div>
      ) : null}

      {notice ? (
        <div className="rounded-[8px] border border-chip-ok-line bg-chip-ok-bg px-3 py-2 text-[12px] text-ok" data-testid="billing-notice">
          {notice}
        </div>
      ) : null}
      {error ? (
        <div className="rounded-[8px] border border-chip-danger-line bg-chip-danger-bg px-3 py-2 text-[12px] text-danger" data-testid="billing-error">
          {error}
        </div>
      ) : null}

      {billing && signedIn ? (
        <div className="flex flex-wrap items-center gap-2 text-[12px] text-muted">
          <Badge tone="accent">Aktuell: {(billing.tier && TIER_LABEL[billing.tier]) ?? billing.tier}</Badge>
          {billing.subscription?.cancelAt ? (
            <span>gekündigt — läuft bis {new Date(billing.subscription.cancelAt).toLocaleDateString("de-DE")}</span>
          ) : null}
          {billing.purchases.length > 0 ? (
            <span>
              Letzter Kauf: {TIER_LABEL[billing.purchases[billing.purchases.length - 1].product] ?? billing.purchases[billing.purchases.length - 1].product} ·{" "}
              {euro(billing.purchases[billing.purchases.length - 1].amountCents, billing.purchases[billing.purchases.length - 1].currency)}
            </span>
          ) : null}
        </div>
      ) : null}

      {needToken ? (
        <div className="flex flex-wrap items-center gap-2 rounded-[8px] bg-surface-2 px-2.5 py-2" data-testid="billing-token-row">
          <span className="text-[11.5px] text-muted">Zugangscode</span>
          <Input
            ref={tokenRef}
            type="password"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void submitToken();
            }}
            placeholder="Code aus dem Server-Start"
            className="h-8 w-48"
            autoComplete="off"
          />
          <Button size="sm" onClick={() => void submitToken()}>
            Weiter
          </Button>
        </div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2">
        {(billing?.products ?? []).map((product) => (
          <Card key={product.id} className="flex flex-col">
            <CardHead title={product.label} hint={product.price} />
            <CardBody className="flex flex-1 flex-col justify-between gap-4">
              <p className="text-[12.5px] text-muted">{product.summary}</p>
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1 text-[11px] text-muted">
                  <Check className="h-3.5 w-3.5 text-ok" aria-hidden /> sofort aktiv
                </span>
                <Button
                  variant={product.id === "pack50" ? "primary" : "secondary"}
                  disabled={billing?.mode === "off" || busy !== null}
                  onClick={() => void buy(product.id)}
                  data-testid={`buy-${product.id}`}
                >
                  {busy === product.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> : null}
                  {billing?.mode === "test" ? "Testkauf" : "Kaufen"}
                </Button>
              </div>
            </CardBody>
          </Card>
        ))}
        {!billing && !error ? (
          <div className="col-span-full flex items-center gap-2 text-[12.5px] text-muted">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Preise werden geladen…
          </div>
        ) : null}
        {billing && billing.products.length === 0 ? (
          <p className="col-span-full text-[12.5px] text-muted" data-testid="billing-no-products">
            Auf diesem Server sind noch keine Pakete hinterlegt.
          </p>
        ) : null}
      </div>

      <p className="text-[11.5px] text-muted">
        Preise inkl. gesetzlicher USt. Digitale Leistung — mit dem Kauf bestätigst du den sofortigen Beginn und
        dass das Widerrufsrecht damit erlischt (§ 356 Abs. 5 BGB). Fragen: Support über die Konsole.
      </p>
    </div>
  );
}
