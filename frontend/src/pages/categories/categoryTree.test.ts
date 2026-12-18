import { describe, expect, test } from "vitest";

import type { Category, Subcategory } from "../../api/client";
import {
  carried,
  categoryRemovalText,
  mergeText,
  moveLocally,
  needsDestination,
  placeOf,
  removalText,
  sections,
} from "./categoryTree";

const sub = (subcategory_id: number, entries = 0, rules = 0): Subcategory => ({
  subcategory_id,
  name: `Sub ${subcategory_id}`,
  entries,
  rules,
  entry_types: [],
});

const LIST: Category[] = [
  { category_id: 1, name: "Food", in_spending: true, subcategories: [sub(11), sub(12), sub(13)] },
  { category_id: 2, name: "Shopping", in_spending: true, subcategories: [sub(21)] },
  { category_id: 3, name: "Income", in_spending: false, subcategories: [] },
];

const ids = (categories: Category[]) => categories.map((c) => c.subcategories.map((s) => s.subcategory_id));

describe("moveLocally", () => {
  // A drag shows its result before the API answers; it must match what the API will store.
  test("drops before the row it was dropped on, in another category", () => {
    expect(ids(moveLocally(LIST, 12, 2, 21))).toEqual([[11, 13], [12, 21], []]);
  });

  test("reorders within a category and goes last without a row", () => {
    expect(ids(moveLocally(LIST, 11, 1, 13))).toEqual([[12, 11, 13], [21], []]);
    expect(ids(moveLocally(LIST, 11, 1, null))).toEqual([[12, 13, 11], [21], []]);
  });

  test("leaves the list as it is for an id it doesn't know", () => {
    expect(moveLocally(LIST, 99, 2, null)).toBe(LIST);
    expect(moveLocally(LIST, 11, 99, null)).toBe(LIST);
  });
});

describe("placeOf", () => {
  // Undo moves a subcategory back to its place, so the place must name the row after it.
  test("moving back to the place undoes a move", () => {
    const before = placeOf(LIST, 12)!;
    const moved = moveLocally(LIST, 12, 2, null);
    expect(ids(moveLocally(moved, 12, before.categoryId, before.before))).toEqual(ids(LIST));
    expect(placeOf(LIST, 13)).toEqual({ categoryId: 1, before: null });
  });
});

describe("sections", () => {
  test("keeps an empty section, so a category can be added to it", () => {
    const [spending, notInSpending] = sections(LIST.slice(0, 2));
    expect(spending.categories.map((c) => c.name)).toEqual(["Food", "Shopping"]);
    expect(notInSpending.categories).toEqual([]);
  });
});

describe("carried", () => {
  test("names entries and rules, and nothing as null", () => {
    expect(carried(sub(1, 12, 1))).toBe("12 entries and 1 rule");
    expect(carried(sub(1, 1, 0))).toBe("1 entry");
    expect(carried(sub(1))).toBeNull();
  });
});

// The button is the only confirmation before a removal or merge that can't be undone, so it
// must say what really happens to entries, rules and entry types (U17, D-058).
describe("removal and merge buttons", () => {
  const buy: Subcategory = { ...sub(5), name: "Buy", entry_types: ["buy"] };

  test("into another subcategory, everything it holds moves there, entry types too", () => {
    expect(removalText({ ...sub(1, 12, 2), name: "Pets" }, "Leisure")).toBe(
      "Remove Pets · 12 entries and 2 rules move to Leisure",
    );
    expect(removalText(buy, "Sell")).toBe("Remove Buy · its entry types move to Sell");
  });

  test("to uncategorised, entries go back to the backlog and rules are deleted", () => {
    expect(removalText({ ...sub(1, 12, 1), name: "Pets" }, null)).toBe(
      "Remove Pets · 12 entries go back to the backlog, 1 rule is deleted",
    );
  });

  test("a subcategory holding nothing needs no destination", () => {
    expect(needsDestination(sub(1))).toBe(false);
    expect(needsDestination(buy)).toBe(true);
    expect(removalText({ ...sub(1), name: "Pets" }, null)).toBe("Remove Pets");
  });

  test("a merge and a category removal say what moves", () => {
    expect(mergeText({ ...sub(1, 3), name: "Vet" }, "Doctor")).toBe("Merge Vet into Doctor · 3 entries move there");
    const pets: Category = { category_id: 8, name: "Pets", in_spending: true, subcategories: [sub(81), sub(82)] };
    expect(categoryRemovalText(pets, "Leisure")).toBe("Remove Pets · 2 subcategories move to Leisure");
  });
});
