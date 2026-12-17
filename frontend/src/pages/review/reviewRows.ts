// What Review decides per row, kept out of the components so it can be tested: the dot, the
// order (most attention first) and what still blocks the commit.
import type { Pick, ReviewRow } from "../../api/client";
import type { Tone } from "../../components/Dot";

/** What a member did on screen, by staged row id: subcategories picked, warnings accepted. */
export type Decisions = { picked: Map<number, number>; accepted: Set<number> };

export const NO_DECISIONS: Decisions = { picked: new Map(), accepted: new Set() };

/** Who or what an entry is about, as the export says it. */
export function entryName(row: ReviewRow): string {
  return row.counterparty_name || row.description || row.entry_type || `Line ${row.line_number}`;
}

const hasError = (row: ReviewRow) => row.flags.some((flag) => flag.severity === "error");
const hasWarning = (row: ReviewRow) => row.flags.some((flag) => flag.severity === "warning");

/** Red: a read error. Yellow: a warning not accepted yet, or a subcategory to check (none,
 * or a suggestion short of high). Green: looks right. */
export function toneOf(row: ReviewRow, decisions: Decisions): Tone {
  if (hasError(row)) return "red";
  if (hasWarning(row) && !decisions.accepted.has(row.staged_row_id)) return "yellow";
  if (!row.confirmable || decisions.picked.has(row.staged_row_id)) return "green";
  return row.suggestion?.confidence === "high" ? "green" : "yellow";
}

const ORDER: Record<Tone, number> = { red: 0, yellow: 1, green: 2 };

/** Red rows first, then yellow, then green; in file order within each. */
export function sortForReview(rows: ReviewRow[], decisions: Decisions): ReviewRow[] {
  return rows
    .map((row) => ({ row, order: ORDER[toneOf(row, decisions)] }))
    .sort((a, b) => a.order - b.order || a.row.line_number - b.row.line_number)
    .map(({ row }) => row);
}

/** Why Commit is disabled: errors can only be fixed in the export; warnings until accepted. */
export function commitBlockers(rows: ReviewRow[], decisions: Decisions): { errors: number; warnings: number } {
  return {
    errors: rows.filter(hasError).length,
    warnings: rows.filter((row) => hasWarning(row) && !decisions.accepted.has(row.staged_row_id)).length,
  };
}

/** Rows a member could confirm and didn't: they go in without a confirmation. */
export function unreviewedCount(rows: ReviewRow[], decisions: Decisions): number {
  return rows.filter((row) => row.confirmable && !decisions.picked.has(row.staged_row_id)).length;
}

/** What "Confirm" under Look right picks: each row green by its own suggestion, as suggested
 * ([staged row id, subcategory id]); rows already picked or not confirmable are left alone. */
export function lookRightPicks(rows: ReviewRow[], decisions: Decisions): [number, number][] {
  return rows
    .filter((row) => row.confirmable && !decisions.picked.has(row.staged_row_id) && toneOf(row, decisions) === "green")
    .map((row) => [row.staged_row_id, row.suggestion!.subcategory_id]);
}

export function picksOf(decisions: Decisions): Pick[] {
  return [...decisions.picked].map(([staged_row_id, subcategory_id]) => ({ staged_row_id, subcategory_id }));
}
