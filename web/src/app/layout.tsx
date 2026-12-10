import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";

import { AppShell } from "@/components/app-shell";
import "./globals.css";

export const metadata: Metadata = {
  title: "Blockmate — dein Minecraft-Agent",
  description:
    "Konsole für den Minecraft-Agenten: Server verbinden, Bot spawnen, Aufgabe geben, live zuschauen.",
};

/**
 * Runs before the first paint so the stored theme never flashes light on a dark
 * screen. Kept inline (and tiny) because an async theme library would paint
 * the wrong colours first; `suppressHydrationWarning` covers the class we add.
 */
const THEME_SCRIPT = `(function(){try{var k="blockmate-theme",s=localStorage.getItem(k),d=s?s==="dark":window.matchMedia("(prefers-color-scheme: dark)").matches;document.documentElement.classList.toggle("dark",d);}catch(e){}})();`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="de"
      suppressHydrationWarning
      className={`${GeistSans.variable} ${GeistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
