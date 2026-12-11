// What the bars stack and in what order; the amounts themselves come from the API.
import type { MonthEnd } from "../../api/client";
import { formatAssetClass } from "../../format";

export const CASH = "cash";

export type StackPart = { key: string; label: string; tint: number };

/** A part's colour: a tint of the one accent (design.md). */
export function tint(alpha: number): string {
  return `color-mix(in srgb, var(--primary) ${alpha * 100}%, var(--card))`;
}

// Fixed per part, so a part keeps its tint in every account (design.md: tints of the accent).
const TINTS: Record<string, number> = { [CASH]: 0.32, STOCK: 0.6, FUND: 1, "": 0.15 };
const OTHER_TINT = 0.8;
const FIRST_CLASSES = ["STOCK", "FUND"];

function rank(assetClass: string): [number, string] {
  if (assetClass === "") return [FIRST_CLASSES.length + 1, ""];
  const first = FIRST_CLASSES.indexOf(assetClass);
  return first >= 0 ? [first, ""] : [FIRST_CLASSES.length, formatAssetClass(assetClass, true)];
}

/** Cash, then every asset class held in any of `monthEnds`: stocks, ETFs, others A–Z, unclassified last. */
export function stackParts(monthEnds: MonthEnd[]): StackPart[] {
  const classes = new Set(monthEnds.flatMap((end) => Object.keys(end.positions_by_asset_class)));
  const ordered = [...classes].sort((a, b) => {
    const [rankA, labelA] = rank(a);
    const [rankB, labelB] = rank(b);
    return rankA - rankB || labelA.localeCompare(labelB);
  });
  const parts: StackPart[] = [{ key: CASH, label: "Cash", tint: TINTS[CASH] }];
  for (const assetClass of ordered) {
    let label = formatAssetClass(assetClass, true);
    if (parts.some((part) => part.label === label)) label = `${label} (${assetClass})`;
    parts.push({ key: assetClass, label, tint: TINTS[assetClass] ?? OTHER_TINT });
  }
  return parts;
}

/** One part's amount at a month's end: cash, or the cost of a class (0 when not held). */
export function partValue(monthEnd: MonthEnd, key: string): number {
  return key === CASH ? monthEnd.cash : (monthEnd.positions_by_asset_class[key] ?? 0);
}
