import { type ReactNode, useState } from "react";

import { useCategories } from "../../api/queries";
import { Sheet } from "../../components/ui/sheet";

type PickerProps = {
  title: string;
  detail?: ReactNode;
  footer?: ReactNode;
  current: number | undefined;
  onPick: (subcategoryId: number) => void;
  onClose: () => void;
};

/** One choice per entry: a subcategory, its category following (D-041). `detail` is shown above
 * the list, e.g. the entry's whole payment reference; `footer` below it. */
export function SubcategoryPicker({ title, detail, footer, current, onPick, onClose }: PickerProps) {
  const categories = useCategories();
  const [query, setQuery] = useState("");
  const words = query.trim().toLowerCase();
  const shown = (categories.data ?? [])
    .map((category) => ({
      ...category,
      subcategories: category.subcategories.filter(
        (sub) => !words || `${category.name} ${sub.name}`.toLowerCase().includes(words),
      ),
    }))
    .filter((category) => category.subcategories.length > 0);

  return (
    <Sheet title={title} open onClose={onClose} footer={footer}>
      {detail}
      <input
        autoFocus
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Find a subcategory"
        aria-label="Find a subcategory"
        className="mb-2 w-full rounded-xl bg-secondary px-3 py-2 outline-none focus:ring-2 focus:ring-primary"
      />
      {categories.data?.length === 0 && (
        <p className="px-3 py-4 text-muted-foreground">
          No categories yet: <code>our-pocket categories seed</code>
        </p>
      )}
      {shown.map((category) => (
        <div key={category.category_id} className="pt-2">
          <div className="label px-3 pb-1">{category.name}</div>
          {category.subcategories.map((sub) => {
            const isCurrent = sub.subcategory_id === current;
            return (
              <button
                key={sub.subcategory_id}
                onClick={() => onPick(sub.subcategory_id)}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left hover:bg-secondary ${isCurrent ? "font-semibold text-primary" : ""}`}
              >
                {sub.name}
                {isCurrent && <span className="text-[13px]">current</span>}
              </button>
            );
          })}
        </div>
      ))}
      {categories.data && categories.data.length > 0 && shown.length === 0 && (
        <p className="px-3 py-4 text-muted-foreground">No subcategory matches.</p>
      )}
    </Sheet>
  );
}
