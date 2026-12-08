import { describe, expect, test } from "vitest";

import { formatCount, formatDay, formatDaysSince } from "./format";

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
