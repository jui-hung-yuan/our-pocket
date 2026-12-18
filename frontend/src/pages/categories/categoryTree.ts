// The category list as the Categories screen reads it: where a subcategory sits, the list with
// one moved, and what removing one would carry (D-058).
import type { Category, Subcategory } from "../../api/client";
import { formatCount } from "../../format";

/** Where a subcategory sits: its category, and the subcategory after it (null: last). Moving
 * it back there undoes a move. */
export type Place = { categoryId: number; before: number | null };

export function findSubcategory(
  categories: Category[],
  subcategoryId: number,
): { category: Category; subcategory: Subcategory } | null {
  for (const category of categories) {
    const subcategory = category.subcategories.find((sub) => sub.subcategory_id === subcategoryId);
    if (subcategory) return { category, subcategory };
  }
  return null;
}

export function placeOf(categories: Category[], subcategoryId: number): Place | null {
  for (const category of categories) {
    const at = category.subcategories.findIndex((sub) => sub.subcategory_id === subcategoryId);
    if (at >= 0) {
      return { categoryId: category.category_id, before: category.subcategories[at + 1]?.subcategory_id ?? null };
    }
  }
  return null;
}

/** The list with a subcategory moved into a category, before `before` or last, as the API
 * will order it; unchanged when either isn't in the list. */
export function moveLocally(
  categories: Category[],
  subcategoryId: number,
  categoryId: number,
  before: number | null,
): Category[] {
  const found = findSubcategory(categories, subcategoryId);
  if (!found || !categories.some((category) => category.category_id === categoryId)) return categories;
  return categories.map((category) => {
    const rest = category.subcategories.filter((sub) => sub.subcategory_id !== subcategoryId);
    if (category.category_id !== categoryId) return { ...category, subcategories: rest };
    const at = rest.findIndex((sub) => sub.subcategory_id === before);
    const index = at < 0 ? rest.length : at;
    return { ...category, subcategories: [...rest.slice(0, index), found.subcategory, ...rest.slice(index)] };
  });
}

/** Spending first, then the categories spending leaves out (D-041); empty sections too, so
 * a category can be added to either. */
export function sections(categories: Category[]): { title: string; inSpending: boolean; categories: Category[] }[] {
  return [
    { title: "Spending", inSpending: true, categories: categories.filter((category) => category.in_spending) },
    { title: "Not in spending", inSpending: false, categories: categories.filter((category) => !category.in_spending) },
  ];
}

/** A subcategory's confirmed entries and rules: "12 entries and 1 rule"; null when none. */
export function carried(subcategory: Subcategory): string | null {
  const parts = [
    subcategory.entries > 0 && `${formatCount(subcategory.entries)} ${subcategory.entries === 1 ? "entry" : "entries"}`,
    subcategory.rules > 0 && `${formatCount(subcategory.rules)} ${subcategory.rules === 1 ? "rule" : "rules"}`,
  ].filter((part): part is string => typeof part === "string");
  return parts.length ? parts.join(" and ") : null;
}

/** Entry types set to a subcategory, as a member reads them: "space transfer in, space transfer out". */
export function entryTypeNames(subcategory: Subcategory): string {
  return subcategory.entry_types.map((type) => type.replaceAll("_", " ")).join(", ");
}

/** Joins "a", "b" and "c" as "a, b and c". */
function listed(parts: string[]): string {
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
}

/** What a merge or a removal into another subcategory takes along, entry types included. */
function takenAlong(subcategory: Subcategory): string[] {
  return [carried(subcategory), subcategory.entry_types.length > 0 && "its entry types"].filter(
    (part): part is string => typeof part === "string",
  );
}

/** Whether removing a subcategory needs a place for what it holds; when not, it is only a name. */
export function needsDestination(subcategory: Subcategory): boolean {
  return takenAlong(subcategory).length > 0;
}

/** The button that removes a subcategory, saying what happens to what it holds: moved to
 * `into`, or, with `into` null, entries back to the backlog and rules deleted (U17). */
export function removalText(subcategory: Subcategory, into: string | null): string {
  const remove = `Remove ${subcategory.name}`;
  if (into !== null) {
    const along = takenAlong(subcategory);
    return along.length ? `${remove} · ${listed(along)} move to ${into}` : remove;
  }
  const { entries, rules } = subcategory;
  const parts = [
    entries > 0 && `${formatCount(entries)} ${entries === 1 ? "entry goes" : "entries go"} back to the backlog`,
    rules > 0 && `${formatCount(rules)} ${rules === 1 ? "rule is" : "rules are"} deleted`,
  ].filter((part): part is string => typeof part === "string");
  return parts.length ? `${remove} · ${parts.join(", ")}` : remove;
}

/** The button that merges a subcategory into `into`, saying what moves there. */
export function mergeText(subcategory: Subcategory, into: string): string {
  const along = takenAlong(subcategory);
  const merge = `Merge ${subcategory.name} into ${into}`;
  return along.length ? `${merge} · ${listed(along)} move there` : merge;
}

/** The button that removes a category, saying where its subcategories go. */
export function categoryRemovalText(category: Category, into: string): string {
  const count = category.subcategories.length;
  const remove = `Remove ${category.name}`;
  return count ? `${remove} · ${formatCount(count)} ${count === 1 ? "subcategory moves" : "subcategories move"} to ${into}` : remove;
}
