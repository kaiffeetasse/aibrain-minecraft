"use client";

import { Axe, Fish, FlaskConical, Gem, Hammer, Layers, Pickaxe, Shield, Wheat, type LucideIcon } from "lucide-react";

/**
 * Rollen-Icons aus Lucide statt Emojis aus der Rollen-Konfiguration:
 * ein Set, eine Größe, 1,5px Strich, Farbe vom Text (currentColor).
 */
const ICONS: Record<string, LucideIcon> = {
  allrounder: Layers,
  alchemist: FlaskConical,
  angler: Fish,
  builder: Hammer,
  farmer: Wheat,
  guard: Shield,
  lumberjack: Axe,
  miner: Pickaxe,
  prospector: Gem,
};

export function RoleIcon({
  role,
  size = 16,
  className,
}: {
  role: string;
  size?: number;
  className?: string;
}) {
  const Icon = ICONS[role] ?? Layers;
  return <Icon size={size} strokeWidth={1.5} className={className} aria-hidden />;
}
