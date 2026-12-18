// Where a subcategory or category goes: moved, merged or removed (U15, U17).
import type { Category, Subcategory } from "../../api/client";
import { Sheet } from "../../components/ui/sheet";
import { formatCount } from "../../format";
import { carried, entryTypeNames } from "./categoryTree";

function Choice({ text, detail, danger, onClick }: { text: string; detail?: string; danger?: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-secondary ${danger ? "text-destructive" : ""}`}
    >
      <span>{text}</span>
      {detail && <span className="num text-[13px] text-muted-foreground">{detail}</span>}
    </button>
  );
}

/** Every subcategory but `except`, under its category, with its confirmed entries. */
function SubcategoryChoices({
  categories,
  except,
  onPick,
}: {
  categories: Category[];
  except: number;
  onPick: (subcategoryId: number) => void;
}) {
  return categories.map((category) => {
    const others = category.subcategories.filter((sub) => sub.subcategory_id !== except);
    if (others.length === 0) return null;
    return (
      <div key={category.category_id} className="pt-2">
        <div className="label px-3 pb-1">{category.name}</div>
        {others.map((sub) => (
          <Choice
            key={sub.subcategory_id}
            text={sub.name}
            detail={sub.entries ? formatCount(sub.entries) : undefined}
            onClick={() => onPick(sub.subcategory_id)}
          />
        ))}
      </div>
    );
  });
}

type SubcategorySheetProps = {
  categories: Category[];
  category: Category;
  subcategory: Subcategory;
  onClose: () => void;
};

export function MoveSheet({
  categories,
  category,
  subcategory,
  onMove,
  onClose,
}: SubcategorySheetProps & { onMove: (categoryId: number) => void }) {
  return (
    <Sheet title={`Move ${subcategory.name} to`} open onClose={onClose}>
      {categories
        .filter((other) => other.category_id !== category.category_id)
        .map((other) => (
          <Choice key={other.category_id} text={other.name} onClick={() => onMove(other.category_id)} />
        ))}
    </Sheet>
  );
}

/** A merge moves its entries, rules and entry types into the subcategory picked (D-058). */
export function MergeSheet({
  categories,
  subcategory,
  onMerge,
  onClose,
}: SubcategorySheetProps & { onMerge: (into: number) => void }) {
  const what = carried(subcategory);
  return (
    <Sheet title={`Merge ${subcategory.name} into`} open onClose={onClose}>
      {what && <p className="px-3 pb-2 text-[14px] text-muted-foreground">Its {what} move there.</p>}
      <SubcategoryChoices categories={categories} except={subcategory.subcategory_id} onPick={onMerge} />
    </Sheet>
  );
}

/** Its entries go to another subcategory or, unless an entry type is set to it,
 * uncategorised (U17). */
export function RemoveSheet({
  categories,
  subcategory,
  onRemove,
  onClose,
}: SubcategorySheetProps & { onRemove: (moveTo: number | null) => void }) {
  const what = carried(subcategory);
  const setByType = subcategory.entry_types.length > 0;
  return (
    <Sheet title={`Remove ${subcategory.name}`} open onClose={onClose}>
      <p className="px-3 pb-2 text-[14px] text-muted-foreground">
        {setByType
          ? `Set by type: ${entryTypeNames(subcategory)}. ${what ? `They and its ${what}` : "They"} go to:`
          : `Its ${what} go to:`}
      </p>
      {!setByType && <Choice text="Uncategorised" danger onClick={() => onRemove(null)} />}
      <SubcategoryChoices categories={categories} except={subcategory.subcategory_id} onPick={onRemove} />
    </Sheet>
  );
}

/** A category's subcategories, with their entries, move to another category. */
export function RemoveCategorySheet({
  categories,
  category,
  onRemove,
  onClose,
}: {
  categories: Category[];
  category: Category;
  onRemove: (moveTo: number) => void;
  onClose: () => void;
}) {
  const count = category.subcategories.length;
  return (
    <Sheet title={`Remove ${category.name}`} open onClose={onClose}>
      <p className="px-3 pb-2 text-[14px] text-muted-foreground">
        Its {formatCount(count)} {count === 1 ? "subcategory goes" : "subcategories go"} to:
      </p>
      {categories
        .filter((other) => other.category_id !== category.category_id)
        .map((other) => (
          <Choice key={other.category_id} text={other.name} onClick={() => onRemove(other.category_id)} />
        ))}
    </Sheet>
  );
}
