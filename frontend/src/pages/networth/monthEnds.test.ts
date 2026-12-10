import { describe, expect, test } from "vitest";

import type { MonthEnd } from "../../api/client";
import { CASH, partValue, stackParts } from "./monthEnds";

function monthEnd(positions: Record<string, number>, cash = 0): MonthEnd {
  const total = cash + Object.values(positions).reduce((sum, value) => sum + value, 0);
  return { month: "2026-01", cash, positions_by_asset_class: positions, total };
}

describe("stackParts", () => {
  test("cash, stocks, ETFs, other classes A–Z, unclassified last", () => {
    const parts = stackParts([monthEnd({ FUND: 1, "": 1 }), monthEnd({ BOND: 1, STOCK: 1 })]);
    expect(parts.map((part) => part.label)).toEqual(["Cash", "Stocks", "ETFs", "Bond", "Unclassified"]);
  });

  test("a class held in any month is a part, even if sold out since", () => {
    const parts = stackParts([monthEnd({ STOCK: 5 }), monthEnd({})]);
    expect(parts.map((part) => part.key)).toEqual([CASH, "STOCK"]);
  });

  test("a part keeps its tint whichever other parts the account holds", () => {
    const tintOf = (monthEnds: MonthEnd[], key: string) =>
      stackParts(monthEnds).find((part) => part.key === key)?.tint;
    expect(tintOf([monthEnd({ FUND: 1 })], "FUND")).toBe(tintOf([monthEnd({ STOCK: 1, FUND: 1 })], "FUND"));
    expect(tintOf([monthEnd({ FUND: 1 })], "FUND")).not.toBe(tintOf([monthEnd({ STOCK: 1 })], "STOCK"));
  });

  test("a class labelled like another part keeps its own label", () => {
    const parts = stackParts([monthEnd({ CASH: 1 })]);
    expect(parts.map((part) => part.label)).toEqual(["Cash", "Cash (CASH)"]);
  });
});

describe("partValue", () => {
  test("cash, a class held, and zero for a class not held that month", () => {
    const end = monthEnd({ STOCK: 7 }, -2);
    expect(partValue(end, CASH)).toBe(-2);
    expect(partValue(end, "STOCK")).toBe(7);
    expect(partValue(end, "FUND")).toBe(0);
  });
});
