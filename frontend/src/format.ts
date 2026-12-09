// How numbers and dates read on screen: US style, as design.md says.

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

const INSTITUTIONS: Record<string, string> = { trade_republic: "Trade Republic", n26: "N26" };

/** An institution as stored ("trade_republic") by its own name. */
export function formatInstitution(institution: string): string {
  return INSTITUTIONS[institution] ?? institution;
}
