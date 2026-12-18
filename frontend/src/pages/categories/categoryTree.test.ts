import { describe, expect, test } from "vitest";

import type { Category, Subcategory } from "../../api/client";
import { carried, moveLocally, placeOf, sections } from "./categoryTree";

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
  // Nothing carried: removed at once. Anything: the sheet asks where it goes (U17).
  test("names entries and rules, and nothing as null", () => {
    expect(carried(sub(1, 12, 1))).toBe("12 entries and 1 rule");
    expect(carried(sub(1, 1, 0))).toBe("1 entry");
    expect(carried(sub(1))).toBeNull();
  });
});
