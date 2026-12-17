// How numbers and dates read on screen: US style, as design.md says.
import type { Institution } from "./api/client";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const counts = new Intl.NumberFormat("en-US");

/** Days since an account's last commit; `null` when it has none. */
export function formatDaysSince(days: number | null): string {
  if (days === null) return "Never";
  if (days === 0) return "Today";
  return days === 1 ? "1 day" : `${days} days`;
}

/** An ISO date ("2026-12-08") as "8 Dec", read as written: no time zone can shift it. */
export function formatDay(isoDate: string): string {
  const [, month, day] = isoDate.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]}`;
}

export function formatCount(count: number): string {
  return counts.format(count);
}

// Every institution the API knows must have a name here, or the build fails.
const INSTITUTIONS: Record<Institution, string> = { trade_republic: "Trade Republic", n26: "N26" };

/** An institution as stored ("trade_republic") by its own name. */
export function formatInstitution(institution: Institution): string {
  return INSTITUTIONS[institution];
}

const euros = new Intl.NumberFormat("en-US", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });

/** Whole euros: "€35,694", "−€48" (a true minus sign). */
export function formatEuros(value: number): string {
  const rounded = Math.round(value);
  return (rounded < 0 ? "−" : "") + euros.format(Math.abs(rounded));
}

/** A change: "+€4,582", "−€48"; no sign when it rounds to nothing. */
export function formatSignedEuros(value: number): string {
  return (Math.round(value) > 0 ? "+" : "") + formatEuros(value);
}

const cents = new Intl.NumberFormat("en-US", { style: "currency", currency: "EUR" });

/** An entry's amount to the cent, signed: "+€3,120.00", "−€48.37". */
export function formatAmount(value: number): string {
  return (value > 0 ? "+" : value < 0 ? "−" : "") + cents.format(Math.abs(value));
}

const ASSET_CLASSES: Record<string, [string, string]> = {
  STOCK: ["Stock", "Stocks"],
  FUND: ["ETF", "ETFs"],
  "": ["Unclassified", "Unclassified"],
};

/** An asset class as the export names it ("FUND") by the word on screen ("ETFs"). */
export function formatAssetClass(assetClass: string, plural: boolean): string {
  const known = ASSET_CLASSES[assetClass];
  if (known) return known[plural ? 1 : 0];
  return assetClass.charAt(0) + assetClass.slice(1).toLowerCase();
}

const LONG_MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

/** A month ("2026-03") as "Mar 2026", or "March 2026" when `long`. */
export function formatMonth(month: string, long = false): string {
  const [year, number] = month.split("-").map(Number);
  return `${(long ? LONG_MONTHS : MONTHS)[number - 1]} ${year}`;
}
