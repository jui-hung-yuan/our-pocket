// Where a subcategory or category goes: moved, merged or removed (U15, U17). Merging and
// removing pick a destination first; only the button, which says what will happen, acts.
import { useState } from "react";

import type { Category, Subcategory } from "../../api/client";
import { Sheet } from "../../components/ui/sheet";
import { formatCount } from "../../format";
import { carried, categoryRemovalText, entryTypeNames, mergeText, needsDestination, removalText } from "./categoryTree";

function Choice({
  text,
  detail,
  selected,
  onClick,
}: {
  text: string;
  detail?: string;
  selected?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      aria-pressed={selected === undefined ? undefined : selected}
      className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-secondary ${selected ? "bg-secondary font-semibold" : ""}`}
    >
      <span>{text}</span>
      {detail && <span className="num text-[13px] text-muted-foreground">{detail}</span>}
    </button>
  );
}

/** The sheet's one button that acts; disabled until a destination is picked. */
function Confirm({ text, danger, onClick }: { text: string; danger?: boolean; onClick?: () => void }) {
  return (
    <button
      disabled={!onClick}
      onClick={onClick}
      className={`w-full rounded-full px-4 py-2.5 font-semibold text-white disabled:opacity-40 ${danger ? "bg-destructive" : "bg-primary"}`}
    >
      {text}
    </button>
  );
}

/** Every subcategory but `except`, under its category, with its confirmed entries. */
function SubcategoryChoices({
  categories,
  except,
  picked,
  onPick,
}: {
  categories: Category[];
  except: number;
  picked: number | null | undefined;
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
            selected={picked === sub.subcategory_id}
            onClick={() => onPick(sub.subcategory_id)}
          />
        ))}
      </div>
    );
  });
}

function subcategoryName(categories: Category[], subcategoryId: number): string {
  for (const category of categories)
    for (const sub of category.subcategories) if (sub.subcategory_id === subcategoryId) return sub.name;
  return "";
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
  const [picked, setPicked] = useState<number>();
  return (
    <Sheet
      title={`Merge ${subcategory.name} into`}
      open
      onClose={onClose}
      footer={
        picked === undefined ? (
          <Confirm text="Pick a subcategory" />
        ) : (
          <Confirm text={mergeText(subcategory, subcategoryName(categories, picked))} onClick={() => onMerge(picked)} />
        )
      }
    >
      <SubcategoryChoices categories={categories} except={subcategory.subcategory_id} picked={picked} onPick={setPicked} />
    </Sheet>
  );
}

/** What it holds goes to another subcategory or, unless an entry type is set to it, back to
 * the backlog (U17). Holding nothing, it only asks to confirm. */
export function RemoveSheet({
  categories,
  subcategory,
  onRemove,
  onClose,
}: SubcategorySheetProps & { onRemove: (moveTo: number | null) => void }) {
  const holds = needsDestination(subcategory);
  // undefined: nothing picked yet; null: uncategorised.
  const [picked, setPicked] = useState<number | null | undefined>(holds ? undefined : null);
  const setByType = subcategory.entry_types.length > 0;
  const what = carried(subcategory);
  return (
    <Sheet
      title={`Remove ${subcategory.name}`}
      open
      onClose={onClose}
      footer={
        picked === undefined ? (
          <Confirm danger text="Pick where they go" />
        ) : (
          <Confirm
            danger
            text={removalText(subcategory, picked === null ? null : subcategoryName(categories, picked))}
            onClick={() => onRemove(picked)}
          />
        )
      }
    >
      {holds ? (
        <>
          <p className="px-3 pb-2 text-[14px] text-muted-foreground">
            {setByType ? `Set by type: ${entryTypeNames(subcategory)}. ` : ""}
            {what ? `Where should its ${what} go?` : "Where should they go?"}
          </p>
          {!setByType && <Choice text="Uncategorised" selected={picked === null} onClick={() => setPicked(null)} />}
          <SubcategoryChoices categories={categories} except={subcategory.subcategory_id} picked={picked} onPick={setPicked} />
        </>
      ) : (
        <p className="px-3 pb-2 text-[14px] text-muted-foreground">No entries, rules or entry types are filed under it.</p>
      )}
    </Sheet>
  );
}

/** A category's subcategories, with their entries, move to another category. Empty, it only
 * asks to confirm. */
export function RemoveCategorySheet({
  categories,
  category,
  onRemove,
  onClose,
}: {
  categories: Category[];
  category: Category;
  onRemove: (moveTo: number | null) => void;
  onClose: () => void;
}) {
  const empty = category.subcategories.length === 0;
  const [picked, setPicked] = useState<number>();
  const into = categories.find((other) => other.category_id === picked);
  return (
    <Sheet
      title={`Remove ${category.name}`}
      open
      onClose={onClose}
      footer={
        empty ? (
          <Confirm danger text={`Remove ${category.name}`} onClick={() => onRemove(null)} />
        ) : into ? (
          <Confirm danger text={categoryRemovalText(category, into.name)} onClick={() => onRemove(into.category_id)} />
        ) : (
          <Confirm danger text="Pick where they go" />
        )
      }
    >
      {empty ? (
        <p className="px-3 pb-2 text-[14px] text-muted-foreground">It has no subcategories.</p>
      ) : (
        <>
          <p className="px-3 pb-2 text-[14px] text-muted-foreground">Where should its subcategories go?</p>
          {categories
            .filter((other) => other.category_id !== category.category_id)
            .map((other) => (
              <Choice
                key={other.category_id}
                text={other.name}
                selected={picked === other.category_id}
                onClick={() => setPicked(other.category_id)}
              />
            ))}
        </>
      )}
    </Sheet>
  );
}
