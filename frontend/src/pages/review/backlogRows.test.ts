import { describe, expect, test } from "vitest";

import type { BacklogEntry, CounterpartyGroup } from "../../api/client";
import { acceptPicks, entryNote, entrySection, greenPicks, sectionGroups, sharedSubcategory } from "./backlogRows";

const high = (subcategory_id: number) =>
  ({
    subcategory_id,
    source: "memory",
    confidence: "high",
    reason: "memory: 3 of 3",
  }) as const;
const middle = (subcategory_id: number) => ({ ...high(subcategory_id), confidence: "middle" }) as const;

function entry(entry_id: number, suggestion: BacklogEntry["suggestion"] = null): BacklogEntry {
  return {
    entry_id,
    booking_date: "2025-04-02",
    account: "N26 Main",
    counterparty_name: "Example Market",
    description: null,
    amount: -12.5,
    suggestion,
    blind: suggestion === null,
    confirmed_subcategory_id: null,
  };
}

const confirmedAs = (entry_id: number, subcategory_id: number): BacklogEntry => ({
  ...entry(entry_id),
  confirmed_subcategory_id: subcategory_id,
});

const group = (...entries: BacklogEntry[]): CounterpartyGroup => ({
  name: "Example Market",
  mixed: false,
  entries,
});

describe("entrySection", () => {
  test("confirmed is done, whatever was suggested; high looks right; the rest to check", () => {
    expect(entrySection({ ...confirmedAs(1, 5), suggestion: high(6) })).toBe("done");
    expect(entrySection(entry(2, high(5)))).toBe("green");
    expect(entrySection(entry(3, middle(5)))).toBe("check");
    expect(entrySection(entry(4))).toBe("check");
  });
});

describe("sectionGroups", () => {
  test("a group split across sections keeps only that section's entries; empty groups go", () => {
    const backlog = {
      month: "2025-04",
      groups: [group(entry(1, high(5)), entry(2)), group(entry(3, high(7)))],
    };
    expect(sectionGroups(backlog, "check").map((g) => g.entries.map((e) => e.entry_id))).toEqual([[2]]);
    expect(sectionGroups(backlog, "green").map((g) => g.entries.map((e) => e.entry_id))).toEqual([[1], [3]]);
    expect(sectionGroups(backlog, "done")).toEqual([]);
  });
});

describe("sharedSubcategory", () => {
  test("the one subcategory every entry shows, confirmed or suggested", () => {
    expect(sharedSubcategory(group(entry(1, high(5)), entry(2, middle(5))))).toBe(5);
    expect(sharedSubcategory(group(confirmedAs(1, 5), confirmedAs(2, 5)))).toBe(5);
  });
  test("none when they disagree or one has no suggestion", () => {
    expect(sharedSubcategory(group(entry(1, high(5)), entry(2, high(6))))).toBeUndefined();
    expect(sharedSubcategory(group(entry(1, high(5)), entry(2)))).toBeUndefined();
  });
});

describe("greenPicks", () => {
  test("confirms what looks right as suggested; nothing to check, nothing done", () => {
    const backlog = {
      month: "2025-04",
      groups: [
        group(entry(1, high(5)), entry(2, middle(5))),
        group(entry(3)),
        group(entry(4, high(7))),
        group(confirmedAs(5, 8)),
      ],
    };
    expect(greenPicks(backlog)).toEqual([
      { entry_id: 1, subcategory_id: 5 },
      { entry_id: 4, subcategory_id: 7 },
    ]);
  });
});

describe("entryNote", () => {
  test("the payment reference, unless it is all the entry has to go by", () => {
    expect(entryNote({ ...entry(1), description: "Spotify AB, Ihr Einkauf" })).toBe("Spotify AB, Ihr Einkauf");
    expect(
      entryNote({
        ...entry(1),
        counterparty_name: null,
        description: "Card payment",
      }),
    ).toBeNull();
    expect(entryNote(entry(1))).toBeNull();
  });
});

describe("acceptPicks", () => {
  test("confirms each entry as suggested, a middle suggestion too", () => {
    expect(acceptPicks([entry(1, middle(5)), entry(2, high(5))])).toEqual([
      { entry_id: 1, subcategory_id: 5 },
      { entry_id: 2, subcategory_id: 5 },
    ]);
  });
  test("nothing when one has no suggestion or is already confirmed", () => {
    expect(acceptPicks([entry(1, high(5)), entry(2)])).toEqual([]);
    expect(acceptPicks([{ ...confirmedAs(1, 5), suggestion: high(5) }])).toEqual([]);
  });
});
