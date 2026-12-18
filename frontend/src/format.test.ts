import { describe, expect, test } from "vitest";

import {
  formatAmount,
  formatAssetClass,
  formatCount,
  formatDay,
  formatDaysSince,
  formatEuros,
  formatInstitution,
  formatMonth,
  formatSignedEuros,
} from "./format";

describe("formatDaysSince", () => {
  test("an account never committed says so", () => expect(formatDaysSince(null)).toBe("Never"));
  test("a commit today", () => expect(formatDaysSince(0)).toBe("Today"));
  test("one day is singular", () => expect(formatDaysSince(1)).toBe("1 day"));
  test("more days", () => expect(formatDaysSince(12)).toBe("12 days"));
});

describe("formatDay", () => {
  test("day and short month, no leading zero", () => expect(formatDay("2026-12-08")).toBe("8 Dec"));
  test("not shifted by the browser's time zone", () =>
    expect(formatDay("2026-01-31")).toBe("31 Jan"));
});

describe("formatCount", () => {
  test("US thousands separator", () => expect(formatCount(1234)).toBe("1,234"));
});

describe("formatInstitution", () => {
  test("known institutions by their own name", () => {
    expect(formatInstitution("trade_republic")).toBe("Trade Republic");
    expect(formatInstitution("n26")).toBe("N26");
  });
});

describe("formatEuros", () => {
  test("whole euros, US style", () => expect(formatEuros(35694.4)).toBe("€35,694"));
  test("a negative amount with a minus sign", () => expect(formatEuros(-48.2)).toBe("−€48"));
});

describe("formatSignedEuros", () => {
  test("a gain says plus", () => expect(formatSignedEuros(4582)).toBe("+€4,582"));
  test("a loss says minus", () => expect(formatSignedEuros(-48.2)).toBe("−€48"));
  test("no change has no sign to read wrong", () => expect(formatSignedEuros(0.3)).toBe("€0"));
});

describe("formatAssetClass", () => {
  test("the export's classes by the words on screen", () => {
    expect(formatAssetClass("FUND", false)).toBe("ETF");
    expect(formatAssetClass("FUND", true)).toBe("ETFs");
    expect(formatAssetClass("STOCK", true)).toBe("Stocks");
    expect(formatAssetClass("", true)).toBe("Unclassified");
  });
  test("an unknown class readable, not blank", () => expect(formatAssetClass("BOND", true)).toBe("Bond"));
});

describe("formatMonth", () => {
  test("short month and year", () => expect(formatMonth("2026-03")).toBe("Mar 2026"));
  test("long", () => expect(formatMonth("2025-12", true)).toBe("December 2025"));
});

describe("formatAmount", () => {
  test("to the cent with a sign either way", () => {
    expect(formatAmount(3120)).toBe("+€3,120.00");
    expect(formatAmount(-48.37)).toBe("−€48.37");
  });
});
