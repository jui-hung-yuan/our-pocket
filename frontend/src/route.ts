// The URL hash names the screen ("#/imports") and, for Review, the batch ("#/review/12") or the
// backlog's month ("#/review/backlog/2025-04"), so a reload stays where it was.
import { useSyncExternalStore } from "react";

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function useHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash);
}

export function goTo(hash: string) {
  window.location.hash = hash;
}

/** The batch a Review hash names; null for plain "#/review". */
export function reviewedBatchId(hash: string): number | null {
  const id = Number(hash.match(/^#\/review\/(\d+)$/)?.[1]);
  return Number.isInteger(id) && id > 0 ? id : null;
}

/** Review's Backlog: "#/review/backlog", with a month when one is picked ("2025-04"). */
export function backlogMonth(hash: string): { month: string | null } | null {
  const match = hash.match(/^#\/review\/backlog(?:\/(\d{4}-\d{2}))?$/);
  return match ? { month: match[1] ?? null } : null;
}
