import { useMemo } from "react";

import { useCategories } from "../../api/queries";

export type SubcategoryName = { category: string; name: string };

/** Subcategory names by id, for where a member reads them (D-052). */
export function useSubcategoryNames(): Map<number, SubcategoryName> {
  const categories = useCategories();
  return useMemo(
    () =>
      new Map(
        (categories.data ?? []).flatMap((category) =>
          category.subcategories.map((sub) => [sub.subcategory_id, { category: category.name, name: sub.name }] as const),
        ),
      ),
    [categories.data],
  );
}
