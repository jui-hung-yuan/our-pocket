import { describe, expect, test } from "vitest";

import type { ReviewRow } from "../../api/client";
import {
  type Decisions,
  NO_DECISIONS,
  commitBlockers,
  lookRightPicks,
  sortForReview,
  toneOf,
  unreviewedCount,
} from "./reviewRows";

function row(id: number, changes: Partial<ReviewRow> = {}): ReviewRow {
  return {
    staged_row_id: id,
    line_number: id + 1,
    booking_date: "2026-11-12",
    entry_type: "card_payment",
    counterparty_name: `Shop ${id}`,
    description: null,
    cash_effect: -10,
    currency: "EUR",
    flags: [],
    suggestion: null,
    confirmable: true,
    blind: true,
    raw: {},
    ...changes,
  };
}

const high = { subcategory_id: 1, source: "memory", confidence: "high", reason: "memory: 3 of 3" } as const;
const middle = { ...high, confidence: "middle", reason: "memory: confirmed once" } as const;
const error = { severity: "error", code: "bad_amount", message: "Amount unreadable", field: "amount" } as const;
const warning = { severity: "warning", code: "unknown_space", message: "Another space", field: null } as const;

function decided(picked: [number, number][] = [], accepted: number[] = []): Decisions {
  return { picked: new Map(picked), accepted: new Set(accepted) };
}

describe("toneOf", () => {
  test("a read error is red, whatever else is true", () =>
    expect(toneOf(row(1, { flags: [error], suggestion: high }), decided([[1, 2]]))).toBe("red"));
  test("a warning stays yellow until accepted", () => {
    const warned = row(1, { flags: [warning], suggestion: high });
    expect(toneOf(warned, NO_DECISIONS)).toBe("yellow");
    expect(toneOf(warned, decided([], [1]))).toBe("green");
  });
  test("only a high suggestion looks right; middle and none need checking", () => {
    expect(toneOf(row(1, { suggestion: high }), NO_DECISIONS)).toBe("green");
    expect(toneOf(row(1, { suggestion: middle }), NO_DECISIONS)).toBe("yellow");
    expect(toneOf(row(1), NO_DECISIONS)).toBe("yellow");
  });
  test("a pick turns a row green", () => expect(toneOf(row(1), decided([[1, 5]]))).toBe("green"));
  test("a row its type settles is green", () => expect(toneOf(row(1, { confirmable: false }), NO_DECISIONS)).toBe("green"));
});

describe("sortForReview", () => {
  test("errors, then rows to check, then rows that look right; file order within each", () => {
    const rows = [row(1, { suggestion: high }), row(2), row(3, { flags: [error] }), row(4), row(5, { suggestion: high })];
    expect(sortForReview(rows, NO_DECISIONS).map((r) => r.staged_row_id)).toEqual([3, 2, 4, 1, 5]);
  });
});

describe("commitBlockers", () => {
  test("errors always block; warnings until each is accepted", () => {
    const rows = [row(1, { flags: [error] }), row(2, { flags: [warning] }), row(3, { flags: [warning] })];
    expect(commitBlockers(rows, decided([], [2]))).toEqual({ errors: 1, warnings: 1 });
  });
});

describe("unreviewedCount", () => {
  test("confirmable rows without a pick, even when they look right", () => {
    const rows = [row(1, { suggestion: high }), row(2), row(3, { confirmable: false })];
    expect(unreviewedCount(rows, decided([[2, 7]]))).toBe(1);
  });
});

describe("lookRightPicks", () => {
  test("each row that looks right by its suggestion, as suggested; nothing to check, nothing picked", () => {
    const rows = [
      row(1, { suggestion: high }),
      row(2, { suggestion: { ...high, subcategory_id: 7 } }),
      row(3, { suggestion: middle }),
      row(4, { suggestion: high }),
      row(5, { suggestion: high, flags: [warning] }),
      row(6, { suggestion: high, confirmable: false }),
    ];
    expect(lookRightPicks(rows, decided([[4, 9]]))).toEqual([
      [1, 1],
      [2, 7],
    ]);
  });
});
